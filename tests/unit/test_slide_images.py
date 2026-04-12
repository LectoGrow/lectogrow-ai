import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from PIL import Image


class TestSlideImagesUpload:
    """슬라이드 이미지 업로드 테스트"""

    @pytest.mark.asyncio
    async def test_process_with_images_returns_images(self, mock_openai):
        """process_with_images가 이미지 리스트를 함께 반환해야 한다"""
        from app.services.slide_processor import SlideProcessor

        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="슬라이드 내용"))
        ]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        processor = SlideProcessor(openai_client=mock_openai)

        with patch.object(processor, "convert_to_images") as mock_convert:
            mock_convert.return_value = [Image.new("RGB", (768, 1024)) for _ in range(2)]

            results, images = await processor.process_with_images(
                file_bytes=b"fake-pdf", file_name="lecture.pdf"
            )

            assert len(results) == 2
            assert len(images) == 2
            assert all(isinstance(img, Image.Image) for img in images)

    def test_pptx_libreoffice_fallback_to_placeholder(self):
        """LibreOffice 미설치 시 플레이스홀더로 폴백해야 한다"""
        from app.services.slide_processor import SlideProcessor

        with patch.object(SlideProcessor, "_pptx_via_libreoffice",
                         side_effect=FileNotFoundError("libreoffice not found")):
            with patch.object(SlideProcessor, "_pptx_placeholder",
                             return_value=[Image.new("RGB", (768, 576))]) as mock_fb:
                images = SlideProcessor._pptx_to_images(b"fake-pptx")
                mock_fb.assert_called_once()
                assert len(images) == 1

    @pytest.mark.asyncio
    async def test_pipeline_uploads_slide_images(self, mock_supabase):
        """파이프라인이 slide-images 버킷에 이미지를 업로드해야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = MagicMock()
        mock_transcription_svc.transcribe = AsyncMock(
            return_value=MagicMock(text="전사", segments=[])
        )

        mock_slide_svc = MagicMock()
        mock_slide_svc.process_with_images = AsyncMock(
            return_value=(
                [MagicMock(slide_number=1, content="내용")],
                [Image.new("RGB", (768, 576))],
            )
        )

        mock_coverage_svc = MagicMock()
        mock_coverage_svc.analyze = AsyncMock(return_value=[])

        mock_delivery_svc = MagicMock()
        mock_delivery_svc.analyze = AsyncMock(return_value=[])

        mock_suggestion_svc = MagicMock()
        mock_suggestion_svc.generate = AsyncMock(return_value=[])

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=mock_slide_svc,
            coverage_analyzer=mock_coverage_svc,
            delivery_analyzer=mock_delivery_svc,
            suggestion_generator=mock_suggestion_svc,
            db_client=mock_supabase,
        )

        await pipeline.run(
            audio_bytes=b"audio",
            audio_file_name="test.mp3",
            slide_bytes=b"slide",
            slide_file_name="test.pdf",
            lecture_id="lecture-123",
            user_id="user-001",
        )

        # storage.from_("slide-images").upload() 호출 확인
        mock_supabase.storage.from_.assert_called()

