import logging
from fastapi import APIRouter, HTTPException
from app.database import get_supabase

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/lectures", tags=["reports"])


@router.get("/{lecture_id}/report")
async def get_report(lecture_id: str):
    """
    분석 결과 전체 조회 (커버리지 + 전달력 + 제안).
    분석이 완료된 강의만 리포트를 반환한다.
    """
    db = get_supabase()

    # 강의 존재 여부 + 상태 확인
    lecture_result = db.table("lectures").select("*").eq("id", lecture_id).execute()
    if not lecture_result.data:
        raise HTTPException(status_code=404, detail="강의를 찾을 수 없습니다")

    lecture = lecture_result.data[0]

    if lecture["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"분석이 아직 완료되지 않았습니다. 현재 상태: {lecture['status']}"
        )

    # 커버리지 결과 조회
    coverage_result = db.table("coverage_results").select("*").eq("lecture_id", lecture_id).execute()

    # 전달력 결과 조회
    delivery_result = db.table("delivery_results").select("*").eq("lecture_id", lecture_id).execute()

    # 보강 제안 조회
    suggestion_result = db.table("improvement_suggestions").select("*").eq("lecture_id", lecture_id).execute()

    return {
        "lecture_id": lecture_id,
        "coverage_results": coverage_result.data,
        "delivery_results": delivery_result.data,
        "suggestion_results": suggestion_result.data,
    }

