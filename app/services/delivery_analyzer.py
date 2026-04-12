import json
from typing import Any

from app.models.analysis import DeliveryResult, DeliveryType
from app.prompts.delivery import DELIVERY_SYSTEM_PROMPT, DELIVERY_USER_PROMPT


class DeliveryAnalyzer:
    """전달력 분석 서비스 — 구간별 속도·반복·핵심 누락·강점 (기능 03)"""

    def __init__(self, openai_client):
        self._client = openai_client

    async def analyze(
        self,
        transcription: dict[str, Any],
        slide_contents: list[dict[str, Any]],
        coverage_results: list | None = None,
    ) -> list[DeliveryResult]:
        """
        전사본의 타임스탬프를 활용하여 구간별 전달력을 분석한다.

        Args:
            transcription: {"text": str, "segments": list}
            slide_contents: [{"slide_number": int, "content": str}, ...]
            coverage_results: (선택) 커버리지 결과 — 2호출 통합 시 사용

        Returns:
            list[DeliveryResult]
        """
        timestamped_text = self._format_transcription_with_timestamps(transcription)
        slide_text = self._format_slides(slide_contents)

        user_prompt = DELIVERY_USER_PROMPT.format(
            transcription_with_timestamps=timestamped_text,
            slide_contents_text=slide_text,
        )

        response = self._client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": DELIVERY_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            max_tokens=2048,
        )

        raw = json.loads(response.choices[0].message.content)
        results = []
        for item in raw.get("deliveries", []):
            results.append(DeliveryResult(
                analysis_type=DeliveryType(item["analysis_type"]),
                timestamp_start=item["timestamp_start"],
                timestamp_end=item["timestamp_end"],
                detail=item["detail"],
            ))
        return results

    @staticmethod
    def _format_transcription_with_timestamps(transcription: dict) -> str:
        """전사본을 타임스탬프 포함 텍스트로 포맷팅한다."""
        segments = transcription.get("segments", [])
        if not segments:
            return transcription.get("text", "")

        lines = []
        for seg in segments:
            start = seg.get("start", 0)
            end = seg.get("end", 0)
            text = seg.get("text", "")
            if text.strip():
                lines.append(f"[{start:.1f}s ~ {end:.1f}s] {text}")
        return "\n".join(lines)

    @staticmethod
    def _format_slides(slide_contents: list[dict]) -> str:
        """슬라이드 목록을 텍스트로 포맷팅한다."""
        lines = []
        for s in slide_contents:
            lines.append(f"### 슬라이드 {s['slide_number']}\n{s['content']}")
        return "\n\n".join(lines)

