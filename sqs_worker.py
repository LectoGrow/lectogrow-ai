"""
SQS 폴링 워커 — EC2에서 별도 프로세스로 실행.

Next.js → SQS → 이 워커 → 파이프라인 실행 → Supabase DB 저장

사용법:
    python sqs_worker.py

환경변수 필요:
    SQS_QUEUE_URL, AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
    SUPABASE_URL, SUPABASE_KEY, OPENAI_API_KEY
"""
import asyncio
import logging
import boto3
from openai import OpenAI
from app.config import get_settings
from app.database import get_supabase
from app.sqs import parse_sqs_message
from app.services.transcription import TranscriptionService
from app.services.slide_processor import SlideProcessor
from app.services.coverage_analyzer import CoverageAnalyzer
from app.services.delivery_analyzer import DeliveryAnalyzer
from app.services.suggestion_generator import SuggestionGenerator
from app.services.pipeline import AnalysisPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_pipeline(openai_client, db) -> AnalysisPipeline:
    """파이프라인 인스턴스 생성"""
    return AnalysisPipeline(
        transcription_service=TranscriptionService(openai_client=openai_client),
        slide_processor=SlideProcessor(openai_client=openai_client),
        coverage_analyzer=CoverageAnalyzer(openai_client=openai_client),
        delivery_analyzer=DeliveryAnalyzer(openai_client=openai_client),
        suggestion_generator=SuggestionGenerator(openai_client=openai_client),
        db_client=db,
    )


def process_message(parsed: dict, openai_client, db) -> None:
    """
    파싱된 SQS 메시지를 처리한다.

    1. Supabase Storage에서 오디오/슬라이드 파일 다운로드 (Storage Key 사용)
    2. 분석 파이프라인 실행
    3. 결과는 파이프라인 내부에서 Supabase DB에 저장
    """
    lecture_id = parsed["lecture_id"]
    user_id = parsed["user_id"]
    logger.info(f"분석 시작: {lecture_id}")

    # Storage Key로 파일 다운로드
    audio_bytes = db.storage.from_("lecture-audio").download(parsed["audio_file_key"])
    slide_bytes = db.storage.from_("lecture-slides").download(parsed["slide_file_key"])

    audio_file_name = parsed["audio_file_key"].split("/")[-1]
    slide_file_name = parsed["slide_file_key"].split("/")[-1]

    # 파이프라인 실행
    pipeline = create_pipeline(openai_client, db)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(pipeline.run(
            audio_bytes=audio_bytes,
            audio_file_name=audio_file_name,
            slide_bytes=slide_bytes,
            slide_file_name=slide_file_name,
            lecture_id=lecture_id,
            user_id=user_id,
        ))
        logger.info(f"분석 완료: {lecture_id}")
    finally:
        loop.close()


def poll_and_process() -> None:
    """SQS 큐를 long-polling하며 메시지를 처리한다."""
    settings = get_settings()

    if not settings.SQS_QUEUE_URL:
        logger.error("SQS_QUEUE_URL이 설정되지 않았습니다. sqs_worker를 시작할 수 없습니다.")
        return

    sqs = boto3.client(
        "sqs",
        region_name=settings.AWS_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    )
    openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    db = get_supabase()

    logger.info(f"SQS 워커 시작 — 큐: {settings.SQS_QUEUE_URL}")

    while True:
        response = sqs.receive_message(
            QueueUrl=settings.SQS_QUEUE_URL,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
        )

        messages = response.get("Messages", [])
        if not messages:
            continue

        for msg in messages:
            parsed = parse_sqs_message(msg["Body"])

            try:
                process_message(parsed, openai_client, db)
            except Exception as e:
                logger.error(f"분석 실패: {parsed.get('lecture_id', '?')} — {e}")

            # 메시지 삭제 (성공/실패 무관 — 실패 시 DB에 'failed' 저장됨)
            sqs.delete_message(
                QueueUrl=settings.SQS_QUEUE_URL,
                ReceiptHandle=msg["ReceiptHandle"],
            )


if __name__ == "__main__":
    poll_and_process()

