import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from PIL import Image
import io


class TestSlideProcessor:
    """슬라이드 처리 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_convert_pdf_to_images(self):
        """PDF 파일이 페이지별 PIL Image 리스트로 변환되어야 한다"""
        from app.services.slide_processor import SlideProcessor

        processor = SlideProcessor(openai_client=MagicMock())

        with patch("app.services.slide_processor.convert_from_bytes") as mock_convert:
            mock_images = [Image.new("RGB", (768, 1024)) for _ in range(3)]
            mock_convert.return_value = mock_images

            images = processor.convert_to_images(
                file_bytes=b"fake-pdf", file_name="lecture.pdf"
            )
            assert len(images) == 3
            assert all(isinstance(img, Image.Image) for img in images)

    @pytest.mark.asyncio
    async def test_convert_pptx_to_images(self):
        """PPTX 파일이 페이지별 이미지로 변환되어야 한다"""
        from app.services.slide_processor import SlideProcessor

        processor = SlideProcessor(openai_client=MagicMock())

        with patch.object(processor, "_pptx_to_images") as mock_pptx:
            mock_pptx.return_value = [Image.new("RGB", (768, 1024)) for _ in range(5)]

            images = processor.convert_to_images(
                file_bytes=b"fake-pptx", file_name="lecture.pptx"
            )
            assert len(images) == 5

    @pytest.mark.asyncio
    async def test_recognize_slide_content_returns_structured_result(self, mock_openai):
        """Vision 인식 결과가 slide_number와 content를 포함해야 한다"""
        from app.services.slide_processor import SlideProcessor

        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="파이썬 기초\n- 변수\n- 조건문"))
        ]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        processor = SlideProcessor(openai_client=mock_openai)
        test_image = Image.new("RGB", (768, 1024))

        result = await processor.recognize_slide(image=test_image, slide_number=1)

        assert result.slide_number == 1
        assert "파이썬" in result.content

    @pytest.mark.asyncio
    async def test_process_all_slides(self, mock_openai):
        """전체 슬라이드 처리 시 모든 페이지의 인식 결과를 반환해야 한다"""
        from app.services.slide_processor import SlideProcessor

        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content="슬라이드 내용"))
        ]
        mock_openai.chat.completions.create = MagicMock(return_value=mock_response)

        processor = SlideProcessor(openai_client=mock_openai)

        with patch.object(processor, "convert_to_images") as mock_convert:
            mock_convert.return_value = [Image.new("RGB", (768, 1024)) for _ in range(3)]

            results = await processor.process(
                file_bytes=b"fake-pdf", file_name="lecture.pdf"
            )

            assert len(results) == 3
            assert all(r.slide_number == i + 1 for i, r in enumerate(results))

    @pytest.mark.asyncio
    async def test_image_resized_to_low_resolution(self):
        """Vision 전송 전 이미지가 768px 기준으로 리사이즈되어야 한다"""
        from app.services.slide_processor import SlideProcessor

        processor = SlideProcessor(openai_client=MagicMock())
        large_image = Image.new("RGB", (1920, 1080))

        resized = processor._resize_for_vision(large_image)

        assert max(resized.size) <= 768

    @pytest.mark.asyncio
    async def test_rejects_unsupported_format(self):
        """지원하지 않는 파일 형식은 거부해야 한다"""
        from app.services.slide_processor import SlideProcessor

        processor = SlideProcessor(openai_client=MagicMock())
        with pytest.raises(ValueError, match="지원하지 않는 파일 형식"):
            processor.convert_to_images(file_bytes=b"fake", file_name="lecture.docx")

