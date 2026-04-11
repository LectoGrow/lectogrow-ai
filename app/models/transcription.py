from pydantic import BaseModel, Field


class TranscriptionSegment(BaseModel):
    """전사 세그먼트 (타임스탬프 포함)"""
    start: float = Field(..., description="세그먼트 시작 시간 (초)")
    end: float = Field(..., description="세그먼트 종료 시간 (초)")
    text: str = Field(..., description="세그먼트 텍스트")


class TranscriptionResult(BaseModel):
    """전사 결과"""
    text: str = Field(..., description="전체 전사 텍스트")
    segments: list[TranscriptionSegment] = Field(default_factory=list, description="타임스탬프 세그먼트 목록")

