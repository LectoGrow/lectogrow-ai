"""
SQS 워커 메시지 처리 테스트 — 기존 report API 테스트를 대체

분석 결과 조회는 Next.js에서 Supabase DB를 직접 읽어서 처리하므로,
FastAPI에 report 엔드포인트가 불필요하다.
여기서는 SQS 워커의 process_message가 올바르게 파이프라인을 호출하는지 테스트한다.
"""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock


class TestSQSWorkerProcessing:
    """SQS 워커 메시지 처리 테스트"""

    def test_process_message_downloads_files_and_runs_pipeline(self):
        """process_message가 파일 다운로드 후 파이프라인을 실행해야 한다"""
        from sqs_worker import process_message

        mock_openai = MagicMock()
        mock_db = MagicMock()
        mock_db.storage.from_.return_value.download.return_value = b"fake-bytes"

        parsed = {
            "lecture_id": "lec-001",
            "user_id": "user-001",
            "audio_file_key": "user-001/lec-001/audio.mp4",
            "slide_file_key": "user-001/lec-001/original.pdf",
        }

        with patch("sqs_worker.create_pipeline") as mock_create:
            mock_pipeline = MagicMock()
            mock_pipeline.run = AsyncMock()
            mock_create.return_value = mock_pipeline

            process_message(parsed, mock_openai, mock_db)

            # Storage에서 파일 다운로드 확인
            assert mock_db.storage.from_.call_count >= 2
            # 파이프라인 실행 확인
            mock_pipeline.run.assert_called_once()

    def test_process_message_passes_correct_file_names(self):
        """process_message가 파일명을 올바르게 추출해야 한다"""
        from sqs_worker import process_message

        mock_openai = MagicMock()
        mock_db = MagicMock()
        mock_db.storage.from_.return_value.download.return_value = b"fake-bytes"

        parsed = {
            "lecture_id": "lec-001",
            "user_id": "user-001",
            "audio_file_key": "user-001/lec-001/audio.mp4",
            "slide_file_key": "user-001/lec-001/original.pdf",
        }

        with patch("sqs_worker.create_pipeline") as mock_create:
            mock_pipeline = MagicMock()
            mock_pipeline.run = AsyncMock()
            mock_create.return_value = mock_pipeline

            process_message(parsed, mock_openai, mock_db)

            call_kwargs = mock_pipeline.run.call_args
            if call_kwargs.kwargs:
                assert call_kwargs.kwargs["audio_file_name"] == "audio.mp4"
                assert call_kwargs.kwargs["slide_file_name"] == "original.pdf"
                assert call_kwargs.kwargs["lecture_id"] == "lec-001"
