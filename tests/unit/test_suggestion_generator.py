import pytest
from unittest.mock import MagicMock, AsyncMock
import json


class TestSuggestionGenerator:
    """보강 제안 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_generate_returns_suggestions_for_weak_slides(self, mock_openai):
        """커버리지가 부족하거나 언급 안 된 슬라이드에 대해 제안을 생성해야 한다"""
        from app.services.suggestion_generator import SuggestionGenerator
        from app.models.analysis import (
            CoverageResult, CoverageLevel,
            DeliveryResult, DeliveryType,
            SuggestionType,
        )

        coverage_results = [
            CoverageResult(slide_number=1, level=CoverageLevel.SUFFICIENT, detail="ok"),
            CoverageResult(slide_number=2, level=CoverageLevel.INSUFFICIENT, detail="부족"),
            CoverageResult(slide_number=3, level=CoverageLevel.NOT_MENTIONED, detail="없음"),
        ]
        delivery_results = [
            DeliveryResult(analysis_type=DeliveryType.KEY_MISSING,
                          timestamp_start=12.0, timestamp_end=20.0,
                          detail="조건문 누락"),
        ]

        mock_response_json = json.dumps({
            "suggestions": [
                {"slide_number": 2, "suggestion_type": "content",
                 "content": "변수의 메모리 할당 개념을 보완하세요."},
                {"slide_number": 3, "suggestion_type": "content",
                 "content": "조건문 슬라이드가 전혀 설명되지 않았습니다. 핵심 개념을 추가하세요."},
                {"slide_number": 2, "suggestion_type": "example",
                 "content": "변수 선언 예시를 실제 프로젝트 코드로 교체하세요."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        generator = SuggestionGenerator(openai_client=mock_openai)
        results = await generator.generate(
            coverage_results=coverage_results,
            delivery_results=delivery_results,
            slide_contents=[
                {"slide_number": 1, "content": "파이썬 기초"},
                {"slide_number": 2, "content": "변수란?"},
                {"slide_number": 3, "content": "조건문"},
            ],
        )

        assert len(results) >= 2
        slide_numbers = {r.slide_number for r in results}
        assert 2 in slide_numbers
        assert 3 in slide_numbers

    @pytest.mark.asyncio
    async def test_suggestion_types_are_valid(self, mock_openai):
        """제안 타입이 content, example, structure 중 하나여야 한다"""
        from app.services.suggestion_generator import SuggestionGenerator
        from app.models.analysis import (
            CoverageResult, CoverageLevel,
            SuggestionType,
        )

        coverage_results = [
            CoverageResult(slide_number=1, level=CoverageLevel.INSUFFICIENT, detail="부족"),
        ]

        mock_response_json = json.dumps({
            "suggestions": [
                {"slide_number": 1, "suggestion_type": "content", "content": "내용 보강"},
                {"slide_number": 1, "suggestion_type": "example", "content": "예시 추가"},
                {"slide_number": 1, "suggestion_type": "structure", "content": "구조 개선"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        generator = SuggestionGenerator(openai_client=mock_openai)
        results = await generator.generate(
            coverage_results=coverage_results,
            delivery_results=[],
            slide_contents=[{"slide_number": 1, "content": "내용"}],
        )

        valid_types = {SuggestionType.CONTENT, SuggestionType.EXAMPLE, SuggestionType.STRUCTURE}
        for r in results:
            assert r.suggestion_type in valid_types

    @pytest.mark.asyncio
    async def test_each_suggestion_has_actionable_content(self, mock_openai):
        """각 제안에 실행 가능한(actionable) 내용이 포함되어야 한다"""
        from app.services.suggestion_generator import SuggestionGenerator
        from app.models.analysis import CoverageResult, CoverageLevel

        coverage_results = [
            CoverageResult(slide_number=1, level=CoverageLevel.NOT_MENTIONED, detail="없음"),
        ]

        mock_response_json = json.dumps({
            "suggestions": [
                {"slide_number": 1, "suggestion_type": "content",
                 "content": "이 슬라이드에서 반복문의 기본 구조(for, while)를 설명하는 내용을 추가하세요."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        generator = SuggestionGenerator(openai_client=mock_openai)
        results = await generator.generate(
            coverage_results=coverage_results,
            delivery_results=[],
            slide_contents=[{"slide_number": 1, "content": "반복문"}],
        )

        for r in results:
            assert r.content is not None
            assert len(r.content) > 10

