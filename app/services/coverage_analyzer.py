import json
from typing import Any

from app.models.analysis import CoverageResult, CoverageLevel
from app.prompts.coverage import COVERAGE_SYSTEM_PROMPT, COVERAGE_USER_PROMPT
from app.utils.text_splitter import split_transcription

# 청크 분할 임계값 (약 30분 강의 기준 ~15000자)
CHUNK_THRESHOLD = 10000


class CoverageAnalyzer:
    """교차 분석 서비스 — 슬라이드별 커버리지 분류 (기능 02)"""

    def __init__(self, openai_client):
        self._client = openai_client

    async def analyze(
        self,
        transcription: dict[str, Any],
        slide_contents: list[dict[str, Any]],
    ) -> list[CoverageResult]:
        """
        전사본과 슬라이드를 교차 분석하여 커버리지를 분류한다.

        Args:
            transcription: {"text": str, "segments": list}
            slide_contents: [{"slide_number": int, "content": str}, ...]

        Returns:
            list[CoverageResult]
        """
        transcription_text = transcription["text"]
        slide_text = self._format_slides(slide_contents)

        # 긴 전사본은 청크로 분할
        if len(transcription_text) > CHUNK_THRESHOLD:
            transcription_text = self._merge_chunks(transcription_text)

        user_prompt = COVERAGE_USER_PROMPT.format(
            transcription_text=transcription_text,
            slide_contents_text=slide_text,
        )

        response = self._client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": COVERAGE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            max_tokens=2048,
        )

        raw = json.loads(response.choices[0].message.content)
        results = []
        for item in raw.get("coverages", []):
            results.append(CoverageResult(
                slide_number=item["slide_number"],
                level=CoverageLevel(item["level"]),
                detail=item["detail"],
            ))
        return results

    @staticmethod
    def _format_slides(slide_contents: list[dict]) -> str:
        """슬라이드 목록을 텍스트로 포맷팅한다."""
        lines = []
        for s in slide_contents:
            lines.append(f"### 슬라이드 {s['slide_number']}\n{s['content']}")
        return "\n\n".join(lines)

    @staticmethod
    def _merge_chunks(text: str) -> str:
        """긴 텍스트를 청크로 분할하고 요약 형태로 병합한다."""
        chunks = split_transcription(text)
        # 각 청크를 구분자로 연결 (모델이 전체 맥락을 파악하도록)
        merged = "\n\n---[청크 구분]---\n\n".join(chunks)
        return merged

