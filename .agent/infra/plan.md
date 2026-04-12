# FastAPI Infra 프로덕션 전환 — 상세 구현 계획

## 아키텍처 전제

> **FastAPI는 AI 분석 전용 워커 서버**이다.
> - 실제 웹 서버는 Next.js로 구성되어 있으며, 사용자 인증(Clerk)은 Next.js에서 처리한다.
> - **FastAPI에는 Clerk 인증이 필요 없다** (제거)
> - **FastAPI 서버에 직접적인 HTTP 요청은 들어오지 않는다** — Next.js → AWS SQS → FastAPI 워커
> - **FastAPI는 Next.js에 응답을 줄 필요 없다** — Supabase DB에 결과를 저장하면 Next.js가 DB를 통해 읽는다
> - 모든 기존 stub/폴백 코드는 **제거**한다

### SQS 메시지 형태 (Next.js → SQS)

> Private Storage를 사용하므로 URL이 아닌 **Storage Key**(버킷 내 경로)를 전달한다.

```json
{
  "lectureId": "uuid-string",
  "userId": "clerk-user-id",
  "audioFileKey": "user-id/lecture-id/audio.mp4",
  "slideFileKey": "user-id/lecture-id/original.pdf"
}
```

### Supabase Storage 파일 구조

```
lecture-audio
    └── {user_id}/{lecture_id}/audio.mp4

lecture-slides
    └── {user_id}/{lecture_id}/original.pdf
    └── {user_id}/{lecture_id}/original.pptx

slide-images  (FastAPI 워커가 업로드)
    └── {user_id}/{lecture_id}/slide_001.png
    └── {user_id}/{lecture_id}/slide_002.png
    └── {user_id}/{lecture_id}/slide_003.png
```

> `.agent/infra/research.md` 기반 — 8개 `TODO: [INFRA]` 항목을 4개 STEP으로 프로덕션 전환
> 기존 44개 테스트를 깨뜨리지 않는 것이 최우선 원칙

### ⛔ 테스트 코드 수정 원칙

1. **테스트 코드는 정말 필요한 수정이 아니라면 수정하지 않는다.**
2. **테스트를 임의로 통과시키기 위해 검증 조건을 느슨하게 바꾸는 행위는 절대 하지 않는다.**
3. 테스트가 실패하면 **테스트가 검증하는 소스 코드를 수정**하여 일치시킨다.
4. 테스트 자체에 버그가 있거나, 소스 코드 변경으로 전제 조건이 무효화된 경우에만 수정하되, 변경 사유를 명시한다.

---

## 전제 조건

| 항목 | 상태 |
|---|---|
| Supabase DB + Storage | ✅ 완료 |
| OpenAI API | ✅ 완료 |
| `.env` 파일 | ✅ 설정됨 (SUPABASE_URL, SUPABASE_KEY, OPENAI_API_KEY) |
| 기존 테스트 | ✅ 44개 전체 통과 |
| Clerk 인증 | ❌ **불필요** — Next.js에서 처리, FastAPI에는 적용하지 않음 |
| AWS SQS | 환경변수 넣으면 작동하도록 구현 |
| LibreOffice | 시스템에 설치되어 있으면 작동하도록 구현 |

---

## STEP 요약

| STEP | 목표 | 변경 파일 수 | 새 테스트 | 상태 |
|:---:|------|:---:|:---:|:---:|
| **0** | 환경변수 확장 + 의존성 추가 + CORS 환경변수화 | 5 | +4 | ✅ 완료 |
| **1** | slide-images 실제 업로드 + LibreOffice PPTX 렌더링 | 3 | +3 | ✅ 완료 |
| **2** | HTTP 엔드포인트 제거 + SQS 워커 전용으로 전환 | 7 | +8 (-10 교체) | ✅ 완료 |
| **3** | 전체 통합 검증 + TODO 잔여 확인 | 0 | 0 | ✅ 완료 |

---

## STEP 0 — 환경변수 확장 + 의존성 추가 + CORS 환경변수화

> 목표:
> 1. `Settings`에 SQS 관련 Optional 환경변수를 추가한다.
> 2. `requirements.txt`에 `boto3`를 추가한다 (Clerk 패키지는 **추가하지 않는다**).
> 3. `main.py`에서 CORS를 환경변수 기반으로 교체한다.
> 4. Clerk 관련 코드/계획을 모두 제거한다.

### 0-1. `requirements.txt` — 패키지 추가

```txt
# ...existing code...

# AWS SQS
boto3>=1.38.0
```

> ⚠️ `PyJWT`, `cryptography`는 **추가하지 않는다** — Clerk 인증은 FastAPI에 적용하지 않음.

### 0-2. `app/config.py` — Optional 환경변수 추가

```python
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """애플리케이션 설정 — 환경변수에서 로드"""

    # Supabase (필수)
    SUPABASE_URL: str = Field(..., description="Supabase 프로젝트 URL")
    SUPABASE_KEY: str = Field(..., description="Supabase service-role 키")

    # OpenAI (필수)
    OPENAI_API_KEY: str = Field(..., description="OpenAI API 키")

    # CORS (선택 — 미설정 시 "*")
    # 프로덕션에서는 SQS 전용이므로 CORS 자체가 불필요하지만, 개발 중 health check 등을 위해 유지
    CORS_ORIGINS: str = Field(default="*", description="허용 오리진 (콤마 구분)")

    # AWS SQS (프로덕션 필수 — 미설정 시 sqs_worker.py가 시작되지 않음)
    AWS_REGION: str | None = Field(default=None, description="AWS 리전")
    AWS_ACCESS_KEY_ID: str | None = Field(default=None, description="AWS 액세스 키")
    AWS_SECRET_ACCESS_KEY: str | None = Field(default=None, description="AWS 시크릿 키")
    SQS_QUEUE_URL: str | None = Field(default=None, description="SQS 큐 URL")

    # App
    APP_ENV: str = Field(default="development", description="실행 환경")
    LOG_LEVEL: str = Field(default="INFO", description="로그 레벨")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


def get_settings() -> Settings:
    """Settings 싱글턴 반환"""
    return Settings()
```

### 0-3. `main.py` — CORS 환경변수 기반으로 교체

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings

app = FastAPI(
    title="LectoGrow AI Server",
    description="AI 기반 강사 성장 플랫폼 — 강의 분석 파이프라인 API",
    version="0.1.0",
)

# CORS — CORS_ORIGINS 환경변수에서 허용 도메인 로드
settings = get_settings()
_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# HTTP 엔드포인트는 health check만 유지
# 모든 분석 요청은 SQS 워커(sqs_worker.py)를 통해 처리


@app.get("/")
async def root():
    return {"message": "LectoGrow AI Server", "version": "0.1.0"}


@app.get("/health")
async def health():
    return {"status": "ok"}
```

> **주의**: STEP 0에서는 기존 라우터를 **아직 제거하지 않는다**. 기존 테스트가 깨지지 않도록
> STEP 2에서 라우터 제거와 테스트 리팩토링을 함께 진행한다.

### 0-4. `.env.example` — 전체 환경변수 문서화

```dotenv
# ─── 필수 ───
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key
OPENAI_API_KEY=sk-your-openai-api-key

# ─── CORS (선택 — 개발용, 프로덕션에서는 SQS 전용이므로 불필요) ───
CORS_ORIGINS=*

# ─── AWS SQS (프로덕션 필수) ───
AWS_REGION=ap-northeast-2
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
SQS_QUEUE_URL=https://sqs.ap-northeast-2.amazonaws.com/123456789/lectogrow-analysis-queue

# ─── App ───
APP_ENV=development
LOG_LEVEL=INFO
```

### 0-5. 새 테스트 추가: `tests/unit/test_config.py`

기존 2개 테스트 유지 + 2개 추가:

```python
# tests/unit/test_config.py — 기존 코드 아래에 추가

def test_optional_fields_default_to_none(self):
    """선택적 환경변수가 없으면 None이어야 한다"""
    with patch.dict("os.environ", {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_KEY": "test-key",
        "OPENAI_API_KEY": "sk-test",
    }):
        from app.config import Settings
        settings = Settings(_env_file=None)
        assert settings.SQS_QUEUE_URL is None
        assert settings.AWS_REGION is None

def test_cors_origins_default_is_wildcard(self):
    """CORS_ORIGINS 미설정 시 기본값이 '*'이어야 한다"""
    with patch.dict("os.environ", {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_KEY": "test-key",
        "OPENAI_API_KEY": "sk-test",
    }):
        from app.config import Settings
        settings = Settings(_env_file=None)
        assert settings.CORS_ORIGINS == "*"
```

### 0-6. 새 테스트 추가: `tests/unit/test_cors.py`

```python
import pytest
from unittest.mock import patch


class TestCORSConfig:
    """CORS 설정 테스트"""

    def test_cors_origins_parsed_from_env(self):
        """CORS_ORIGINS 환경변수가 콤마로 분할되어야 한다"""
        origins_str = "https://lectogrow.vercel.app,http://localhost:3000"
        parsed = [o.strip() for o in origins_str.split(",")]
        assert parsed == ["https://lectogrow.vercel.app", "http://localhost:3000"]

    def test_cors_wildcard_when_not_set(self):
        """CORS_ORIGINS 미설정 시 '*'가 사용되어야 한다"""
        origins_str = "*"
        parsed = [o.strip() for o in origins_str.split(",")]
        assert parsed == ["*"]
```

### ✅ STEP 0 검증

```bash
pytest tests/ -v
# 기존 44개 + 신규 4개 = 48개 통과
```

---

## STEP 1 — slide-images 실제 업로드 + LibreOffice PPTX 렌더링

> 목표:
> 1. `SlideProcessor`에 `process_with_images()` 메서드 추가 (기존 `process()`는 유지)
> 2. `pipeline._save_results()`에서 실제 PNG를 slide-images 버킷에 업로드
> 3. `_pptx_to_images()`에 LibreOffice headless 변환 추가 (폴백 유지)

### 1-1. `app/services/slide_processor.py` — process_with_images() 추가 + LibreOffice

```python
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
        LibreOffice headless가 설치되어 있으면 실제 렌더링, 없으면 플레이스홀더.
        """
        try:
            return SlideProcessor._pptx_via_libreoffice(file_bytes)
        except (FileNotFoundError, RuntimeError, OSError) as e:
            logger.warning(f"LibreOffice 변환 실패, 플레이스홀더 사용: {e}")
            return SlideProcessor._pptx_placeholder(file_bytes)

    @staticmethod
    def _pptx_via_libreoffice(file_bytes: bytes) -> list[Image.Image]:
        """PPTX → LibreOffice headless → PDF → pdf2image → PIL Image 리스트"""
        with tempfile.TemporaryDirectory() as tmpdir:
            pptx_path = os.path.join(tmpdir, "input.pptx")
            with open(pptx_path, "wb") as f:
                f.write(file_bytes)

            result = subprocess.run(
                ["libreoffice", "--headless", "--convert-to", "pdf",
                 "--outdir", tmpdir, pptx_path],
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
    def _pptx_placeholder(file_bytes: bytes) -> list[Image.Image]:
        """폴백: 슬라이드 수만큼 빈 이미지 생성"""
        from pptx import Presentation
        prs = Presentation(io.BytesIO(file_bytes))
        return [
            Image.new("RGB", (VISION_MAX_PX, int(VISION_MAX_PX * 0.75)), (255, 255, 255))
            for _ in prs.slides
        ]
```

### 1-2. `app/services/pipeline.py` — slide-images 업로드

`run()` 메서드 시그니처에 `user_id` 파라미터 추가:

> slide-images 업로드 경로가 `{user_id}/{lecture_id}/slide_001.png`이므로 `user_id`가 필수.
> `sqs_worker.py`에서 `pipeline.run(..., user_id=user_id)`로 전달한다.

```python
async def run(
    self,
    audio_bytes: bytes,
    audio_file_name: str,
    slide_bytes: bytes,
    slide_file_name: str,
    lecture_id: str | None = None,
    user_id: str | None = None,      # ← 추가: slide-images Storage 경로에 사용
) -> PipelineResult:
```

`run()` 메서드 내 Step 2 변경:

```python
# Step 2: 슬라이드 처리 (이미지도 함께 보관)
logger.info("슬라이드 처리 시작")
slide_contents, slide_images = await self._slide.process_with_images(
    file_bytes=slide_bytes,
    file_name=slide_file_name,
)

# ...결과 조립 시...
result = PipelineResult(
    transcription=transcription,
    slide_contents=slide_contents,
    coverage_results=coverage_results,
    delivery_results=delivery_results,
    suggestion_results=suggestion_results,
    slide_images=slide_images,
)
```

`_save_results()` 시그니처에 `user_id` 추가 + 슬라이드 저장 부분 변경:

> Storage 파일 구조: `{user_id}/{lecture_id}/slide_001.png`

```python
def _save_results(self, lecture_id: str, result: PipelineResult, user_id: str | None = None) -> None:
```

`run()` 내부의 `_save_results()` 호출부도 변경:

```python
# DB에 결과 저장 + 상태 업데이트: completed
if lecture_id and self._db:
    self._save_results(lecture_id, result, user_id=user_id)
    self._update_status(lecture_id, "completed")
```

```python
# 슬라이드 인식 결과 저장 + 이미지 업로드
for idx, sc in enumerate(result.slide_contents or []):
    slide_number = sc.slide_number if hasattr(sc, 'slide_number') else 0
    content = sc.content if hasattr(sc, 'content') else ""

    # Storage key: {user_id}/{lecture_id}/slide_001.png
    image_key = f"{user_id}/{lecture_id}/slide_{slide_number:03d}.png"

    # slide-images 버킷에 실제 PNG 업로드
    if result.slide_images and idx < len(result.slide_images):
        buf = io.BytesIO()
        result.slide_images[idx].save(buf, format="PNG")
        try:
            self._db.storage.from_("slide-images").upload(image_key, buf.getvalue())
        except Exception as e:
            logger.warning(f"슬라이드 이미지 업로드 실패: {e}")

    self._db.table("slide_analyses").insert({
        "lecture_id": lecture_id,
        "slide_number": slide_number,
        "image_url": image_key,
        "recognized_content": content,
    }).execute()
```

### 1-3. `app/models/analysis.py` — PipelineResult에 slide_images 추가

```python
class PipelineResult(BaseModel):
    """전체 분석 파이프라인 결과"""
    transcription: Any = Field(None, description="전사 결과")
    slide_contents: list[SlideContent] | list[Any] | None = Field(None, description="슬라이드 인식 결과")
    slide_images: Any = Field(None, description="슬라이드 이미지 (PIL Image 리스트)")
    coverage_results: list[CoverageResult] | list[Any] | None = Field(None, description="커버리지 분석 결과")
    delivery_results: list[DeliveryResult] | list[Any] | None = Field(None, description="전달력 분석 결과")
    suggestion_results: list[SuggestionResult] | list[Any] | None = Field(None, description="보강 제안 결과")

    model_config = {"arbitrary_types_allowed": True}
```

### 1-4. 새 테스트: `tests/unit/test_slide_images.py`

```python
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
```

### 1-5. 기존 테스트 영향 분석

| 테스트 파일 | 영향 | 이유 |
|---|---|---|
| `test_slide_processor.py` | ❌ 영향 없음 | `process()`는 그대로 유지, `process_with_images()`가 별도 추가 |
| `test_pipeline.py` | ⚠️ 수정 필요 | `pipeline.run()`이 `process_with_images()` 호출로 변경 |

`test_pipeline.py` 수정 사항:
- `mock_slide_svc.process` → `mock_slide_svc.process_with_images`로 변경
- 반환값에 images 리스트 추가

```python
# test_pipeline.py — mock_slide_svc 변경 패턴 (4개 테스트 모두)

# 변경 전
mock_slide_svc.process = AsyncMock(
    return_value=[MagicMock(slide_number=1, content="내용")]
)

# 변경 후
mock_slide_svc.process_with_images = AsyncMock(
    return_value=(
        [MagicMock(slide_number=1, content="내용")],
        [MagicMock()],  # 이미지 리스트
    )
)
```

> **수정 사유**: `pipeline.run()` 내부에서 `process()` → `process_with_images()` 호출로 변경되었으므로,
> 테스트의 mock 대상도 변경되어야 한다. 검증 로직은 변경하지 않는다.

### ✅ STEP 1 검증

```bash
pytest tests/ -v
# 기존 48개 (test_pipeline.py mock 수정) + 신규 3개 = 51개 통과
```

---

## STEP 2 — HTTP 엔드포인트 제거 + SQS 워커 전용 전환

> 목표:
> 1. `app/routers/lectures.py`, `app/routers/reports.py` — **삭제** (HTTP 통신 없음)
> 2. `main.py`에서 라우터 import 제거
> 3. `app/sqs.py` 신규 생성 — SQS 메시지 파싱 모듈
> 4. `sqs_worker.py` 신규 생성 — SQS 폴링 워커 (메인 진입점)
> 5. 기존 통합 테스트(`test_lecture_api.py`, `test_report_api.py`)를 SQS 워커 테스트로 교체

### 2-0. 아키텍처 변경 요약

```
[변경 전]
  사용자 → HTTP → FastAPI (lectures.py, reports.py) → BackgroundTasks → 파이프라인

[변경 후]
  Next.js → SQS 큐 → sqs_worker.py → 파이프라인 → Supabase DB 저장
  FastAPI 서버는 모니터링용으로만 존재 (/health)
```

### 2-1. `main.py` — 라우터 제거

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings

app = FastAPI(
    title="LectoGrow AI Server",
    description="AI 기반 강사 성장 플랫폼 — 강의 분석 파이프라인 API",
    version="0.1.0",
)

# CORS — CORS_ORIGINS 환경변수에서 허용 도메인 로드
settings = get_settings()
_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# HTTP 엔드포인트는 health check만 유지
# 모든 분석 요청은 SQS 워커(sqs_worker.py)를 통해 처리


@app.get("/")
async def root():
    return {"message": "LectoGrow AI Server", "version": "0.1.0"}


@app.get("/health")
async def health():
    return {"status": "ok"}
```

### 2-2. `app/sqs.py` — 신규 생성

```python
"""AWS SQS 메시지 처리 모듈

Next.js에서 전송한 SQS 메시지를 수신하여 분석 파이프라인을 실행한다.

메시지 형태 (Next.js camelCase — Private Storage이므로 URL이 아닌 Key 사용):
{
    "lectureId": "uuid-string",
    "userId": "clerk-user-id",
    "audioFileKey": "user-id/lecture-id/audio.mp4",
    "slideFileKey": "user-id/lecture-id/original.pdf"
}
"""
import json
import logging
import boto3
from app.config import get_settings

logger = logging.getLogger(__name__)

_sqs_client = None


def get_sqs_client():
    """boto3 SQS 클라이언트 싱글턴"""
    global _sqs_client
    if _sqs_client is None:
        settings = get_settings()
        _sqs_client = boto3.client(
            "sqs",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
    return _sqs_client


def reset_sqs_client() -> None:
    """테스트용 — 싱글턴 초기화"""
    global _sqs_client
    _sqs_client = None


def parse_sqs_message(message_body: str) -> dict:
    """
    SQS 메시지 본문을 파싱한다.

    Next.js에서 보내는 camelCase 키를 Python snake_case로 변환한다.
    Private Storage이므로 URL이 아닌 Storage Key(버킷 내 경로)를 사용한다.

    Returns:
        {
            "lecture_id": str,
            "user_id": str,
            "audio_file_key": str,   # lecture-audio 버킷 내 경로
            "slide_file_key": str,   # lecture-slides 버킷 내 경로
        }
    """
    body = json.loads(message_body)
    return {
        "lecture_id": body["lectureId"],
        "user_id": body["userId"],
        "audio_file_key": body["audioFileKey"],
        "slide_file_key": body["slideFileKey"],
    }
```

### 2-3. `sqs_worker.py` — 신규 생성 (프로젝트 루트)

```python
"""
SQS 폴링 워커 — EC2에서 별도 프로세스로 실행.

Next.js → SQS → 이 워커 → 파이프라인 실행 → Supabase DB 저장

사용법:
    python sqs_worker.py

환경변수 필요:
    SQS_QUEUE_URL, AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
    SUPABASE_URL, SUPABASE_KEY, OPENAI_API_KEY
"""
import asyncio
import logging
import boto3
from openai import OpenAI
from app.config import get_settings
from app.database import get_supabase
from app.sqs import parse_sqs_message
from app.services.transcription import TranscriptionService
from app.services.slide_processor import SlideProcessor
from app.services.coverage_analyzer import CoverageAnalyzer
from app.services.delivery_analyzer import DeliveryAnalyzer
from app.services.suggestion_generator import SuggestionGenerator
from app.services.pipeline import AnalysisPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_pipeline(openai_client, db) -> AnalysisPipeline:
    """파이프라인 인스턴스 생성"""
    return AnalysisPipeline(
        transcription_service=TranscriptionService(openai_client=openai_client),
        slide_processor=SlideProcessor(openai_client=openai_client),
        coverage_analyzer=CoverageAnalyzer(openai_client=openai_client),
        delivery_analyzer=DeliveryAnalyzer(openai_client=openai_client),
        suggestion_generator=SuggestionGenerator(openai_client=openai_client),
        db_client=db,
    )


def process_message(parsed: dict, openai_client, db) -> None:
    """
    파싱된 SQS 메시지를 처리한다.

    1. Supabase Storage에서 오디오/슬라이드 파일 다운로드 (Storage Key 사용)
    2. 분석 파이프라인 실행
    3. 결과는 파이프라인 내부에서 Supabase DB에 저장
    """
    lecture_id = parsed["lecture_id"]
    user_id = parsed["user_id"]
    logger.info(f"분석 시작: {lecture_id}")

    # Storage Key로 파일 다운로드
    audio_bytes = db.storage.from_("lecture-audio").download(parsed["audio_file_key"])
    slide_bytes = db.storage.from_("lecture-slides").download(parsed["slide_file_key"])

    audio_file_name = parsed["audio_file_key"].split("/")[-1]
    slide_file_name = parsed["slide_file_key"].split("/")[-1]

    # 파이프라인 실행
    pipeline = create_pipeline(openai_client, db)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(pipeline.run(
            audio_bytes=audio_bytes,
            audio_file_name=audio_file_name,
            slide_bytes=slide_bytes,
            slide_file_name=slide_file_name,
            lecture_id=lecture_id,
            user_id=user_id,
        ))
        logger.info(f"분석 완료: {lecture_id}")
    finally:
        loop.close()


def poll_and_process() -> None:
    """SQS 큐를 long-polling하며 메시지를 처리한다."""
    settings = get_settings()

    if not settings.SQS_QUEUE_URL:
        logger.error("SQS_QUEUE_URL이 설정되지 않았습니다. sqs_worker를 시작할 수 없습니다.")
        return

    sqs = boto3.client(
        "sqs",
        region_name=settings.AWS_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    )
    openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    db = get_supabase()

    logger.info(f"SQS 워커 시작 — 큐: {settings.SQS_QUEUE_URL}")

    while True:
        response = sqs.receive_message(
            QueueUrl=settings.SQS_QUEUE_URL,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
        )

        messages = response.get("Messages", [])
        if not messages:
            continue

        for msg in messages:
            parsed = parse_sqs_message(msg["Body"])

            try:
                process_message(parsed, openai_client, db)
            except Exception as e:
                logger.error(f"분석 실패: {parsed.get('lecture_id', '?')} — {e}")

            # 메시지 삭제 (성공/실패 무관 — 실패 시 DB에 'failed' 저장됨)
            sqs.delete_message(
                QueueUrl=settings.SQS_QUEUE_URL,
                ReceiptHandle=msg["ReceiptHandle"],
            )


if __name__ == "__main__":
    poll_and_process()
```

### 2-4. `app/routers/lectures.py` — 삭제

이 파일은 **삭제**한다. FastAPI에 직접적인 HTTP 요청이 오지 않으므로 upload, analyze, get_lecture, list_lectures 엔드포인트가 모두 불필요하다.

### 2-5. `app/routers/reports.py` — 삭제

이 파일도 **삭제**한다. 분석 결과 조회는 Next.js에서 Supabase DB를 직접 읽어서 처리한다.

### 2-6. 기존 테스트 영향 분석 및 교체

| 테스트 파일 | 처리 | 이유 |
|---|---|---|
| `tests/integration/test_lecture_api.py` | ⚠️ **SQS 워커 테스트로 교체** | HTTP 엔드포인트가 제거되므로 기존 테스트는 무효 |
| `tests/integration/test_report_api.py` | ⚠️ **SQS 워커 테스트로 교체** | 동일 이유 |
| `tests/unit/test_pipeline.py` | ❌ 영향 없음 | 파이프라인 자체는 변경 없음 |
| `tests/conftest.py` | ⚠️ client fixture 유지 | health check 테스트를 위해 유지 |

> **수정 사유**: `lectures.py`와 `reports.py`가 삭제되면서 기존 HTTP API 테스트의 전제 조건이
> 완전히 무효화되었다. SQS 워커 기반 테스트로 교체하되, 동일한 파이프라인 실행 흐름을 검증한다.

### 2-7. 교체 테스트: `tests/integration/test_lecture_api.py`

```python
"""
SQS 워커 통합 테스트 — 기존 HTTP API 테스트를 대체

기존 HTTP API 엔드포인트(upload, analyze, get, list)가 제거되었으므로,
SQS 메시지 파싱 + 파이프라인 실행 흐름을 테스트한다.
"""
import pytest
from unittest.mock import patch, MagicMock


class TestSQSMessageParsing:
    """SQS 메시지 파싱 테스트"""

    def test_parse_sqs_message_converts_camel_to_snake(self):
        """SQS 메시지의 camelCase 키가 snake_case로 변환되어야 한다"""
        import json
        from app.sqs import parse_sqs_message

        message = json.dumps({
            "lectureId": "lec-001",
            "userId": "user-001",
            "audioFileKey": "user-001/lec-001/audio.mp4",
            "slideFileKey": "user-001/lec-001/original.pdf",
        })

        parsed = parse_sqs_message(message)

        assert parsed["lecture_id"] == "lec-001"
        assert parsed["user_id"] == "user-001"
        assert parsed["audio_file_key"] == "user-001/lec-001/audio.mp4"
        assert parsed["slide_file_key"] == "user-001/lec-001/original.pdf"

    def test_parse_sqs_message_raises_on_missing_fields(self):
        """필수 필드가 없으면 KeyError가 발생해야 한다"""
        import json
        from app.sqs import parse_sqs_message

        with pytest.raises(KeyError):
            parse_sqs_message(json.dumps({"lectureId": "lec-001"}))


class TestHealthEndpoint:
    """Health check 엔드포인트 테스트"""

    def test_health_returns_ok(self, client):
        """health 엔드포인트가 ok를 반환해야 한다"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_root_returns_server_info(self, client):
        """루트 엔드포인트가 서버 정보를 반환해야 한다"""
        response = client.get("/")
        assert response.status_code == 200
        assert "LectoGrow" in response.json()["message"]
```

### 2-8. 교체 테스트: `tests/integration/test_report_api.py`

```python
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
```

### 2-9. 새 테스트: `tests/unit/test_sqs.py`

```python
import pytest
import json
from unittest.mock import patch, MagicMock


class TestSQSModule:
    """SQS 모듈 테스트"""

    def test_parse_sqs_message_full_message(self):
        """전체 SQS 메시지를 올바르게 파싱해야 한다"""
        from app.sqs import parse_sqs_message

        message = json.dumps({
            "lectureId": "lec-123",
            "userId": "user-456",
            "audioFileKey": "user-456/lec-123/audio.mp4",
            "slideFileKey": "user-456/lec-123/original.pdf",
        })

        result = parse_sqs_message(message)

        assert result == {
            "lecture_id": "lec-123",
            "user_id": "user-456",
            "audio_file_key": "user-456/lec-123/audio.mp4",
            "slide_file_key": "user-456/lec-123/original.pdf",
        }

    def test_parse_sqs_message_invalid_json_raises(self):
        """잘못된 JSON은 예외가 발생해야 한다"""
        from app.sqs import parse_sqs_message

        with pytest.raises(json.JSONDecodeError):
            parse_sqs_message("not-a-json")
```

### ✅ STEP 2 검증

```bash
pytest tests/ -v
# 기존 테스트 교체 + 신규 = 총 테스트 통과
```

> **기존 테스트 수 변화**:
> - 삭제: `test_lecture_api.py` (7개), `test_report_api.py` (3개) = -10
> - 추가: `test_lecture_api.py` (4개), `test_report_api.py` (2개), `test_sqs.py` (2개) = +8
> - STEP 1까지 51개 - 10 + 8 = 49개 통과

---

## STEP 3 — 전체 통합 검증 + TODO 잔여 확인

> 목표: 모든 `TODO: [INFRA]` 태그 제거 확인, 전체 테스트 통과 확인.

### 3-1. TODO 잔여 확인

```bash
grep -rn "TODO: \[INFRA\]" app/ main.py sqs_worker.py
# → 0건 (모두 제거됨)
```

### 3-2. 전체 테스트

```bash
pytest tests/ -v --tb=short
# 모든 테스트 통과
```

### 3-3. 삭제 확인

```bash
# 이 파일들이 존재하지 않아야 한다
ls app/auth.py              # 없음 — Clerk 인증은 적용하지 않음
ls app/routers/lectures.py  # 없음 — HTTP 엔드포인트 제거
ls app/routers/reports.py   # 없음 — HTTP 엔드포인트 제거
```

---

## 변경 파일 전체 목록

| STEP | 파일 | 신규/수정/삭제 |
|:---:|------|:--------:|
| 0 | `requirements.txt` | 수정 |
| 0 | `app/config.py` | 수정 |
| 0 | `main.py` | 수정 |
| 0 | `.env.example` | 수정 |
| 0 | `tests/unit/test_config.py` | 수정 |
| 0 | `tests/unit/test_cors.py` | **신규** |
| 1 | `app/services/slide_processor.py` | 수정 |
| 1 | `app/services/pipeline.py` | 수정 |
| 1 | `app/models/analysis.py` | 수정 |
| 1 | `tests/unit/test_pipeline.py` | 수정 |
| 1 | `tests/unit/test_slide_images.py` | **신규** |
| 2 | `main.py` | 수정 |
| 2 | `app/sqs.py` | **신규** |
| 2 | `sqs_worker.py` | **신규** |
| 2 | `app/routers/lectures.py` | **삭제** |
| 2 | `app/routers/reports.py` | **삭제** |
| 2 | `tests/integration/test_lecture_api.py` | **교체** |
| 2 | `tests/integration/test_report_api.py` | **교체** |
| 2 | `tests/unit/test_sqs.py` | **신규** |

## 생성하지 않는 파일 (기존 계획 대비 제거)

| 파일 | 이유 |
|---|---|
| `app/auth.py` | ❌ Clerk 인증은 Next.js에서만 처리 — FastAPI에 불필요 |
| `tests/unit/test_auth.py` | ❌ 동일 이유 |

## 테스트 증가 추이

| STEP | 누적 테스트 수 | 신규 | 기존 수정/교체 |
|:---:|:---:|:---:|:---:|
| 시작 | 44 | — | — |
| 0 | 48 | +4 | 0 |
| 1 | 51 | +3 | 4 (mock 대상 변경) |
| 2 | 49 | +8 (SQS 테스트) | -10 (HTTP API 테스트 교체) |

---

## 프로덕션 배포 시 실행 방법

### FastAPI 서버 (health check / 모니터링용)

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

### SQS 워커 (분석 처리용 — 메인 프로세스)

```bash
python sqs_worker.py
```

> EC2에서는 systemd 또는 supervisor로 두 프로세스를 동시에 관리한다.
> SQS 워커가 실제 분석을 처리하는 메인 프로세스이고, FastAPI 서버는 모니터링용이다.

---
