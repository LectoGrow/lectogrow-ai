import json
from typing import Any

from app.models.analysis import (
    SuggestionResult, SuggestionType,
    CoverageResult, DeliveryResult,
)
from app.prompts.suggestion import SUGGESTION_SYSTEM_PROMPT, SUGGESTION_USER_PROMPT


class SuggestionGenerator:
    """보강 제안 서비스 — 슬라이드별 개선안 생성 (기능 04)"""

    def __init__(self, openai_client):
        self._client = openai_client

    async def generate(
        self,
        coverage_results: list[CoverageResult],
        delivery_results: list[DeliveryResult],
        slide_contents: list[dict[str, Any]],
    ) -> list[SuggestionResult]:
        """
        교차 분석 + 전달력 분석 결과를 바탕으로 보강 제안을 생성한다.

        Args:
            coverage_results: 커버리지 분석 결과
            delivery_results: 전달력 분석 결과
            slide_contents: [{"slide_number": int, "content": str}, ...]

        Returns:
            list[SuggestionResult]
        """
        coverage_text = self._format_coverage(coverage_results)
        delivery_text = self._format_delivery(delivery_results)
        slide_text = self._format_slides(slide_contents)

        user_prompt = SUGGESTION_USER_PROMPT.format(
            coverage_text=coverage_text,
            delivery_text=delivery_text,
            slide_contents_text=slide_text,
        )

        response = self._client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SUGGESTION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            max_tokens=2048,
        )

        raw = json.loads(response.choices[0].message.content)
        results = []
        for item in raw.get("suggestions", []):
            results.append(SuggestionResult(
                slide_number=item["slide_number"],
                suggestion_type=SuggestionType(item["suggestion_type"]),
                content=item["content"],
            ))
        return results

    @staticmethod
    def _format_coverage(coverage_results: list[CoverageResult]) -> str:
        """커버리지 결과를 텍스트로 포맷팅한다."""
        if not coverage_results:
            return "(커버리지 분석 결과 없음)"
        lines = []
        for r in coverage_results:
            emoji = {"sufficient": "✅", "insufficient": "⚠️", "not_mentioned": "❌"}.get(r.level.value, "")
            lines.append(f"- 슬라이드 {r.slide_number}: {emoji} {r.level.value} — {r.detail}")
        return "\n".join(lines)

    @staticmethod
    def _format_delivery(delivery_results: list[DeliveryResult]) -> str:
        """전달력 결과를 텍스트로 포맷팅한다."""
        if not delivery_results:
            return "(전달력 분석 결과 없음)"
        lines = []
        for r in delivery_results:
            emoji = {"speed": "🏃", "repetition": "🔄", "key_missing": "🔑", "strength": "⭐"}.get(r.analysis_type.value, "")
            lines.append(
                f"- [{r.timestamp_start:.1f}s~{r.timestamp_end:.1f}s] "
                f"{emoji} {r.analysis_type.value}: {r.detail}"
            )
        return "\n".join(lines)

    @staticmethod
    def _format_slides(slide_contents: list[dict]) -> str:
        """슬라이드 목록을 텍스트로 포맷팅한다."""
        lines = []
        for s in slide_contents:
            lines.append(f"### 슬라이드 {s['slide_number']}\n{s['content']}")
        return "\n\n".join(lines)

