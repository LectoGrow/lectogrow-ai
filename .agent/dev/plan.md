# LectoGrow AI Server — MVP1 개발 계획

> FastAPI AI 서버 (lectogrow-ai) MVP1 개발 계획서
> 대상 기능: 기능 01 (업로드 & 전사), 기능 02 (교차 분석), 기능 03 (전달력 리포트), 기능 04 (보강 제안)
> 방법론: TDD (Test-Driven Development) — 각 스텝마다 테스트를 먼저 작성하고 구현으로 통과시킨다.

---

## ⚠️ 인프라 현황 및 임시 처리 방침

### 현재 구축 완료된 인프라

| 인프라 | 상태 | 비고 |
|---|---|---|
| **Supabase** | ✅ 사용 가능 | DB(PostgreSQL) + Storage 모두 사용 가능 |

### 아직 구축되지 않은 인프라 — 임시 처리 필수

| 인프라 | 상태 | 임시 처리 방안 | 추후 수정 사항 |
|---|---|---|---|
| **AWS SQS** | ❌ 미구축 | SQS 워커 대신 **FastAPI 엔드포인트로 직접 분석 요청** 수신 (동기/백그라운드 태스크) | SQS 폴링 워커로 전환 |
| **AWS EC2** | ❌ 미구축 | **로컬 개발 서버**에서 실행 | EC2 배포 스크립트 및 CI/CD 구성 |
| **Next.js 프론트엔드** | ❌ 미구축 | **HTTP 테스트 파일 + pytest**로 API 검증 | Next.js API Routes에서 호출하도록 연동 |
| **Clerk 인증** | ❌ 미구축 | **인증 미들웨어 스킵**, `user_id`를 요청 파라미터로 직접 전달 | Clerk JWT 검증 미들웨어 추가 |

### 임시 처리 코드 표기 규칙

```python
# TODO: [INFRA] SQS 워커 전환 시 이 엔드포인트는 제거
# TODO: [INFRA] Clerk 인증 미들웨어 추가 후 user_id 파라미터 제거
# TODO: [INFRA] EC2 배포 시 환경변수 설정 필요
```

> **모든 임시 처리 코드에는 `# TODO: [INFRA]` 주석을 반드시 붙인다.** 추후 인프라 구축 시 이 태그로 일괄 검색하여 수정한다.

---

## 프로젝트 구조 (최종 목표)

```
lectogrow-ai/
├── main.py                     # FastAPI 앱 진입점
├── requirements.txt            # 의존성
├── .env.example                # 환경변수 템플릿
├── .env                        # 환경변수 (gitignore)
│
├── app/
│   ├── __init__.py
│   ├── config.py               # 환경변수·설정 관리
│   ├── database.py             # Supabase 클라이언트 초기화
│   │
│   ├── models/                 # Pydantic 스키마 (요청·응답·DB 모델)
│   │   ├── __init__.py
│   │   ├── lecture.py          # 강의 관련 스키마
│   │   ├── transcription.py   # 전사 관련 스키마
│   │   ├── analysis.py        # 분석 결과 스키마 (커버리지·전달력·제안)
│   │   └── common.py          # 공통 응답 스키마
│   │
│   ├── routers/                # API 라우터
│   │   ├── __init__.py
│   │   ├── lectures.py         # 강의 CRUD + 분석 트리거
│   │   └── reports.py          # 분석 결과 조회
│   │
│   ├── services/               # 비즈니스 로직
│   │   ├── __init__.py
│   │   ├── transcription.py    # 음성 전사 서비스
│   │   ├── slide_processor.py  # 슬라이드 이미지 변환 + Vision 인식
│   │   ├── coverage_analyzer.py    # 교차 분석 (기능 02)
│   │   ├── delivery_analyzer.py    # 전달력 분석 (기능 03)
│   │   ├── suggestion_generator.py # 보강 제안 (기능 04)
│   │   └── pipeline.py        # 전체 파이프라인 오케스트레이터
│   │
│   ├── prompts/                # LangChain 프롬프트 템플릿
│   │   ├── __init__.py
│   │   ├── coverage.py         # 커버리지 분류 프롬프트
│   │   ├── delivery.py         # 전달력 분석 프롬프트
│   │   └── suggestion.py      # 보강 제안 프롬프트
│   │
│   └── utils/                  # 유틸리티
│       ├── __init__.py
│       ├── file_handler.py     # 파일 다운로드·변환 유틸
│       └── text_splitter.py    # LangChain 청크 분할 래퍼
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py             # pytest 공통 픽스처
│   ├── fixtures/               # 테스트용 더미 데이터
│   │   ├── sample_transcription.json
│   │   ├── sample_slides.json
│   │   └── sample_audio.mp3    # 짧은 테스트용 오디오 (5초)
│   │
│   ├── unit/                   # 단위 테스트
│   │   ├── __init__.py
│   │   ├── test_models.py
│   │   ├── test_transcription.py
│   │   ├── test_slide_processor.py
│   │   ├── test_coverage_analyzer.py
│   │   ├── test_delivery_analyzer.py
│   │   ├── test_suggestion_generator.py
│   │   └── test_pipeline.py
│   │
│   └── integration/            # 통합 테스트
│       ├── __init__.py
│       ├── test_lecture_api.py
│       └── test_report_api.py
│
└── .agent/
    └── dev/
        ├── research.md
        └── plan.md             # 이 파일
```

---

## 개발 스텝 개요

| 스텝 | 이름 | 핵심 산출물 | 테스트 검증 포인트 |
|---|---|---|---|
| **Step 0** | 프로젝트 기반 구성 | 의존성, 설정, DB 클라이언트, Pydantic 모델 | 설정 로드, 모델 직렬화, DB 연결 테스트 |
| **Step 1** | 기능 01-A: 음성 전사 서비스 | `transcription.py` 서비스 | 전사 텍스트 + 타임스탬프 반환 검증 |
| **Step 2** | 기능 01-B: 슬라이드 처리 서비스 | `slide_processor.py` 서비스 | PDF→PNG 변환 + Vision 인식 결과 검증 |
| **Step 3** | 기능 02: 교차 분석 서비스 | `coverage_analyzer.py` 서비스 | 커버리지 분류 JSON 구조 + 값 범위 검증 |
| **Step 4** | 기능 03: 전달력 분석 서비스 | `delivery_analyzer.py` 서비스 | 속도·반복·누락·강점 분석 JSON 검증 |
| **Step 5** | 기능 04: 보강 제안 서비스 | `suggestion_generator.py` 서비스 | 제안 JSON 구조 + 슬라이드 매핑 검증 |
| **Step 6** | 파이프라인 오케스트레이터 | `pipeline.py` 통합 | 전체 흐름 E2E 검증 |
| **Step 7** | API 엔드포인트 + 통합 테스트 | 라우터, 통합 테스트 | HTTP 요청/응답 + 상태 전이 검증 |

---

## Step 0 — 프로젝트 기반 구성

### 목표

의존성 설치, 환경 설정, Supabase 클라이언트 초기화, 공통 Pydantic 모델 정의

### 0-1. 의존성 정의 (`requirements.txt`)

```txt
# Core
fastapi>=0.115.0
uvicorn[standard]>=0.34.0
python-dotenv>=1.1.0
pydantic>=2.11.0

# Supabase
supabase>=2.15.0

# OpenAI
openai>=1.78.0

# LangChain (제한적 사용: 청크 분할 + 프롬프트 관리)
langchain>=0.3.0
langchain-openai>=0.3.0
langchain-text-splitters>=0.3.0

# 슬라이드 처리
pdf2image>=1.17.0
python-pptx>=1.0.0
Pillow>=11.0.0

# 파일 처리
python-multipart>=0.0.20
aiofiles>=24.0.0

# Testing
pytest>=8.3.0
pytest-asyncio>=0.25.0
httpx>=0.28.0          # FastAPI TestClient 비동기 지원
pytest-mock>=3.14.0
```

### 0-2. 환경변수 (`.env.example`)

```env
# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key

# OpenAI
OPENAI_API_KEY=sk-your-openai-api-key

# App
APP_ENV=development
LOG_LEVEL=INFO
```

### 0-3. 테스트 먼저 작성

**`tests/conftest.py`** — 공통 픽스처

```python
import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, AsyncMock

from main import app
from app.config import Settings


@pytest.fixture
def client():
    """FastAPI 테스트 클라이언트"""
    return TestClient(app)


@pytest.fixture
def mock_supabase():
    """Supabase 클라이언트 목 객체"""
    mock = MagicMock()
    mock.table.return_value.insert.return_value.execute.return_value = MagicMock(data=[{"id": "test-id"}])
    mock.table.return_value.select.return_value.eq.return_value.execute.return_value = MagicMock(data=[])
    mock.storage.from_.return_value.download.return_value = b"fake-file-bytes"
    return mock


@pytest.fixture
def mock_openai():
    """OpenAI 클라이언트 목 객체"""
    return MagicMock()


@pytest.fixture
def sample_transcription():
    """테스트용 전사 결과"""
    return {
        "text": "안녕하세요. 오늘은 파이썬 기초에 대해 알아보겠습니다...",
        "segments": [
            {"start": 0.0, "end": 5.2, "text": "안녕하세요. 오늘은 파이썬 기초에 대해 알아보겠습니다."},
            {"start": 5.5, "end": 12.0, "text": "먼저 변수에 대해 알아보겠습니다. 변수는 값을 저장하는 공간입니다."},
        ]
    }


@pytest.fixture
def sample_slide_contents():
    """테스트용 슬라이드 인식 결과"""
    return [
        {"slide_number": 1, "content": "파이썬 기초\n- 변수와 타입\n- 조건문\n- 반복문"},
        {"slide_number": 2, "content": "변수란?\n변수는 데이터를 저장하는 이름이 붙은 공간입니다.\nx = 10\nname = 'Python'"},
        {"slide_number": 3, "content": "조건문\nif x > 0:\n    print('양수')\nelse:\n    print('음수 또는 0')"},
    ]
```

**`tests/unit/test_models.py`** — Pydantic 모델 검증

```python
import pytest
from pydantic import ValidationError


class TestLectureModels:
    """강의 모델 스키마 테스트"""

    def test_lecture_create_request_valid(self):
        """유효한 강의 생성 요청이 직렬화되어야 한다"""
        from app.models.lecture import LectureCreateRequest
        req = LectureCreateRequest(
            title="파이썬 기초 1강",
            user_id="user_123"
        )
        assert req.title == "파이썬 기초 1강"
        assert req.user_id == "user_123"

    def test_lecture_create_request_empty_title_fails(self):
        """빈 제목이면 ValidationError가 발생해야 한다"""
        from app.models.lecture import LectureCreateRequest
        with pytest.raises(ValidationError):
            LectureCreateRequest(title="", user_id="user_123")

    def test_lecture_status_enum_values(self):
        """강의 상태가 정의된 값만 허용해야 한다"""
        from app.models.lecture import LectureStatus
        assert LectureStatus.UPLOADED == "uploaded"
        assert LectureStatus.PROCESSING == "processing"
        assert LectureStatus.COMPLETED == "completed"
        assert LectureStatus.FAILED == "failed"


class TestAnalysisModels:
    """분석 결과 모델 스키마 테스트"""

    def test_coverage_result_valid(self):
        """유효한 커버리지 결과가 직렬화되어야 한다"""
        from app.models.analysis import CoverageResult, CoverageLevel
        result = CoverageResult(
            slide_number=1,
            level=CoverageLevel.SUFFICIENT,
            detail="슬라이드 내용이 음성에서 충분히 다뤄졌습니다."
        )
        assert result.slide_number == 1
        assert result.level == CoverageLevel.SUFFICIENT

    def test_delivery_result_valid(self):
        """유효한 전달력 결과가 직렬화되어야 한다"""
        from app.models.analysis import DeliveryResult, DeliveryType
        result = DeliveryResult(
            analysis_type=DeliveryType.SPEED,
            timestamp_start=10.0,
            timestamp_end=25.0,
            detail="이 구간에서 분당 발화 속도가 200단어로 지나치게 빠릅니다."
        )
        assert result.analysis_type == DeliveryType.SPEED

    def test_suggestion_result_valid(self):
        """유효한 보강 제안이 직렬화되어야 한다"""
        from app.models.analysis import SuggestionResult, SuggestionType
        result = SuggestionResult(
            slide_number=2,
            suggestion_type=SuggestionType.CONTENT,
            content="이 페이지에서 변수의 메모리 할당 개념을 보완하세요."
        )
        assert result.slide_number == 2
```

**`tests/unit/test_config.py`** — 설정 로드 테스트

```python
import pytest
from unittest.mock import patch


class TestSettings:
    """설정 로드 테스트"""

    def test_settings_loads_from_env(self):
        """환경변수에서 설정이 로드되어야 한다"""
        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://test.supabase.co",
            "SUPABASE_KEY": "test-key",
            "OPENAI_API_KEY": "sk-test",
        }):
            from app.config import Settings
            settings = Settings()
            assert settings.SUPABASE_URL == "https://test.supabase.co"
            assert settings.OPENAI_API_KEY == "sk-test"

    def test_settings_missing_required_raises(self):
        """필수 환경변수 누락 시 에러가 발생해야 한다"""
        with patch.dict("os.environ", {}, clear=True):
            from app.config import Settings
            with pytest.raises(Exception):
                Settings()
```

### 0-4. 구현

- `app/config.py` — `pydantic-settings`를 사용한 Settings 클래스
- `app/database.py` — Supabase 클라이언트 싱글턴
- `app/models/lecture.py` — `LectureCreateRequest`, `LectureResponse`, `LectureStatus` enum
- `app/models/analysis.py` — `CoverageResult`, `CoverageLevel`, `DeliveryResult`, `DeliveryType`, `SuggestionResult`, `SuggestionType`
- `app/models/common.py` — 공통 응답 래퍼
- `app/models/transcription.py` — `TranscriptionSegment`, `TranscriptionResult`

### 0-5. 검증 기준

```bash
pytest tests/unit/test_models.py tests/unit/test_config.py -v
# 모든 테스트 통과 확인
```

---

## Step 1 — 기능 01-A: 음성 전사 서비스

### 목표

강의 음성 파일(mp3/mp4)을 `gpt-4o-transcribe`로 전사하여 텍스트 + 타임스탬프를 반환한다.

### 1-1. 테스트 먼저 작성

**`tests/unit/test_transcription.py`**

```python
import pytest
from unittest.mock import MagicMock, AsyncMock, patch


class TestTranscriptionService:
    """음성 전사 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_transcribe_returns_text_and_segments(self, mock_openai):
        """전사 결과에 전체 텍스트와 세그먼트 배열이 포함되어야 한다"""
        from app.services.transcription import TranscriptionService

        # OpenAI 응답 목 설정
        mock_response = MagicMock()
        mock_response.text = "안녕하세요. 파이썬 기초입니다."
        mock_response.segments = [
            MagicMock(start=0.0, end=3.0, text="안녕하세요."),
            MagicMock(start=3.0, end=6.0, text="파이썬 기초입니다."),
        ]
        mock_openai.audio.transcriptions.create = AsyncMock(return_value=mock_response)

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
        mock_openai.audio.transcriptions.create = AsyncMock(return_value=mock_response)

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
        mock_openai.audio.transcriptions.create = AsyncMock(return_value=mock_response)

        service = TranscriptionService(openai_client=mock_openai)
        result = await service.transcribe(audio_bytes=b"audio", file_name="test.mp3")

        # 무음 구간이 제거되어야 한다
        non_empty = [s for s in result.segments if s.text.strip()]
        assert len(non_empty) == 2
```

### 1-2. 구현

- `app/services/transcription.py`
  - `TranscriptionService` 클래스
  - 생성자에서 OpenAI 클라이언트 주입 (DI)
  - `transcribe(audio_bytes, file_name)` → `TranscriptionResult` 반환
  - `gpt-4o-transcribe` 모델 사용, `response_format="verbose_json"` 으로 타임스탬프 포함
  - 무음 구간 (빈 텍스트 세그먼트) 필터링 처리

### 1-3. 검증 기준

```bash
pytest tests/unit/test_transcription.py -v
# 5개 테스트 모두 통과
```

---

## Step 2 — 기능 01-B: 슬라이드 처리 서비스

### 목표

PDF/PPT 파일을 페이지별 PNG로 변환하고, GPT-4o Vision으로 각 슬라이드의 내용을 인식한다.

### 2-1. 테스트 먼저 작성

**`tests/unit/test_slide_processor.py`**

```python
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
            # 3페이지 PDF 시뮬레이션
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
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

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
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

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
```

### 2-2. 구현

- `app/services/slide_processor.py`
  - `SlideProcessor` 클래스
  - `convert_to_images(file_bytes, file_name)` — PDF: `pdf2image.convert_from_bytes()`, PPT: `python-pptx` + 내부 변환
  - `_resize_for_vision(image)` — 768px 기준 리사이즈
  - `_image_to_base64(image)` — Vision API 전송용 base64 인코딩
  - `recognize_slide(image, slide_number)` — GPT-4o Vision으로 단일 슬라이드 인식
  - `process(file_bytes, file_name)` — 전체 파이프라인 (변환 → 리사이즈 → 인식)

### 2-3. 검증 기준

```bash
pytest tests/unit/test_slide_processor.py -v
# 6개 테스트 모두 통과
```

---

## Step 3 — 기능 02: 교차 분석 서비스

### 목표

전사본과 슬라이드 인식 결과를 교차 분석하여 슬라이드별 커버리지를 분류한다.

### 3-1. 테스트 먼저 작성

**`tests/unit/test_coverage_analyzer.py`**

```python
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
import json


class TestCoverageAnalyzer:
    """교차 분석(커버리지) 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_analyze_returns_coverage_for_all_slides(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """모든 슬라이드에 대한 커버리지 결과를 반환해야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer
        from app.models.analysis import CoverageLevel

        # LLM 응답 목 설정
        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": 1, "level": "sufficient", "detail": "충분히 설명됨"},
                {"slide_number": 2, "level": "sufficient", "detail": "변수 개념 잘 설명됨"},
                {"slide_number": 3, "level": "not_mentioned", "detail": "조건문 언급 없음"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        assert len(results) == 3
        assert results[0].level == CoverageLevel.SUFFICIENT
        assert results[2].level == CoverageLevel.NOT_MENTIONED

    @pytest.mark.asyncio
    async def test_coverage_levels_are_valid_enum(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """커버리지 레벨이 정의된 3가지 값 중 하나여야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer
        from app.models.analysis import CoverageLevel

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": 1, "level": "sufficient", "detail": "ok"},
                {"slide_number": 2, "level": "insufficient", "detail": "부족"},
                {"slide_number": 3, "level": "not_mentioned", "detail": "없음"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        valid_levels = {CoverageLevel.SUFFICIENT, CoverageLevel.INSUFFICIENT, CoverageLevel.NOT_MENTIONED}
        for r in results:
            assert r.level in valid_levels

    @pytest.mark.asyncio
    async def test_long_transcription_is_chunked(
        self, mock_openai, sample_slide_contents
    ):
        """30분 이상 전사본은 청크로 분할되어 처리되어야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer

        # 긴 전사본 시뮬레이션
        long_transcription = {
            "text": "내용 " * 10000,  # 매우 긴 텍스트
            "segments": [
                {"start": i * 5.0, "end": (i + 1) * 5.0, "text": f"세그먼트 {i}"}
                for i in range(360)  # 30분 분량
            ]
        }

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": i + 1, "level": "sufficient", "detail": "ok"}
                for i in range(3)
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=long_transcription,
            slide_contents=sample_slide_contents,
        )

        # 결과가 정상적으로 반환되어야 한다
        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_each_result_has_detail_text(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """각 커버리지 결과에 상세 설명(detail)이 포함되어야 한다"""
        from app.services.coverage_analyzer import CoverageAnalyzer

        mock_response_json = json.dumps({
            "coverages": [
                {"slide_number": 1, "level": "sufficient", "detail": "변수와 타입 내용이 충분히 설명됨"},
                {"slide_number": 2, "level": "insufficient", "detail": "변수 개념 설명이 부족함"},
                {"slide_number": 3, "level": "not_mentioned", "detail": "조건문에 대한 언급 없음"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = CoverageAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.detail is not None
            assert len(r.detail) > 0
```

### 3-2. 구현

- `app/services/coverage_analyzer.py`
  - `CoverageAnalyzer` 클래스
  - `analyze(transcription, slide_contents)` → `list[CoverageResult]`
  - LangChain `PromptTemplate` 사용 → `app/prompts/coverage.py`에서 관리
  - 긴 전사본은 `TextSplitter`로 청크 분할 → 각 청크별 결과 병합
  - `gpt-4o-mini` 사용, JSON mode로 구조화 출력 요청

- `app/prompts/coverage.py`
  - 커버리지 분류 시스템 프롬프트 + 사용자 프롬프트 템플릿

### 3-3. 검증 기준

```bash
pytest tests/unit/test_coverage_analyzer.py -v
# 4개 테스트 모두 통과
```

---

## Step 4 — 기능 03: 전달력 분석 서비스

### 목표

전사본의 타임스탬프 정보를 활용하여 구간별 전달력을 분석한다. (속도·반복·핵심 누락·강점)

### 4-1. 테스트 먼저 작성

**`tests/unit/test_delivery_analyzer.py`**

```python
import pytest
from unittest.mock import MagicMock, AsyncMock
import json


class TestDeliveryAnalyzer:
    """전달력 분석 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_analyze_returns_all_analysis_types(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """속도·반복·핵심누락·강점 4가지 타입의 분석 결과를 반환해야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer
        from app.models.analysis import DeliveryType

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "speed", "timestamp_start": 0.0, "timestamp_end": 5.0,
                 "detail": "이 구간 발화 속도가 빠릅니다."},
                {"analysis_type": "repetition", "timestamp_start": 5.0, "timestamp_end": 12.0,
                 "detail": "'기본적으로' 표현이 3회 반복됩니다."},
                {"analysis_type": "key_missing", "timestamp_start": 12.0, "timestamp_end": 20.0,
                 "detail": "'조건문' 키워드가 설명에서 누락되었습니다."},
                {"analysis_type": "strength", "timestamp_start": 20.0, "timestamp_end": 30.0,
                 "detail": "변수 개념을 명확하게 설명한 구간입니다."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        types = {r.analysis_type for r in results}
        assert DeliveryType.SPEED in types
        assert DeliveryType.REPETITION in types
        assert DeliveryType.KEY_MISSING in types
        assert DeliveryType.STRENGTH in types

    @pytest.mark.asyncio
    async def test_each_result_has_timestamp_range(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """각 결과에 timestamp_start와 timestamp_end가 포함되어야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "speed", "timestamp_start": 0.0, "timestamp_end": 5.0,
                 "detail": "빠른 구간"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.timestamp_start is not None
            assert r.timestamp_end is not None
            assert r.timestamp_end > r.timestamp_start

    @pytest.mark.asyncio
    async def test_timestamp_start_before_end(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """timestamp_start는 항상 timestamp_end보다 작아야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "speed", "timestamp_start": 10.0, "timestamp_end": 25.0,
                 "detail": "분석 결과"},
                {"analysis_type": "strength", "timestamp_start": 30.0, "timestamp_end": 45.0,
                 "detail": "강점 구간"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.timestamp_start < r.timestamp_end

    @pytest.mark.asyncio
    async def test_each_result_has_non_empty_detail(
        self, mock_openai, sample_transcription, sample_slide_contents
    ):
        """각 결과에 비어있지 않은 상세 설명이 포함되어야 한다"""
        from app.services.delivery_analyzer import DeliveryAnalyzer

        mock_response_json = json.dumps({
            "deliveries": [
                {"analysis_type": "repetition", "timestamp_start": 0.0, "timestamp_end": 10.0,
                 "detail": "'그래서' 표현이 5회 반복됩니다."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = DeliveryAnalyzer(openai_client=mock_openai)
        results = await analyzer.analyze(
            transcription=sample_transcription,
            slide_contents=sample_slide_contents,
        )

        for r in results:
            assert r.detail is not None
            assert len(r.detail) > 0
```

### 4-2. 구현

- `app/services/delivery_analyzer.py`
  - `DeliveryAnalyzer` 클래스
  - `analyze(transcription, slide_contents)` → `list[DeliveryResult]`
  - `gpt-4o-mini` 사용, JSON mode
  - 아키텍처 상 **2호출의 일부**: 커버리지 결과도 입력으로 받을 수 있도록 선택적 파라미터 지원

- `app/prompts/delivery.py`
  - 전달력 분석 시스템 프롬프트 + 사용자 프롬프트 템플릿

### 4-3. 검증 기준

```bash
pytest tests/unit/test_delivery_analyzer.py -v
# 4개 테스트 모두 통과
```

---

## Step 5 — 기능 04: 보강 제안 서비스

### 목표

교차 분석 + 전달력 분석 결과를 바탕으로 슬라이드별 구체적 보강 제안을 생성한다.

### 5-1. 테스트 먼저 작성

**`tests/unit/test_suggestion_generator.py`**

```python
import pytest
from unittest.mock import MagicMock, AsyncMock
import json


class TestSuggestionGenerator:
    """보강 제안 서비스 테스트"""

    @pytest.mark.asyncio
    async def test_generate_returns_suggestions_for_weak_slides(self, mock_openai):
        """커버리지가 부족하거나 언급 안 된 슬라이드에 대해 제안을 생성해야 한다"""
        from app.services.suggestion_generator import SuggestionGenerator
        from app.models.analysis import (
            CoverageResult, CoverageLevel,
            DeliveryResult, DeliveryType,
            SuggestionType,
        )

        coverage_results = [
            CoverageResult(slide_number=1, level=CoverageLevel.SUFFICIENT, detail="ok"),
            CoverageResult(slide_number=2, level=CoverageLevel.INSUFFICIENT, detail="부족"),
            CoverageResult(slide_number=3, level=CoverageLevel.NOT_MENTIONED, detail="없음"),
        ]
        delivery_results = [
            DeliveryResult(analysis_type=DeliveryType.KEY_MISSING,
                          timestamp_start=12.0, timestamp_end=20.0,
                          detail="조건문 누락"),
        ]

        mock_response_json = json.dumps({
            "suggestions": [
                {"slide_number": 2, "suggestion_type": "content",
                 "content": "변수의 메모리 할당 개념을 보완하세요."},
                {"slide_number": 3, "suggestion_type": "content",
                 "content": "조건문 슬라이드가 전혀 설명되지 않았습니다. 핵심 개념을 추가하세요."},
                {"slide_number": 2, "suggestion_type": "example",
                 "content": "변수 선언 예시를 실제 프로젝트 코드로 교체하세요."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        generator = SuggestionGenerator(openai_client=mock_openai)
        results = await generator.generate(
            coverage_results=coverage_results,
            delivery_results=delivery_results,
            slide_contents=[
                {"slide_number": 1, "content": "파이썬 기초"},
                {"slide_number": 2, "content": "변수란?"},
                {"slide_number": 3, "content": "조건문"},
            ],
        )

        assert len(results) >= 2
        slide_numbers = {r.slide_number for r in results}
        assert 2 in slide_numbers
        assert 3 in slide_numbers

    @pytest.mark.asyncio
    async def test_suggestion_types_are_valid(self, mock_openai):
        """제안 타입이 content, example, structure 중 하나여야 한다"""
        from app.services.suggestion_generator import SuggestionGenerator
        from app.models.analysis import (
            CoverageResult, CoverageLevel,
            SuggestionType,
        )

        coverage_results = [
            CoverageResult(slide_number=1, level=CoverageLevel.INSUFFICIENT, detail="부족"),
        ]

        mock_response_json = json.dumps({
            "suggestions": [
                {"slide_number": 1, "suggestion_type": "content", "content": "내용 보강"},
                {"slide_number": 1, "suggestion_type": "example", "content": "예시 추가"},
                {"slide_number": 1, "suggestion_type": "structure", "content": "구조 개선"},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        generator = SuggestionGenerator(openai_client=mock_openai)
        results = await generator.generate(
            coverage_results=coverage_results,
            delivery_results=[],
            slide_contents=[{"slide_number": 1, "content": "내용"}],
        )

        valid_types = {SuggestionType.CONTENT, SuggestionType.EXAMPLE, SuggestionType.STRUCTURE}
        for r in results:
            assert r.suggestion_type in valid_types

    @pytest.mark.asyncio
    async def test_each_suggestion_has_actionable_content(self, mock_openai):
        """각 제안에 실행 가능한(actionable) 내용이 포함되어야 한다"""
        from app.services.suggestion_generator import SuggestionGenerator
        from app.models.analysis import CoverageResult, CoverageLevel

        coverage_results = [
            CoverageResult(slide_number=1, level=CoverageLevel.NOT_MENTIONED, detail="없음"),
        ]

        mock_response_json = json.dumps({
            "suggestions": [
                {"slide_number": 1, "suggestion_type": "content",
                 "content": "이 슬라이드에서 반복문의 기본 구조(for, while)를 설명하는 내용을 추가하세요."},
            ]
        })
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content=mock_response_json))]
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)

        generator = SuggestionGenerator(openai_client=mock_openai)
        results = await generator.generate(
            coverage_results=coverage_results,
            delivery_results=[],
            slide_contents=[{"slide_number": 1, "content": "반복문"}],
        )

        for r in results:
            assert r.content is not None
            assert len(r.content) > 10  # 최소한 의미 있는 길이
```

### 5-2. 구현

- `app/services/suggestion_generator.py`
  - `SuggestionGenerator` 클래스
  - `generate(coverage_results, delivery_results, slide_contents)` → `list[SuggestionResult]`
  - `gpt-4o-mini` 사용, JSON mode
  - 아키텍처 상 **2호출의 일부**: 전달력 분석과 함께 하나의 LLM 호출로 처리 가능 (토큰 효율)

- `app/prompts/suggestion.py`
  - 보강 제안 시스템 프롬프트 + 사용자 프롬프트 템플릿

### 5-3. 검증 기준

```bash
pytest tests/unit/test_suggestion_generator.py -v
# 3개 테스트 모두 통과
```

---

## Step 6 — 파이프라인 오케스트레이터

### 목표

Step 1~5의 개별 서비스를 조합하여 전체 분석 파이프라인을 하나의 흐름으로 실행한다.

### 6-1. 테스트 먼저 작성

**`tests/unit/test_pipeline.py`**

```python
import pytest
from unittest.mock import MagicMock, AsyncMock, patch


class TestAnalysisPipeline:
    """전체 분석 파이프라인 테스트"""

    @pytest.mark.asyncio
    async def test_pipeline_executes_all_steps_in_order(self):
        """파이프라인이 전사→슬라이드→커버리지→전달력→제안 순서로 실행되어야 한다"""
        from app.services.pipeline import AnalysisPipeline

        call_order = []

        mock_transcription_svc = AsyncMock()
        mock_transcription_svc.transcribe.side_effect = lambda **kw: (
            call_order.append("transcribe") or MagicMock(text="전사 결과", segments=[])
        )

        mock_slide_svc = AsyncMock()
        mock_slide_svc.process.side_effect = lambda **kw: (
            call_order.append("slide") or [MagicMock(slide_number=1, content="내용")]
        )

        mock_coverage_svc = AsyncMock()
        mock_coverage_svc.analyze.side_effect = lambda **kw: (
            call_order.append("coverage") or [MagicMock()]
        )

        mock_delivery_svc = AsyncMock()
        mock_delivery_svc.analyze.side_effect = lambda **kw: (
            call_order.append("delivery") or [MagicMock()]
        )

        mock_suggestion_svc = AsyncMock()
        mock_suggestion_svc.generate.side_effect = lambda **kw: (
            call_order.append("suggestion") or [MagicMock()]
        )

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=mock_slide_svc,
            coverage_analyzer=mock_coverage_svc,
            delivery_analyzer=mock_delivery_svc,
            suggestion_generator=mock_suggestion_svc,
        )

        result = await pipeline.run(
            audio_bytes=b"audio",
            audio_file_name="test.mp3",
            slide_bytes=b"slide",
            slide_file_name="test.pdf",
        )

        assert call_order == ["transcribe", "slide", "coverage", "delivery", "suggestion"]

    @pytest.mark.asyncio
    async def test_pipeline_returns_complete_result(self):
        """파이프라인 결과에 모든 분석 항목이 포함되어야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = AsyncMock()
        mock_transcription_svc.transcribe.return_value = MagicMock(text="전사", segments=[])

        mock_slide_svc = AsyncMock()
        mock_slide_svc.process.return_value = [MagicMock(slide_number=1, content="내용")]

        mock_coverage_svc = AsyncMock()
        mock_coverage_svc.analyze.return_value = [MagicMock()]

        mock_delivery_svc = AsyncMock()
        mock_delivery_svc.analyze.return_value = [MagicMock()]

        mock_suggestion_svc = AsyncMock()
        mock_suggestion_svc.generate.return_value = [MagicMock()]

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=mock_slide_svc,
            coverage_analyzer=mock_coverage_svc,
            delivery_analyzer=mock_delivery_svc,
            suggestion_generator=mock_suggestion_svc,
        )

        result = await pipeline.run(
            audio_bytes=b"audio",
            audio_file_name="test.mp3",
            slide_bytes=b"slide",
            slide_file_name="test.pdf",
        )

        assert result.transcription is not None
        assert result.slide_contents is not None
        assert result.coverage_results is not None
        assert result.delivery_results is not None
        assert result.suggestion_results is not None

    @pytest.mark.asyncio
    async def test_pipeline_updates_lecture_status(self, mock_supabase):
        """파이프라인 실행 전후로 강의 상태가 업데이트되어야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = AsyncMock()
        mock_transcription_svc.transcribe.return_value = MagicMock(text="전사", segments=[])

        mock_slide_svc = AsyncMock()
        mock_slide_svc.process.return_value = []

        mock_coverage_svc = AsyncMock()
        mock_coverage_svc.analyze.return_value = []

        mock_delivery_svc = AsyncMock()
        mock_delivery_svc.analyze.return_value = []

        mock_suggestion_svc = AsyncMock()
        mock_suggestion_svc.generate.return_value = []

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
        )

        # DB에 상태 업데이트 호출이 있어야 한다
        mock_supabase.table.assert_called()

    @pytest.mark.asyncio
    async def test_pipeline_handles_transcription_failure(self):
        """전사 실패 시 파이프라인이 적절히 에러를 전파해야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = AsyncMock()
        mock_transcription_svc.transcribe.side_effect = Exception("전사 실패")

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=AsyncMock(),
            coverage_analyzer=AsyncMock(),
            delivery_analyzer=AsyncMock(),
            suggestion_generator=AsyncMock(),
        )

        with pytest.raises(Exception, match="전사 실패"):
            await pipeline.run(
                audio_bytes=b"audio",
                audio_file_name="test.mp3",
                slide_bytes=b"slide",
                slide_file_name="test.pdf",
            )
```

### 6-2. 구현

- `app/services/pipeline.py`
  - `AnalysisPipeline` 클래스
  - 모든 서비스를 DI로 주입받음
  - `run(audio_bytes, audio_file_name, slide_bytes, slide_file_name, lecture_id?)` → `PipelineResult`
  - 실행 순서: 전사 → 슬라이드 → 커버리지 → 전달력 → 제안
  - 강의 상태를 `processing` → `completed` / `failed`로 업데이트
  - 각 단계 결과를 Supabase DB에 저장
  - 에러 발생 시 상태를 `failed`로 업데이트하고 에러 전파

- `app/models/analysis.py`에 `PipelineResult` 추가
  - `transcription`, `slide_contents`, `coverage_results`, `delivery_results`, `suggestion_results` 필드

### 6-3. 검증 기준

```bash
pytest tests/unit/test_pipeline.py -v
# 4개 테스트 모두 통과
```

---

## Step 7 — API 엔드포인트 + 통합 테스트

### 목표

HTTP API 엔드포인트를 구성하고, 전체 흐름에 대한 통합 테스트를 작성한다.

> ⚠️ **임시 처리**: SQS 워커가 아닌 FastAPI 엔드포인트에서 직접 분석을 트리거한다. 추후 SQS 전환 시 라우터만 교체하면 된다.

### 7-1. API 설계

```
# TODO: [INFRA] SQS 워커 전환 시 analyze 엔드포인트는 SQS 메시지 수신으로 교체

POST /api/v1/lectures/upload
  - 파일 업로드 (audio + slide) → Supabase Storage 저장
  - 강의 레코드 생성 (status: uploaded)
  - 응답: { lecture_id, status }

POST /api/v1/lectures/{lecture_id}/analyze
  # TODO: [INFRA] SQS 워커로 전환 시 이 엔드포인트 제거
  - BackgroundTasks로 파이프라인 비동기 실행
  - 즉시 응답: { lecture_id, status: "processing" }

GET /api/v1/lectures/{lecture_id}
  - 강의 상태 + 메타데이터 조회

GET /api/v1/lectures/{lecture_id}/report
  - 분석 결과 전체 조회 (커버리지 + 전달력 + 제안)

GET /api/v1/lectures
  # TODO: [INFRA] Clerk 인증 추가 후 user_id 쿼리 파라미터 제거
  - 사용자의 강의 목록 조회 (user_id 파라미터)
```

### 7-2. 테스트 먼저 작성

**`tests/integration/test_lecture_api.py`**

```python
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock, AsyncMock


class TestLectureUploadAPI:
    """강의 업로드 API 통합 테스트"""

    def test_upload_returns_lecture_id(self, client):
        """업로드 성공 시 lecture_id를 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.storage.from_.return_value.upload.return_value = MagicMock()
            mock_db.return_value.table.return_value.insert.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001"}])
            )

            response = client.post(
                "/api/v1/lectures/upload",
                data={"title": "테스트 강의", "user_id": "user-1"},
                files={
                    "audio_file": ("test.mp3", b"fake-audio", "audio/mpeg"),
                    "slide_file": ("test.pdf", b"fake-pdf", "application/pdf"),
                },
            )

            assert response.status_code == 201
            assert "lecture_id" in response.json()

    def test_upload_without_audio_fails(self, client):
        """오디오 파일 없이 업로드하면 400 에러를 반환해야 한다"""
        response = client.post(
            "/api/v1/lectures/upload",
            data={"title": "테스트 강의", "user_id": "user-1"},
            files={
                "slide_file": ("test.pdf", b"fake-pdf", "application/pdf"),
            },
        )
        assert response.status_code == 422  # FastAPI validation error

    def test_upload_without_slide_fails(self, client):
        """슬라이드 파일 없이 업로드하면 400 에러를 반환해야 한다"""
        response = client.post(
            "/api/v1/lectures/upload",
            data={"title": "테스트 강의", "user_id": "user-1"},
            files={
                "audio_file": ("test.mp3", b"fake-audio", "audio/mpeg"),
            },
        )
        assert response.status_code == 422


class TestLectureAnalyzeAPI:
    """강의 분석 트리거 API 통합 테스트"""

    def test_analyze_returns_processing_status(self, client):
        """분석 트리거 시 processing 상태를 즉시 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "uploaded"}])
            )
            mock_db.return_value.table.return_value.update.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "processing"}])
            )

            with patch("app.routers.lectures.run_pipeline_background"):
                response = client.post("/api/v1/lectures/lec-001/analyze")

                assert response.status_code == 202
                assert response.json()["status"] == "processing"

    def test_analyze_already_processing_returns_conflict(self, client):
        """이미 분석 중인 강의에 대해 409 Conflict를 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "processing"}])
            )

            response = client.post("/api/v1/lectures/lec-001/analyze")
            assert response.status_code == 409


class TestLectureStatusAPI:
    """강의 상태 조회 API 통합 테스트"""

    def test_get_lecture_status(self, client):
        """강의 상태를 정상적으로 조회할 수 있어야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "completed", "title": "테스트"}])
            )

            response = client.get("/api/v1/lectures/lec-001")
            assert response.status_code == 200
            assert response.json()["status"] == "completed"

    def test_get_nonexistent_lecture_returns_404(self, client):
        """존재하지 않는 강의 조회 시 404를 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[])
            )

            response = client.get("/api/v1/lectures/nonexistent")
            assert response.status_code == 404
```

**`tests/integration/test_report_api.py`**

```python
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock


class TestReportAPI:
    """분석 리포트 조회 API 통합 테스트"""

    def test_get_report_returns_all_analysis_sections(self, client):
        """리포트 조회 시 커버리지·전달력·제안 모든 섹션을 반환해야 한다"""
        with patch("app.routers.reports.get_supabase") as mock_db:
            # 강의 상태: completed
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
                MagicMock(data=[{"id": "lec-001", "status": "completed"}]),   # lectures
                MagicMock(data=[{"slide_number": 1, "level": "sufficient"}]), # coverage
                MagicMock(data=[{"analysis_type": "speed"}]),                  # delivery
                MagicMock(data=[{"slide_number": 1, "suggestion_type": "content"}]),  # suggestions
            ]

            response = client.get("/api/v1/lectures/lec-001/report")

            assert response.status_code == 200
            body = response.json()
            assert "coverage_results" in body
            assert "delivery_results" in body
            assert "suggestion_results" in body

    def test_get_report_before_completion_returns_400(self, client):
        """분석 완료 전 리포트 조회 시 400을 반환해야 한다"""
        with patch("app.routers.reports.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "processing"}])
            )

            response = client.get("/api/v1/lectures/lec-001/report")
            assert response.status_code == 400

    def test_get_report_nonexistent_lecture_returns_404(self, client):
        """존재하지 않는 강의 리포트 조회 시 404를 반환해야 한다"""
        with patch("app.routers.reports.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[])
            )

            response = client.get("/api/v1/lectures/nonexistent/report")
            assert response.status_code == 404
```

### 7-3. 구현

- `app/routers/lectures.py`
  - `POST /api/v1/lectures/upload` — 파일 업로드 + Supabase Storage 저장 + DB 레코드 생성
  - `POST /api/v1/lectures/{lecture_id}/analyze` — `BackgroundTasks`로 파이프라인 비동기 실행 (**TODO: [INFRA] SQS 전환**)
  - `GET /api/v1/lectures/{lecture_id}` — 강의 상태 조회
  - `GET /api/v1/lectures` — 사용자 강의 목록 (**TODO: [INFRA] Clerk 인증 후 user_id 파라미터 제거**)

- `app/routers/reports.py`
  - `GET /api/v1/lectures/{lecture_id}/report` — 분석 결과 전체 조회

- `main.py` 업데이트
  - 라우터 등록
  - CORS 미들웨어 설정

### 7-4. 검증 기준

```bash
# 통합 테스트
pytest tests/integration/ -v

# 전체 테스트 스위트
pytest tests/ -v --tb=short

# 예상 결과: 모든 테스트 통과
# tests/unit/test_models.py           — 6 passed
# tests/unit/test_config.py           — 2 passed
# tests/unit/test_transcription.py    — 5 passed
# tests/unit/test_slide_processor.py  — 6 passed
# tests/unit/test_coverage_analyzer.py — 4 passed
# tests/unit/test_delivery_analyzer.py — 4 passed
# tests/unit/test_suggestion_generator.py — 3 passed
# tests/unit/test_pipeline.py         — 4 passed
# tests/integration/test_lecture_api.py — 6 passed
# tests/integration/test_report_api.py — 3 passed
# ==================== 43 passed ====================
```

---

## 전체 테스트 실행 체크리스트

각 스텝 완료 시 아래 명령으로 누적 검증한다:

| 스텝 완료 시점 | 실행 명령 | 기대 결과 |
|---|---|---|
| Step 0 | `pytest tests/unit/test_models.py tests/unit/test_config.py -v` | 8 passed |
| Step 1 | `pytest tests/unit/ -k "models or config or transcription" -v` | 13 passed |
| Step 2 | `pytest tests/unit/ -k "models or config or transcription or slide" -v` | 19 passed |
| Step 3 | `pytest tests/unit/ -k "not delivery and not suggestion and not pipeline" -v` | 23 passed |
| Step 4 | `pytest tests/unit/ -k "not suggestion and not pipeline" -v` | 27 passed |
| Step 5 | `pytest tests/unit/ -k "not pipeline" -v` | 30 passed |
| Step 6 | `pytest tests/unit/ -v` | 34 passed |
| Step 7 | `pytest tests/ -v` | **43 passed** |

---

## 추후 인프라 전환 시 수정 항목 요약

> `# TODO: [INFRA]` 태그로 전체 검색하여 일괄 수정

| 태그 | 현재 (임시) | 전환 후 (목표) |
|---|---|---|
| `[INFRA] SQS` | `POST /analyze` 엔드포인트 + BackgroundTasks | SQS 폴링 워커 (`sqs_worker.py`) |
| `[INFRA] Clerk` | `user_id`를 요청 파라미터로 전달 | Clerk JWT 미들웨어에서 자동 추출 |
| `[INFRA] EC2` | 로컬 `uvicorn` 실행 | EC2 + systemd + nginx 배포 |
| `[INFRA] CORS` | `allow_origins=["*"]` | Next.js 프론트 도메인만 허용 |

---

*마지막 업데이트: 2025-04-10*
*소스: `.agent/dev/research.md`, `.agent/init/architecture.md`, `.agent/init/introduction.md`*

