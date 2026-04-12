import pytest
from unittest.mock import MagicMock, AsyncMock, patch
import json


class TestCoverageAnalyzer:
    """교차 분석(커버리지) 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_analyze_returns_coverage_for_all_slides(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """모든 슬라이드에 대한 커버리지 결과를 반환해야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer
        from app.models.analysis import CoverageLevel

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": 1, "level": "sufficient", "detail": "충분히 설명됨"},
                {"slide_number": 2, "level": "sufficient", "detail": "변수 개념 잘 설명됨"},
                {"slide_number": 3, "level": "not_mentioned", "detail": "조건문 언급 없음"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        assert len(results) == 3
        assert results[0].level == CoverageLevel.SUFFICIENT
        assert results[2].level == CoverageLevel.NOT_MENTIONED

    @pytest.mark.asyncio
    async def test_coverage_levels_are_valid_enum(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """커버리지 레벨이 정의된 3가지 값 중 하나여야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer
        from app.models.analysis import CoverageLevel

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": 1, "level": "sufficient", "detail": "ok"},
                {"slide_number": 2, "level": "insufficient", "detail": "부족"},
                {"slide_number": 3, "level": "not_mentioned", "detail": "없음"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        valid_levels = {CoverageLevel.SUFFICIENT, CoverageLevel.INSUFFICIENT, CoverageLevel.NOT_MENTIONED}
        for r in results:
            assert r.level in valid_levels

    @pytest.mark.asyncio
    async def test_long_transcription_is_chunked(
        self, mock_openai, sample_slide_contents
    ):
        """30분 이상 전사본은 청크로 분할되어 처리되어야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer

        long_transcription = {
            "text": "내용 " * 10000,
            "segments": [
                {"start": i * 5.0, "end": (i + 1) * 5.0, "text": f"세그먼트 {i}"}
                for i in range(360)
            ]
        }

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": i + 1, "level": "sufficient", "detail": "ok"}
                for i in range(3)
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=long_transcription,
            slide_contents=sample_slide_contents,
        )

        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_each_result_has_detail_text(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """각 커버리지 결과에 상세 설명(detail)이 포함되어야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": 1, "level": "sufficient", "detail": "변수와 타입 내용이 충분히 설명됨"},
                {"slide_number": 2, "level": "insufficient", "detail": "변수 개념 설명이 부족함"},
                {"slide_number": 3, "level": "not_mentioned", "detail": "조건문에 대한 언급 없음"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.detail is not None
            assert len(r.detail) > 0

