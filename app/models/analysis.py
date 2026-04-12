from __future__ import annotations
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


# ── 커버리지 (기능 02) ─────────────────────────────────

class CoverageLevel(str, Enum):
    """슬라이드 설명 충실도 수준"""
    SUFFICIENT = "sufficient"           # ✅ 충분히 설명됨
    INSUFFICIENT = "insufficient"       # ⚠️ 부족하게 설명됨
    NOT_MENTIONED = "not_mentioned"     # ❌ 언급 안 됨


class CoverageResult(BaseModel):
    """슬라이드별 커버리지 분석 결과"""
    slide_number: int = Field(..., ge=1, description="슬라이드 번호")
    level: CoverageLevel = Field(..., description="설명 충실도 수준")
    detail: str = Field(..., min_length=1, description="상세 분석 설명")


# ── 전달력 (기능 03) ─────────────────────────────────

class DeliveryType(str, Enum):
    """전달력 분석 유형"""
    SPEED = "speed"                 # 🏃 속도 분석
    REPETITION = "repetition"       # 🔄 반복 표현
    KEY_MISSING = "key_missing"     # 🔑 핵심 누락
    STRENGTH = "strength"           # ⭐ 강점 구간


class DeliveryResult(BaseModel):
    """구간별 전달력 분석 결과"""
    analysis_type: DeliveryType = Field(..., description="분석 유형")
    timestamp_start: float = Field(..., ge=0, description="구간 시작 시간 (초)")
    timestamp_end: float = Field(..., gt=0, description="구간 종료 시간 (초)")
    detail: str = Field(..., min_length=1, description="상세 분석 설명")


# ── 보강 제안 (기능 04) ─────────────────────────────────

class SuggestionType(str, Enum):
    """보강 제안 유형"""
    CONTENT = "content"         # 내용 보강
    EXAMPLE = "example"         # 예시 추가
    STRUCTURE = "structure"     # 구조 개선


class SuggestionResult(BaseModel):
    """슬라이드별 보강 제안"""
    slide_number: int = Field(..., ge=1, description="슬라이드 번호")
    suggestion_type: SuggestionType = Field(..., description="제안 유형")
    content: str = Field(..., min_length=1, description="제안 내용")


# ── 슬라이드 인식 결과 ─────────────────────────────────

class SlideContent(BaseModel):
    """슬라이드 Vision 인식 결과"""
    slide_number: int = Field(..., ge=1, description="슬라이드 번호")
    content: str = Field(..., description="인식된 내용")


# ── 파이프라인 종합 결과 ─────────────────────────────────

class PipelineResult(BaseModel):
    """전체 분석 파이프라인 결과"""
    transcription: Any = Field(None, description="전사 결과")
    slide_contents: list[SlideContent] | list[Any] | None = Field(None, description="슬라이드 인식 결과")
    slide_images: Any = Field(None, description="슬라이드 이미지 (PIL Image 리스트)")
    coverage_results: list[CoverageResult] | list[Any] | None = Field(None, description="커버리지 분석 결과")
    delivery_results: list[DeliveryResult] | list[Any] | None = Field(None, description="전달력 분석 결과")
    suggestion_results: list[SuggestionResult] | list[Any] | None = Field(None, description="보강 제안 결과")

    model_config = {"arbitrary_types_allowed": True}


# ── 리포트 응답 ─────────────────────────────────

class ReportResponse(BaseModel):
    """분석 리포트 전체 응답"""
    lecture_id: str
    coverage_results: list[dict] = Field(default_factory=list)
    delivery_results: list[dict] = Field(default_factory=list)
    suggestion_results: list[dict] = Field(default_factory=list)

