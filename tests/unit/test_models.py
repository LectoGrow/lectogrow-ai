import pytest
from pydantic import ValidationError


class TestLectureModels:
    """강의 모델 스키마 테스트"""

    def test_lecture_create_request_valid(self):
        """유효한 강의 생성 요청이 직렬화되어야 한다"""
        from app.models.lecture import LectureCreateRequest
        req = LectureCreateRequest(
            title="파이썬 기초 1강",
            user_id="user_123"
        )
        assert req.title == "파이썬 기초 1강"
        assert req.user_id == "user_123"

    def test_lecture_create_request_empty_title_fails(self):
        """빈 제목이면 ValidationError가 발생해야 한다"""
        from app.models.lecture import LectureCreateRequest
        with pytest.raises(ValidationError):
            LectureCreateRequest(title="", user_id="user_123")

    def test_lecture_status_enum_values(self):
        """강의 상태가 정의된 값만 허용해야 한다"""
        from app.models.lecture import LectureStatus
        assert LectureStatus.UPLOADED == "uploaded"
        assert LectureStatus.PROCESSING == "processing"
        assert LectureStatus.COMPLETED == "completed"
        assert LectureStatus.FAILED == "failed"


class TestAnalysisModels:
    """분석 결과 모델 스키마 테스트"""

    def test_coverage_result_valid(self):
        """유효한 커버리지 결과가 직렬화되어야 한다"""
        from app.models.analysis import CoverageResult, CoverageLevel
        result = CoverageResult(
            slide_number=1,
            level=CoverageLevel.SUFFICIENT,
            detail="슬라이드 내용이 음성에서 충분히 다뤄졌습니다."
        )
        assert result.slide_number == 1
        assert result.level == CoverageLevel.SUFFICIENT

    def test_delivery_result_valid(self):
        """유효한 전달력 결과가 직렬화되어야 한다"""
        from app.models.analysis import DeliveryResult, DeliveryType
        result = DeliveryResult(
            analysis_type=DeliveryType.SPEED,
            timestamp_start=10.0,
            timestamp_end=25.0,
            detail="이 구간에서 분당 발화 속도가 200단어로 지나치게 빠릅니다."
        )
        assert result.analysis_type == DeliveryType.SPEED

    def test_suggestion_result_valid(self):
        """유효한 보강 제안이 직렬화되어야 한다"""
        from app.models.analysis import SuggestionResult, SuggestionType
        result = SuggestionResult(
            slide_number=2,
            suggestion_type=SuggestionType.CONTENT,
            content="이 페이지에서 변수의 메모리 할당 개념을 보완하세요."
        )
        assert result.slide_number == 2

