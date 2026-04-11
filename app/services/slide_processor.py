import base64
import io
import os
from PIL import Image
from pdf2image import convert_from_bytes
from app.models.analysis import SlideContent

SUPPORTED_SLIDE_FORMATS = {".pdf", ".ppt", ".pptx"}
VISION_MAX_PX = 768


class SlideProcessor:
    """슬라이드 처리 서비스 — pdf2image + GPT-4o Vision 기반"""

    def __init__(self, openai_client):
        self._client = openai_client

    # ── 공개 API ──────────────────────────────────────

    def convert_to_images(self, file_bytes: bytes, file_name: str) -> list[Image.Image]:
        """
        PDF/PPT 파일을 페이지별 PIL Image로 변환한다.

        Raises:
            ValueError: 미지원 파일 형식
        """
        ext = os.path.splitext(file_name)[1].lower()

        if ext == ".pdf":
            return list(convert_from_bytes(file_bytes))
        elif ext in {".ppt", ".pptx"}:
            return self._pptx_to_images(file_bytes)
        else:
            raise ValueError(f"지원하지 않는 파일 형식입니다: {ext}")

    async def recognize_slide(self, image: Image.Image, slide_number: int) -> SlideContent:
        """GPT-4o Vision으로 단일 슬라이드 내용을 인식한다."""
        resized = self._resize_for_vision(image)
        b64 = self._image_to_base64(resized)

        response = self._client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "당신은 강의 슬라이드 분석 전문가입니다. "
                        "주어진 슬라이드 이미지에서 텍스트, 코드, 도표, 이미지 설명 등 "
                        "모든 내용을 빠짐없이 인식하여 텍스트로 출력하세요. "
                        "마크다운 형식으로 구조화하세요."
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{b64}",
                                "detail": "low",
                            },
                        },
                        {
                            "type": "text",
                            "text": f"슬라이드 {slide_number}번의 내용을 인식해주세요.",
                        },
                    ],
                },
            ],
            max_tokens=1024,
        )

        content = response.choices[0].message.content
        return SlideContent(slide_number=slide_number, content=content)

    async def process(self, file_bytes: bytes, file_name: str) -> list[SlideContent]:
        """전체 파이프라인: 변환 → 리사이즈 → Vision 인식"""
        images = self.convert_to_images(file_bytes, file_name)
        results = []
        for idx, img in enumerate(images):
            result = await self.recognize_slide(image=img, slide_number=idx + 1)
            results.append(result)
        return results

    # ── 내부 유틸 ──────────────────────────────────────

    def _resize_for_vision(self, image: Image.Image) -> Image.Image:
        """이미지를 Vision API 용 저해상도(768px)로 리사이즈한다."""
        w, h = image.size
        max_dim = max(w, h)
        if max_dim <= VISION_MAX_PX:
            return image
        ratio = VISION_MAX_PX / max_dim
        new_size = (int(w * ratio), int(h * ratio))
        return image.resize(new_size, Image.LANCZOS)

    @staticmethod
    def _image_to_base64(image: Image.Image) -> str:
        """PIL Image → base64 문자열"""
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    @staticmethod
    def _pptx_to_images(file_bytes: bytes) -> list[Image.Image]:
        """
        PPTX → 페이지별 이미지 변환.
        python-pptx는 네이티브 렌더링을 지원하지 않으므로
        슬라이드 수만큼 플레이스홀더 이미지를 생성한다.
        실제 프로덕션에서는 LibreOffice CLI 변환을 사용한다.
        """
        # TODO: [INFRA] LibreOffice headless 변환으로 교체
        from pptx import Presentation
        prs = Presentation(io.BytesIO(file_bytes))
        images = []
        for slide in prs.slides:
            # 슬라이드를 빈 이미지로 생성 (실제로는 렌더링 필요)
            img = Image.new("RGB", (VISION_MAX_PX, int(VISION_MAX_PX * 0.75)), (255, 255, 255))
            images.append(img)
        return images

