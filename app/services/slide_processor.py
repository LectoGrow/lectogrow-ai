import base64
import io
import os
import logging
import subprocess
import tempfile
from PIL import Image
from pdf2image import convert_from_bytes
from app.models.analysis import SlideContent

SUPPORTED_SLIDE_FORMATS = {".pdf", ".ppt", ".pptx"}
VISION_MAX_PX = 768

logger = logging.getLogger(__name__)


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

            return self._pptx_to_images(file_bytes, ext)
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

    async def process_with_images(
        self, file_bytes: bytes, file_name: str
    ) -> tuple[list[SlideContent], list[Image.Image]]:
        """전체 파이프라인 + 원본 이미지 리스트 반환 (slide-images 업로드용)"""
        images = self.convert_to_images(file_bytes, file_name)
        results = []
        for idx, img in enumerate(images):
            result = await self.recognize_slide(image=img, slide_number=idx + 1)
            results.append(result)
        return results, images

    # ── 내부 유틸 ──────────────────────────────────────

    def _resize_for_vision(self, image: Image.Image) -> Image.Image:
        """이미지를 Vision API 용 저해상도(768px)로 리사이즈한다."""
        w, h = image.size
        max_dim = max(w, h)
        if max_dim <= VISION_MAX_PX:
            return image
        ratio = VISION_MAX_PX / max_dim
        new_size = (int(w * ratio), int(h * ratio))
        return image.resize(new_size, Image.Resampling.LANCZOS)

    @staticmethod
    def _image_to_base64(image: Image.Image) -> str:
        """PIL Image → base64 문자열"""
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    @staticmethod
    def _pptx_to_images(file_bytes: bytes, ext: str = ".pptx") -> list[Image.Image]:
        """
        PPT/PPTX → 페이지별 이미지 변환.
        LibreOffice headless가 설치되어 있으면 실제 렌더링, 없으면 플레이스홀더.
        """
        try:
            return SlideProcessor._pptx_via_libreoffice(file_bytes, ext)
        except (FileNotFoundError, RuntimeError, OSError) as e:
            logger.warning(f"LibreOffice 변환 실패, 플레이스홀더 사용: {e}")
            return SlideProcessor._pptx_placeholder(file_bytes, ext)

    @staticmethod
    def _pptx_via_libreoffice(file_bytes: bytes, ext: str = ".pptx") -> list[Image.Image]:
        """PPT/PPTX → LibreOffice headless → PDF → pdf2image → PIL Image 리스트"""
        # macOS: soffice, Linux/Windows: libreoffice
        lo_cmd = None
        for candidate in ("soffice", "libreoffice"):
            try:
                subprocess.run([candidate, "--version"], capture_output=True, timeout=10)
                lo_cmd = candidate
                break
            except (FileNotFoundError, OSError):
                continue
        if lo_cmd is None:
            raise FileNotFoundError("LibreOffice(soffice)가 설치되어 있지 않습니다")

        with tempfile.TemporaryDirectory() as tmpdir:
            input_name = f"input{ext}"
            input_path = os.path.join(tmpdir, input_name)
            with open(input_path, "wb") as f:
                f.write(file_bytes)

            result = subprocess.run(
                [lo_cmd, "--headless", "--convert-to", "pdf",
                 "--outdir", tmpdir, input_path],
                capture_output=True, timeout=120,
            )
            if result.returncode != 0:
                raise RuntimeError(f"LibreOffice 변환 실패: {result.stderr.decode()}")

            pdf_path = os.path.join(tmpdir, "input.pdf")
            if not os.path.exists(pdf_path):
                raise RuntimeError("LibreOffice PDF 변환 결과 파일을 찾을 수 없습니다")

            with open(pdf_path, "rb") as f:
                return list(convert_from_bytes(f.read()))

    @staticmethod
    def _pptx_placeholder(file_bytes: bytes, ext: str = ".pptx") -> list[Image.Image]:
        """폴백: 슬라이드 수만큼 빈 이미지 생성"""
        slide_count = 1
        if ext == ".pptx":
            try:
                from pptx import Presentation
                prs = Presentation(io.BytesIO(file_bytes))
                slide_count = len(prs.slides)
            except Exception:
                pass
        # .ppt(구형 바이너리)는 python-pptx로 열 수 없으므로 1장으로 처리
        return [
            Image.new("RGB", (VISION_MAX_PX, int(VISION_MAX_PX * 0.75)), (255, 255, 255))
            for _ in range(slide_count)
        ]
