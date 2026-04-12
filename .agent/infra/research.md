

코드 전체에서 TODO 태그를 모두 조사하겠습니다.

이제 각 TODO가 있는 파일의 전체 컨텍스트를 확인합니다.

나머지 관련 파일들도 확인합니다.

프론트엔드 프로젝트 구조도 확인해야 합니다. Clerk, SQS, EC2 관련 정보를 파악하겠습니다.

모든 정보를 수집 완료했습니다. 이제 research.md를 작성합니다.

현재 파일 생성 도구를 사용할 수 없습니다. 아래 내용을 `.agent/infra/research.md`로 저장해주세요:

---

# TODO → 실 개발 전환 리서치

> 코드 전체의 `# TODO: [INFRA]` 항목을 조사하여, 각각을 실제 프로덕션 코드로 전환하기 위한 기술 리서치 문서
> 목표: 환경변수만 넣으면 바로 작동하는 상태로 만들기

---

## TODO 전체 목록 (8건, 5개 카테고리)

| # | 카테고리 | 파일 | 행 | 현재 상태 | 전환 목표 |
|---|---------|------|:---:|----------|----------|
| 1 | **CORS** | `main.py:12` | 12 | `allow_origins=["*"]` | Next.js 프론트 도메인만 허용 |
| 2 | **Clerk 인증** | `app/models/lecture.py:17` | 17 | `user_id`를 요청 파라미터로 직접 전달 | Clerk JWT에서 user_id 자동 추출 |
| 3 | **Clerk 인증** | `app/routers/lectures.py:63` | 63 | `user_id: str = Form(...)` 직접 입력 | Clerk 미들웨어로 대체 |
| 4 | **Clerk 인증** | `app/routers/lectures.py:169` | 169 | `user_id: str = None` 쿼리 파라미터 | Clerk 미들웨어로 대체 |
| 5 | **SQS 워커** | `app/routers/lectures.py:17` | 17 | `run_pipeline_background()` — BackgroundTasks 직접 실행 | SQS 메시지 수신 워커 |
| 6 | **SQS 워커** | `app/routers/lectures.py:113` | 113 | `POST /{id}/analyze` 엔드포인트 | SQS 폴링 워커로 전환 후 제거 |
| 7 | **slide-images 업로드** | `app/services/pipeline.py:155` | 155 | 플레이스홀더 경로 문자열만 저장 | 실제 PNG를 slide-images 버킷에 업로드 |
| 8 | **LibreOffice** | `app/services/slide_processor.py:112` | 112 | PPTX → 빈 이미지 생성 (플레이스홀더) | LibreOffice headless로 실제 렌더링 |

---

## 카테고리 1: CORS 설정

### 현재 코드 (`main.py:12~19`)

```python
# TODO: [INFRA] CORS — Next.js 프론트 도메인만 허용으로 변경
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 문제점

- `allow_origins=["*"]`는 모든 도메인에서 API 호출 가능 — 보안 취약

### 전환 방안

- `.env`에 `CORS_ORIGINS` 환경변수 추가
- `config.py`의 `Settings` 클래스에 `CORS_ORIGINS` 필드 추가
- `main.py`에서 환경변수 값을 파싱하여 적용

### 필요 환경변수

```dotenv
CORS_ORIGINS=https://lectogrow.vercel.app,http://localhost:3000
```

### 변경할 파일

| 파일 | 변경 내용 |
|------|----------|
| `.env.example` | `CORS_ORIGINS` 추가 |
| `app/config.py` | `CORS_ORIGINS: str = Field(default="*")` 추가 |
| `main.py` | `settings.CORS_ORIGINS`를 콤마 분할하여 `allow_origins` 리스트로 전달 |

### 전환 코드

```python
# config.py
CORS_ORIGINS: str = Field(default="*", description="허용 오리진 (콤마 구분)")
```

```python
# main.py
from app.config import get_settings

settings = get_settings()
origins = [o.strip() for o in settings.CORS_ORIGINS.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 테스트 영향

- 기존 테스트: 영향 없음 (TestClient는 CORS 미적용)

---

## 카테고리 2: Clerk 인증 미들웨어

### 현재 코드

**`app/models/lecture.py:17`**
```python
user_id: str = Field(..., min_length=1)  # TODO: Clerk 후 제거
```

**`app/routers/lectures.py:63`** — upload
```python
user_id: str = Form(...),  # TODO: Clerk 후 제거
```

**`app/routers/lectures.py:169`** — list
```python
user_id: str = None,  # TODO: Clerk 후 제거
```

### 전환 방안: Clerk JWT JWKS 검증

Clerk는 JWT를 발급하고, FastAPI에서 JWKS 공개키로 로컬 검증하여 `user_id`를 추출.

### 필요 패키지

```txt
PyJWT>=2.9.0
cryptography>=44.0.0
```

### 필요 환경변수

```dotenv
CLERK_ISSUER=https://your-clerk-instance.clerk.accounts.dev
CLERK_JWKS_URL=https://your-clerk-instance.clerk.accounts.dev/.well-known/jwks.json
```

### 변경할 파일

| 파일 | 변경 내용 |
|------|----------|
| `requirements.txt` | `PyJWT`, `cryptography` 추가 |
| `.env.example` | `CLERK_ISSUER`, `CLERK_JWKS_URL` 추가 |
| `app/config.py` | 필드 추가 (Optional — 없으면 인증 스킵) |
| `app/auth.py` | **신규** — JWT 검증 의존성 함수 |
| `app/routers/lectures.py` | `user_id` 파라미터 → `Depends(get_current_user)` |
| `app/models/lecture.py` | `LectureCreateRequest`에서 `user_id` 제거 |

### 핵심 구현: `app/auth.py`

```python
import jwt
from jwt import PyJWKClient
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import get_settings

security = HTTPBearer()
_jwks_client: PyJWKClient | None = None

def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        settings = get_settings()
        _jwks_client = PyJWKClient(settings.CLERK_JWKS_URL)
    return _jwks_client

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    settings = get_settings()
    
    # Clerk 미설정 → 개발 모드 폴백
    if not settings.CLERK_ISSUER:
        return "dev-user-001"
    
    token = credentials.credentials
    try:
        jwks_client = _get_jwks_client()
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token, signing_key.key,
            algorithms=["RS256"],
            issuer=settings.CLERK_ISSUER,
            options={"verify_aud": False},
        )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="토큰에 sub 없음")
        return user_id
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="토큰 만료")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"유효하지 않은 토큰: {e}")
```

### 라우터 변경 패턴

```python
# 변경 전
async def upload_lecture(title: str = Form(...), user_id: str = Form(...), ...):

# 변경 후
from app.auth import get_current_user
async def upload_lecture(title: str = Form(...), ..., user_id: str = Depends(get_current_user)):
```

### 하위 호환성

`CLERK_ISSUER` 미설정 → `"dev-user-001"` 반환 (인증 스킵)

### 테스트 영향

- `tests/conftest.py`에서 `app.dependency_overrides[get_current_user] = lambda: "test-user"` 추가

---

## 카테고리 3: SQS 워커 전환

### 현재 코드

`lectures.py:13~55` — `run_pipeline_background()` BackgroundTasks 실행
`lectures.py:106~151` — `POST /{id}/analyze` 엔드포인트

### 전환 방안: AWS SQS + 별도 워커

```
POST /upload → SQS 메시지 전송
        ↓
SQS 큐 (lectogrow-analysis-queue)
        ↓
sqs_worker.py (EC2 별도 프로세스)
        ↓
파이프라인 실행 → DB 저장
```

### 필요 패키지

```txt
boto3>=1.38.0
```

### 필요 환경변수

```dotenv
AWS_REGION=ap-northeast-2
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
SQS_QUEUE_URL=https://sqs.ap-northeast-2.amazonaws.com/123456789/lectogrow-analysis-queue
```

### 변경할 파일

| 파일 | 변경 내용 |
|------|----------|
| `requirements.txt` | `boto3` 추가 |
| `.env.example` | AWS 환경변수 추가 |
| `app/config.py` | AWS 필드 추가 (Optional) |
| `app/sqs.py` | **신규** — SQS 메시지 전송 유틸 |
| `sqs_worker.py` | **신규** — SQS 폴링 워커 (프로젝트 루트) |
| `app/routers/lectures.py` | upload에서 SQS 전송, analyze에서 SQS/폴백 분기 |

### 핵심: `app/sqs.py`

```python
import json, boto3
from app.config import get_settings

_sqs_client = None

def get_sqs_client():
    global _sqs_client
    if _sqs_client is None:
        settings = get_settings()
        _sqs_client = boto3.client("sqs", region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY)
    return _sqs_client

def send_analysis_message(lecture_id: str, audio_file_url: str, slide_file_url: str):
    settings = get_settings()
    if not settings.SQS_QUEUE_URL:
        return  # 폴백 — 호출부에서 BackgroundTasks 사용
    client = get_sqs_client()
    client.send_message(
        QueueUrl=settings.SQS_QUEUE_URL,
        MessageBody=json.dumps({
            "lecture_id": lecture_id,
            "audio_file_url": audio_file_url,
            "slide_file_url": slide_file_url,
        }),
    )
```

### 핵심: `sqs_worker.py`

```python
"""SQS 폴링 워커 — python sqs_worker.py로 실행"""
import json, asyncio, logging, boto3
from openai import OpenAI
from app.config import get_settings
from app.database import get_supabase
from app.services.pipeline import AnalysisPipeline
# ... (서비스 import 생략)

def poll_and_process():
    settings = get_settings()
    sqs = boto3.client("sqs", ...)
    openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    db = get_supabase()
    
    while True:
        response = sqs.receive_message(QueueUrl=settings.SQS_QUEUE_URL,
            MaxNumberOfMessages=1, WaitTimeSeconds=20)
        for msg in response.get("Messages", []):
            body = json.loads(msg["Body"])
            # Storage에서 다운로드 → 파이프라인 실행 → 메시지 삭제
            ...
            sqs.delete_message(QueueUrl=settings.SQS_QUEUE_URL,
                ReceiptHandle=msg["ReceiptHandle"])

if __name__ == "__main__":
    poll_and_process()
```

### 하위 호환성

`SQS_QUEUE_URL` 미설정 → 기존 BackgroundTasks 폴백:

```python
if settings.SQS_QUEUE_URL:
    send_analysis_message(...)
else:
    background_tasks.add_task(run_pipeline_background, ...)
```

### AWS SQS 큐 생성

- Type: Standard
- Name: `lectogrow-analysis-queue`
- Visibility timeout: 900초 (15분)
- Receive wait time: 20초 (long polling)

---

## 카테고리 4: slide-images 버킷 실제 업로드

### 현재 코드 (`pipeline.py:155`)

```python
# TODO: [INFRA] slide-images 버킷에 실제 PNG를 업로드하고 URL을 저장
image_url = f"slides/{lecture_id}/slide_{slide_number}.png"  # 플레이스홀더
```

### 전환 방안

1. `SlideProcessor.process()`가 이미지 리스트를 같이 반환
2. `pipeline._save_results()`에서 이미지를 `slide-images` 버킷에 업로드

### 변경할 파일

| 파일 | 변경 내용 |
|------|----------|
| `app/services/slide_processor.py` | `process()` 반환값: `tuple[list[SlideContent], list[Image]]` |
| `app/services/pipeline.py` | `_save_results()`에서 이미지 PNG 변환 후 Storage 업로드 |
| `app/models/analysis.py` | `PipelineResult`에 `slide_images` 필드 추가 (선택) |

### 핵심 구현

```python
# slide_processor.py
async def process(self, file_bytes, file_name):
    images = self.convert_to_images(file_bytes, file_name)
    results = []
    for idx, img in enumerate(images):
        result = await self.recognize_slide(image=img, slide_number=idx + 1)
        results.append(result)
    return results, images  # 이미지도 같이 반환
```

```python
# pipeline.py — _save_results()
import io

for idx, sc in enumerate(result.slide_contents or []):
    image_url = f"{lecture_id}/slide_{sc.slide_number}.png"
    if result.slide_images and idx < len(result.slide_images):
        buf = io.BytesIO()
        result.slide_images[idx].save(buf, format="PNG")
        self._db.storage.from_("slide-images").upload(image_url, buf.getvalue())
    self._db.table("slide_analyses").insert({
        "lecture_id": lecture_id,
        "slide_number": sc.slide_number,
        "image_url": image_url,
        "recognized_content": sc.content,
    }).execute()
```

### 테스트 영향

- `test_pipeline.py`, `test_slide_processor.py` mock 수정 필요 (반환값 변경)

---

## 카테고리 5: LibreOffice headless PPTX 변환

### 현재 코드 (`slide_processor.py:112`)

PPTX → 빈 이미지 생성 (슬라이드 수만 셈, 실제 렌더링 없음)

### 전환 방안

```
PPTX → LibreOffice headless → PDF → pdf2image → PIL Image 리스트
```

### 시스템 의존성

```bash
# macOS
brew install --cask libreoffice

# Ubuntu/EC2
sudo apt-get install -y libreoffice-core libreoffice-impress
```

### 변경할 파일

| 파일 | 변경 내용 |
|------|----------|
| `app/services/slide_processor.py` | `_pptx_to_images()` 교체 |

### 핵심 구현

```python
import subprocess, tempfile, os

@staticmethod
def _pptx_to_images(file_bytes: bytes) -> list[Image.Image]:
    with tempfile.TemporaryDirectory() as tmpdir:
        pptx_path = os.path.join(tmpdir, "input.pptx")
        with open(pptx_path, "wb") as f:
            f.write(file_bytes)
        
        result = subprocess.run(
            ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", tmpdir, pptx_path],
            capture_output=True, timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError(f"LibreOffice 변환 실패: {result.stderr.decode()}")
        
        pdf_path = os.path.join(tmpdir, "input.pdf")
        with open(pdf_path, "rb") as f:
            return list(convert_from_bytes(f.read()))
```

### 폴백: LibreOffice 미설치 시 기존 플레이스홀더 방식

---

## 환경변수 최종 정리

### 전환 후 `.env.example`

```dotenv
# ─── 필수 ───
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key
OPENAI_API_KEY=sk-your-openai-api-key

# ─── Clerk 인증 (선택 — 미설정 시 인증 스킵) ───
CLERK_ISSUER=https://your-clerk.clerk.accounts.dev
CLERK_JWKS_URL=https://your-clerk.clerk.accounts.dev/.well-known/jwks.json

# ─── AWS SQS (선택 — 미설정 시 BackgroundTasks 폴백) ───
AWS_REGION=ap-northeast-2
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
SQS_QUEUE_URL=https://sqs.ap-northeast-2.amazonaws.com/123456789/lectogrow-analysis-queue

# ─── CORS (선택 — 미설정 시 "*") ───
CORS_ORIGINS=https://lectogrow.vercel.app,http://localhost:3000

# ─── App ───
APP_ENV=development
LOG_LEVEL=INFO
```

---

## 구현 우선순위

| 순서 | 카테고리 | 난이도 | 이유 |
|:---:|---------|:------:|------|
| **1** | CORS 설정 | ⭐ | 3줄 변경, 즉시 적용 |
| **2** | slide-images 업로드 | ⭐⭐ | 파이프라인 내부 변경, 기능 완성에 필수 |
| **3** | LibreOffice 변환 | ⭐⭐ | 시스템 패키지, PPTX 지원에 필수 |
| **4** | Clerk 인증 | ⭐⭐⭐ | 신규 모듈 + 라우터 전체 변경 + 테스트 |
| **5** | SQS 워커 | ⭐⭐⭐ | 신규 파일 2개 + AWS 리소스 + 배포 |

---

## 필요 패키지 추가

```txt
PyJWT>=2.9.0
cryptography>=44.0.0
boto3>=1.38.0
```

## 시스템 의존성 추가

```bash
# macOS
brew install --cask libreoffice

# Ubuntu/EC2
sudo apt-get install -y libreoffice-core libreoffice-impress
```

---

## 변경 파일 전체 목록

| 파일 | 신규/수정 | 카테고리 |
|------|:--------:|---------|
| `app/config.py` | 수정 | CORS, Clerk, SQS |
| `app/auth.py` | **신규** | Clerk |
| `app/sqs.py` | **신규** | SQS |
| `sqs_worker.py` | **신규** | SQS |
| `main.py` | 수정 | CORS |
| `app/routers/lectures.py` | 수정 | Clerk, SQS |
| `app/models/lecture.py` | 수정 | Clerk |
| `app/services/slide_processor.py` | 수정 | LibreOffice |
| `app/services/pipeline.py` | 수정 | slide-images |
| `app/models/analysis.py` | 수정 | slide-images |
| `.env.example` | 수정 | 전체 |
| `requirements.txt` | 수정 | Clerk, SQS |
| `tests/conftest.py` | 수정 | Clerk |

---

*마지막 업데이트: 2026-04-12*
*검색 기준: `grep -rn "TODO" app/ main.py` — 8건*

---

위 내용을 아래 명령어로 파일 생성하시면 됩니다:

```bash
# .agent/infra 디렉토리는 이미 존재함
cat > /Users/hajiwon/Documents/workspace/application/lectogrow-ai/.agent/infra/research.md << 'RESEARCH_EOF'
(위 마크다운 전체 내용 붙여넣기)
RESEARCH_EOF
```

또는 에디터에서 직접 `.agent/infra/research.md` 파일을 만들고 위 내용을 붙여넣으시면 됩니다.

---

### 요약

코드 전체에서 **8개의 `TODO: [INFRA]`** 를 찾았고, **5개 카테고리**로 분류했습니다:

| 카테고리 | TODO 수 | 핵심 변경 |
|---------|:-------:|----------|
| **CORS** | 1 | 환경변수에서 허용 도메인 로드 |
| **Clerk 인증** | 3 | `app/auth.py` 신규 생성, JWT JWKS 검증 |
| **SQS 워커** | 2 | `app/sqs.py` + `sqs_worker.py` 신규 생성 |
| **slide-images 업로드** | 1 | 파이프라인에서 실제 PNG를 Storage에 업로드 |
| **LibreOffice** | 1 | PPTX → LibreOffice headless → PDF → 이미지 |

모든 카테고리에 **폴백 전략**이 있어서, 선택적 환경변수가 없으면 기존 방식으로 동작합니다.