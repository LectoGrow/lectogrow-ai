import uuid
import logging
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
from app.database import get_supabase

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/lectures", tags=["lectures"])


# ── 파이프라인 백그라운드 실행 ──────────────────────────

def run_pipeline_background(lecture_id: str, audio_bytes: bytes, audio_file_name: str,
                            slide_bytes: bytes, slide_file_name: str) -> None:
    """
    BackgroundTasks에서 호출되는 파이프라인 래퍼.
    TODO: [INFRA] SQS 워커 전환 시 이 함수는 SQS 메시지 수신으로 교체
    """
    import asyncio
    from openai import OpenAI
    from app.services.transcription import TranscriptionService
    from app.services.slide_processor import SlideProcessor
    from app.services.coverage_analyzer import CoverageAnalyzer
    from app.services.delivery_analyzer import DeliveryAnalyzer
    from app.services.suggestion_generator import SuggestionGenerator
    from app.services.pipeline import AnalysisPipeline
    from app.config import get_settings

    settings = get_settings()
    openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    db = get_supabase()

    pipeline = AnalysisPipeline(
        transcription_service=TranscriptionService(openai_client=openai_client),
        slide_processor=SlideProcessor(openai_client=openai_client),
        coverage_analyzer=CoverageAnalyzer(openai_client=openai_client),
        delivery_analyzer=DeliveryAnalyzer(openai_client=openai_client),
        suggestion_generator=SuggestionGenerator(openai_client=openai_client),
        db_client=db,
    )

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(pipeline.run(
            audio_bytes=audio_bytes,
            audio_file_name=audio_file_name,
            slide_bytes=slide_bytes,
            slide_file_name=slide_file_name,
            lecture_id=lecture_id,
        ))
    except Exception as e:
        logger.error(f"파이프라인 백그라운드 실행 실패: {e}")
    finally:
        loop.close()


# ── API 엔드포인트 ──────────────────────────

@router.post("/upload", status_code=201)
async def upload_lecture(
    title: str = Form(...),
    # TODO: [INFRA] Clerk 인증 미들웨어 추가 후 user_id 파라미터 제거
    user_id: str = Form(...),
    audio_file: UploadFile = File(...),
    slide_file: UploadFile = File(...),
):
    """
    강의 파일 업로드 → Supabase Storage 저장 + DB 레코드 생성.
    """
    db = get_supabase()
    lecture_id = str(uuid.uuid4())

    try:
        # 오디오 파일 Storage 저장 (lecture-audio 버킷)
        audio_bytes = await audio_file.read()
        audio_path = f"{user_id}/{lecture_id}/{audio_file.filename}"
        db.storage.from_("lecture-audio").upload(audio_path, audio_bytes)

        # 슬라이드 파일 Storage 저장 (lecture-slides 버킷)
        slide_bytes = await slide_file.read()
        slide_path = f"{user_id}/{lecture_id}/{slide_file.filename}"
        db.storage.from_("lecture-slides").upload(slide_path, slide_bytes)

        # DB 레코드 생성
        result = db.table("lectures").insert({
            "id": lecture_id,
            "title": title,
            "user_id": user_id,
            "status": "uploaded",
            "audio_file_url": audio_path,
            "slide_file_url": slide_path,
        }).execute()

        return {
            "lecture_id": lecture_id,
            "status": "uploaded",
            "message": "강의 업로드 완료",
        }

    except Exception as e:
        logger.error(f"업로드 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{lecture_id}/analyze", status_code=202)
async def analyze_lecture(
    lecture_id: str,
    background_tasks: BackgroundTasks,
):
    """
    강의 분석 트리거 — BackgroundTasks로 파이프라인 비동기 실행.
    TODO: [INFRA] SQS 워커 전환 시 이 엔드포인트는 제거
    """
    db = get_supabase()

    # 강의 존재 여부 + 상태 확인
    result = db.table("lectures").select("*").eq("id", lecture_id).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="강의를 찾을 수 없습니다")

    lecture = result.data[0]

    if lecture["status"] == "processing":
        raise HTTPException(status_code=409, detail="이미 분석 중입니다")

    # 상태 업데이트: processing
    db.table("lectures").update({"status": "processing"}).eq("id", lecture_id).execute()

    # Storage에서 파일 다운로드 (버킷 분리)
    audio_bytes = db.storage.from_("lecture-audio").download(lecture["audio_file_url"])
    slide_bytes = db.storage.from_("lecture-slides").download(lecture["slide_file_url"])

    audio_file_name = lecture["audio_file_url"].split("/")[-1]
    slide_file_name = lecture["slide_file_url"].split("/")[-1]

    # 백그라운드에서 파이프라인 실행
    background_tasks.add_task(
        run_pipeline_background,
        lecture_id=lecture_id,
        audio_bytes=audio_bytes,
        audio_file_name=audio_file_name,
        slide_bytes=slide_bytes,
        slide_file_name=slide_file_name,
    )

    return {
        "lecture_id": lecture_id,
        "status": "processing",
        "message": "분석을 시작합니다",
    }


@router.get("/{lecture_id}")
async def get_lecture(lecture_id: str):
    """강의 상태 + 메타데이터 조회"""
    db = get_supabase()

    result = db.table("lectures").select("*").eq("id", lecture_id).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="강의를 찾을 수 없습니다")

    lecture = result.data[0]
    return lecture


@router.get("")
async def list_lectures(
    # TODO: [INFRA] Clerk 인증 추가 후 user_id 쿼리 파라미터 제거
    user_id: str = None,
):
    """사용자의 강의 목록 조회"""
    db = get_supabase()

    query = db.table("lectures").select("*")
    if user_id:
        query = query.eq("user_id", user_id)

    result = query.execute()
    return {
        "lectures": result.data,
        "total": len(result.data),
    }

