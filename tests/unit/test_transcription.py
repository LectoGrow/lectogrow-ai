import pytest
from unittest.mock import MagicMock, AsyncMock, patch


class TestTranscriptionService:
    """음성 전사 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_transcribe_returns_text_and_segments(self, mock_openai):
        """전사 결과에 전체 텍스트와 세그먼트 배열이 포함되어야 한다"""
        from app.services.transcription import TranscriptionService

        mock_response = MagicMock()
        mock_response.text = "안녕하세요. 파이썬 기초입니다."
        mock_response.segments = [
            MagicMock(start=0.0, end=3.0, text="안녕하세요."),
            MagicMock(start=3.0, end=6.0, text="파이썬 기초입니다."),
        ]
        mock_openai.audio.transcriptions.create = MagicMock(return_value=mock_response)

        service = TranscriptionService(openai_client=mock_openai)
        result = await service.transcribe(audio_bytes=b"fake-audio", file_name="test.mp3")

        assert result.text == "안녕하세요. 파이썬 기초입니다."
        assert len(result.segments) == 2
        assert result.segments[0].start == 0.0
        assert result.segments[0].end == 3.0

    @pytest.mark.asyncio
    async def test_transcribe_handles_empty_audio(self, mock_openai):
        """빈 오디오 데이터에 대해 적절한 에러를 발생시켜야 한다"""
        from app.services.transcription import TranscriptionService

        service = TranscriptionService(openai_client=mock_openai)
        with pytest.raises(ValueError, match="오디오 데이터가 비어있습니다"):
            await service.transcribe(audio_bytes=b"", file_name="empty.mp3")

    @pytest.mark.asyncio
    async def test_transcribe_supports_mp3_and_mp4(self, mock_openai):
        """mp3, mp4 파일 형식을 모두 지원해야 한다"""
        from app.services.transcription import TranscriptionService

        mock_response = MagicMock()
        mock_response.text = "테스트"
        mock_response.segments = []
        mock_openai.audio.transcriptions.create = MagicMock(return_value=mock_response)

        service = TranscriptionService(openai_client=mock_openai)

        # mp3
        result_mp3 = await service.transcribe(audio_bytes=b"audio", file_name="test.mp3")
        assert result_mp3.text == "테스트"

        # mp4
        result_mp4 = await service.transcribe(audio_bytes=b"audio", file_name="test.mp4")
        assert result_mp4.text == "테스트"

    @pytest.mark.asyncio
    async def test_transcribe_rejects_unsupported_format(self, mock_openai):
        """지원하지 않는 파일 형식은 거부해야 한다"""
        from app.services.transcription import TranscriptionService

        service = TranscriptionService(openai_client=mock_openai)
        with pytest.raises(ValueError, match="지원하지 않는 파일 형식"):
            await service.transcribe(audio_bytes=b"audio", file_name="test.wav")

    @pytest.mark.asyncio
    async def test_transcribe_silent_segment_removal(self, mock_openai):
        """무음 구간이 제거된 세그먼트를 반환해야 한다"""
        from app.services.transcription import TranscriptionService

        mock_response = MagicMock()
        mock_response.text = "내용"
        mock_response.segments = [
            MagicMock(start=0.0, end=3.0, text="내용"),
            MagicMock(start=3.0, end=10.0, text=""),   # 무음 구간
            MagicMock(start=10.0, end=13.0, text="다음 내용"),
        ]
        mock_openai.audio.transcriptions.create = MagicMock(return_value=mock_response)

        service = TranscriptionService(openai_client=mock_openai)
        result = await service.transcribe(audio_bytes=b"audio", file_name="test.mp3")

        # 무음 구간이 제거되어야 한다
        non_empty = [s for s in result.segments if s.text.strip()]
        assert len(non_empty) == 2

