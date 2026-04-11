from enum import Enum
from pydantic import BaseModel, Field
from datetime import datetime


class LectureStatus(str, Enum):
    """강의 분석 상태"""
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class LectureCreateRequest(BaseModel):
    """강의 생성 요청 스키마"""
    title: str = Field(..., min_length=1, description="강의 제목")
    # TODO: [INFRA] Clerk 인증 미들웨어 추가 후 user_id 파라미터 제거
    user_id: str = Field(..., min_length=1, description="사용자 ID")


class LectureResponse(BaseModel):
    """강의 응답 스키마"""
    id: str
    title: str
    user_id: str
    status: LectureStatus
    audio_file_url: str | None = None
    slide_file_url: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class LectureListResponse(BaseModel):
    """강의 목록 응답 스키마"""
    lectures: list[LectureResponse]
    total: int

