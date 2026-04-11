import io
import os
from app.models.transcription import TranscriptionResult, TranscriptionSegment

SUPPORTED_AUDIO_FORMATS = {".mp3", ".mp4"}


class TranscriptionService:
    """음성 전사 서비스 — gpt-4o-transcribe 기반"""

    def __init__(self, openai_client):
        self._client = openai_client

    async def transcribe(self, audio_bytes: bytes, file_name: str) -> TranscriptionResult:
        """
        음성 파일을 전사하여 텍스트 + 타임스탬프를 반환한다.

        Args:
            audio_bytes: 오디오 파일 바이트
            file_name: 원본 파일명 (확장자 판별용)

        Returns:
            TranscriptionResult: 전사 텍스트 + 세그먼트 목록

        Raises:
            ValueError: 빈 데이터 또는 미지원 형식
        """
        if not audio_bytes:
            raise ValueError("오디오 데이터가 비어있습니다")

        ext = os.path.splitext(file_name)[1].lower()
        if ext not in SUPPORTED_AUDIO_FORMATS:
            raise ValueError(f"지원하지 않는 파일 형식입니다: {ext}")

        # OpenAI gpt-4o-transcribe 호출
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = file_name

        response = self._client.audio.transcriptions.create(
            model="gpt-4o-transcribe",
            file=audio_file,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

        # 세그먼트 변환 + 무음 구간 필터링
        segments = []
        for seg in (response.segments or []):
            segment = TranscriptionSegment(
                start=seg.start,
                end=seg.end,
                text=seg.text,
            )
            segments.append(segment)

        return TranscriptionResult(
            text=response.text,
            segments=segments,
        )

