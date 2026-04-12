import pytest
from unittest.mock import MagicMock, AsyncMock
import json


class TestDeliveryAnalyzer:
    """전달력 분석 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_analyze_returns_all_analysis_types(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """속도·반복·핵심누락·강점 4가지 타입의 분석 결과를 반환해야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer
        from app.models.analysis import DeliveryType

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "speed", "timestamp_start": 0.0, "timestamp_end": 5.0,
                 "detail": "이 구간 발화 속도가 빠릅니다."},
                {"analysis_type": "repetition", "timestamp_start": 5.0, "timestamp_end": 12.0,
                 "detail": "'기본적으로' 표현이 3회 반복됩니다."},
                {"analysis_type": "key_missing", "timestamp_start": 12.0, "timestamp_end": 20.0,
                 "detail": "'조건문' 키워드가 설명에서 누락되었습니다."},
                {"analysis_type": "strength", "timestamp_start": 20.0, "timestamp_end": 30.0,
                 "detail": "변수 개념을 명확하게 설명한 구간입니다."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        types = {r.analysis_type for r in results}
        assert DeliveryType.SPEED in types
        assert DeliveryType.REPETITION in types
        assert DeliveryType.KEY_MISSING in types
        assert DeliveryType.STRENGTH in types

    @pytest.mark.asyncio
    async def test_each_result_has_timestamp_range(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """각 결과에 timestamp_start와 timestamp_end가 포함되어야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "speed", "timestamp_start": 0.0, "timestamp_end": 5.0,
                 "detail": "빠른 구간"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.timestamp_start is not None
            assert r.timestamp_end is not None
            assert r.timestamp_end > r.timestamp_start

    @pytest.mark.asyncio
    async def test_timestamp_start_before_end(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """timestamp_start는 항상 timestamp_end보다 작아야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "speed", "timestamp_start": 10.0, "timestamp_end": 25.0,
                 "detail": "분석 결과"},
                {"analysis_type": "strength", "timestamp_start": 30.0, "timestamp_end": 45.0,
                 "detail": "강점 구간"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.timestamp_start < r.timestamp_end

    @pytest.mark.asyncio
    async def test_each_result_has_non_empty_detail(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """각 결과에 비어있지 않은 상세 설명이 포함되어야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "repetition", "timestamp_start": 0.0, "timestamp_end": 10.0,
                 "detail": "'그래서' 표현이 5회 반복됩니다."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.detail is not None
            assert len(r.detail) > 0

