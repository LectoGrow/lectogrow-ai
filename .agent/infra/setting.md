# LectoGrow AI — 인프라 & 환경 설정 가이드

> 내가 직접 해야 할 설정 작업들을 단계별로 정리한 문서
> DB·Storage 구조는 `.agent/db/plan.md` 기준

---

## ✅ 체크리스트 요약

| # | 작업 | 필요 서비스 | 완료 |
|---|------|:-----------:|:----:|
| 1 | Python 가상환경 생성 + 의존성 설치 | 없음 | ▢ |
| 2 | poppler 시스템 패키지 설치 | 없음 (Homebrew) | ▢ |
| 3 | `.env` 파일 생성 + 실제 키 입력 | Supabase, OpenAI | ▢ |
| 4 | Supabase 테이블 6개 생성 (SQL) | Supabase | ▢ |
| 5 | Supabase Storage 버킷 3개 생성 | Supabase | ▢ |
| 6 | 단위 테스트 실행으로 코드 정상 확인 | 없음 | ▢ |
| 7 | 로컬 서버 실행 + 헬스체크 확인 | Supabase | ▢ |

---

## 1. Python 가상환경 생성 + 의존성 설치

```bash
cd /Users/hajiwon/Documents/workspace/application/lectogrow-ai

# 가상환경 생성 (최초 1회)
python3 -m venv .venv

# 가상환경 활성화
source .venv/bin/activate

# 의존성 설치
pip install -r requirements.txt
```

### 설치 확인

```bash
python -c "import fastapi; print(fastapi.__version__)"
python -c "import openai; print(openai.__version__)"
python -c "import supabase; print('supabase OK')"
```

---

## 2. poppler 시스템 패키지 설치

`pdf2image` 라이브러리가 PDF → 이미지 변환 시 `poppler`를 필요로 합니다.

```bash
brew install poppler
```

### 설치 확인

```bash
which pdftoppm
# → /opt/homebrew/bin/pdftoppm 같은 경로 출력되면 OK
```

> ⚠️ 미설치 시 PDF 슬라이드 처리에서 `PDFInfoNotInstalledError` 발생

---

## 3. `.env` 파일 생성

현재 `.env` 파일이 더미 값으로 되어 있습니다. 실제 값으로 교체해야 합니다.

```bash
# 이미 파일이 있으면 편집, 없으면 복사
cp .env.example .env
```

### `.env` 파일 내용 (실제 값으로 교체):

```dotenv
# Supabase
SUPABASE_URL=https://your-actual-project.supabase.co
SUPABASE_KEY=your-actual-service-role-key

# OpenAI
OPENAI_API_KEY=sk-your-actual-openai-api-key

# App
APP_ENV=development
LOG_LEVEL=INFO
```

### 3-1. Supabase 키 확인 방법

1. [Supabase 대시보드](https://supabase.com/dashboard) 접속
2. 프로젝트 선택
3. **Settings** → **API** 메뉴
4. **Project URL** → `SUPABASE_URL`에 복사
5. **service_role** key → `SUPABASE_KEY`에 복사

> **⚠️ `service_role` 키를 사용해야 합니다 (anon key 아님!)**
>
> | | `anon` key | `service_role` key |
> |---|---|---|
> | **용도** | 프론트엔드 (브라우저 공개 노출 가능) | 백엔드 서버 (절대 공개 노출 금지) |
> | **RLS** | RLS 정책 적용받음 | RLS **우회** (모든 권한) |
> | **이 프로젝트** | ❌ 사용 안 함 | ✅ `SUPABASE_KEY`에 사용 |
>
> 이 서버는 FastAPI 백엔드로, Storage 업로드/다운로드, 테이블 INSERT/UPDATE/SELECT를
> 모두 수행합니다. `anon` 키를 사용하면 RLS 정책 없이는 대부분의 작업이 차단됩니다.

### 3-2. OpenAI API 키 확인 방법

1. [OpenAI API Keys](https://platform.openai.com/api-keys) 접속
2. **Create new secret key** 클릭
3. 생성된 키를 `OPENAI_API_KEY`에 복사

#### 필요 모델 & 최소 플랜

| 모델 | 용도 | 비고 |
|------|------|------|
| `gpt-4o-transcribe` | 음성 전사 (기능 01) | Audio API 사용 |
| `gpt-4o` | 슬라이드 Vision 인식 (기능 01) | Vision API 사용 |
| `gpt-4o-mini` | 커버리지·전달력·보강 분석 (기능 02-04) | JSON mode 사용 |

> 사용 가능 여부는 OpenAI 대시보드의 Usage → Models에서 확인

---

## 4. Supabase 데이터베이스 테이블 생성

> ⚠️ 아래 SQL은 `.agent/db/plan.md`의 **확정 스키마**입니다.

Supabase 대시보드 → **SQL Editor** → **New query**에서 아래 SQL을 실행합니다.

```sql
-- ============================================
-- LectoGrow AI — 데이터베이스 스키마
-- (.agent/db/plan.md 기준)
-- ============================================

-- ─── 1. lectures ───────────────────────────────────────────────────────────
CREATE TABLE lectures (
  id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         TEXT        NOT NULL,
  title           TEXT        NOT NULL CHECK (char_length(title) <= 200),
  audio_file_url  TEXT,
  slide_file_url  TEXT,
  status          TEXT        NOT NULL DEFAULT 'uploaded'
                    CHECK (status IN ('uploaded', 'processing', 'completed', 'failed')),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_lectures_user_id ON lectures(user_id);

-- updated_at 자동 갱신 트리거
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_lectures_updated_at
  BEFORE UPDATE ON lectures
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at();

-- ─── 2. transcriptions ──────────────────────────────────────────────────────
CREATE TABLE transcriptions (
  id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id  UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  content     TEXT        NOT NULL,
  timestamps  JSONB       NOT NULL DEFAULT '[]',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_transcriptions_lecture_id ON transcriptions(lecture_id);

-- ─── 3. slide_analyses ──────────────────────────────────────────────────────
CREATE TABLE slide_analyses (
  id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id          UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  slide_number        INTEGER     NOT NULL,
  image_url           TEXT        NOT NULL,
  recognized_content  TEXT        NOT NULL,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_slide_analyses_lecture_id ON slide_analyses(lecture_id);

-- ─── 4. coverage_results ────────────────────────────────────────────────────
CREATE TABLE coverage_results (
  id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id      UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  slide_number    INTEGER     NOT NULL,
  coverage_level  TEXT        NOT NULL
                    CHECK (coverage_level IN ('sufficient', 'insufficient', 'not_mentioned')),
  detail          JSONB       NOT NULL DEFAULT '{}',
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_coverage_results_lecture_id ON coverage_results(lecture_id);

-- ─── 5. delivery_results ────────────────────────────────────────────────────
CREATE TABLE delivery_results (
  id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id       UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  analysis_type    TEXT        NOT NULL
                     CHECK (analysis_type IN ('speed', 'repetition', 'key_missing', 'strength')),
  timestamp_start  INTEGER     NOT NULL,
  timestamp_end    INTEGER     NOT NULL,
  detail           JSONB       NOT NULL DEFAULT '{}',
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_delivery_results_lecture_id ON delivery_results(lecture_id);

-- ─── 6. improvement_suggestions ─────────────────────────────────────────────
CREATE TABLE improvement_suggestions (
  id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id       UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  slide_number     INTEGER     NOT NULL,
  suggestion_type  TEXT        NOT NULL
                     CHECK (suggestion_type IN ('content', 'example', 'structure')),
  content          TEXT        NOT NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_improvement_suggestions_lecture_id ON improvement_suggestions(lecture_id);
```

### 테이블 생성 확인

SQL Editor에서:

```sql
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
```

아래 **6개** 테이블이 모두 있어야 합니다:
- `coverage_results`
- `delivery_results`
- `improvement_suggestions`
- `lectures`
- `slide_analyses`
- `transcriptions`

### 테이블 ERD (관계)

```
lectures (1) ─────── (N) transcriptions
    │
    ├──────────────── (N) slide_analyses
    │
    ├──────────────── (N) coverage_results
    │
    ├──────────────── (N) delivery_results
    │
    └──────────────── (N) improvement_suggestions
```

### 테이블별 쓰기/읽기 주체

| 테이블 | 생성 주체 | 읽기 주체 |
|---|---|---|
| `lectures` | Next.js (POST) + FastAPI (status UPDATE) | Next.js (GET), FastAPI |
| `transcriptions` | FastAPI 워커 | (MVP에서는 직접 노출 안 함) |
| `slide_analyses` | FastAPI 워커 | (MVP에서는 직접 노출 안 함) |
| `coverage_results` | FastAPI 워커 | Next.js (리포트 GET) |
| `delivery_results` | FastAPI 워커 | Next.js (리포트 GET) |
| `improvement_suggestions` | FastAPI 워커 | Next.js (리포트 GET) |

### 주요 스키마 차이점 (이전 코드 대비)

> FastAPI `pipeline.py`의 DB 저장 로직이 아래 변경에 맞춰 수정 필요

| 항목 | 이전 (FastAPI 코드) | 확정 (plan.md) |
|---|---|---|
| `coverage_results.detail` | `TEXT` (문자열) | **`JSONB`** (JSON 객체) |
| `delivery_results.detail` | `TEXT` (문자열) | **`JSONB`** (JSON 객체) |
| `delivery_results.timestamp_*` | `FLOAT` | **`INTEGER`** (초 단위) |
| `slide_analyses` 테이블 | 없음 | **신규 추가** |
| `transcriptions.content` | `NULL` 허용 | **`NOT NULL`** |

---

## 5. Supabase Storage 버킷 생성

> ⚠️ `.agent/db/plan.md` 기준 **3개 버킷** (용도별 분리)

### 방법 A: 대시보드 UI

Supabase 대시보드 → **Storage** 메뉴에서 **New bucket** 3회:

| 버킷 ID | 이름 | Public | 용도 |
|---|---|:---:|---|
| `lecture-audio` | lecture-audio | **OFF** | 강의 녹음 파일 (mp3, mp4) |
| `lecture-slides` | lecture-slides | **OFF** | 강의자료 파일 (pdf, ppt, pptx) |
| `slide-images` | slide-images | **OFF** | 슬라이드 변환 PNG (FastAPI 업로드) |

### 방법 B: SQL

```sql
INSERT INTO storage.buckets (id, name, public) VALUES
  ('lecture-audio', 'lecture-audio', false),
  ('lecture-slides', 'lecture-slides', false),
  ('slide-images', 'slide-images', false);
```

### 버킷 생성 확인

대시보드 Storage 페이지에서 3개 버킷(`lecture-audio`, `lecture-slides`, `slide-images`)이 보이면 OK.

### Storage 정책

현재는 **Service Role Key**로 서버 사이드에서만 접근하므로 별도 RLS/정책 설정 불필요.
클라이언트 직접 업로드로 전환 시 별도 정책 추가.

---

## 6. 단위 테스트 실행 확인

```bash
source .venv/bin/activate

# 더미 환경변수 (테스트 시 실제 접속 안 함)
export SUPABASE_URL="https://dummy.supabase.co"
export SUPABASE_KEY="dummy-key"
export OPENAI_API_KEY="sk-dummy"

# 전체 테스트
pytest tests/ -v
```

> 43개 전부 passed 되면 코드 구현이 정상입니다.
> 상세한 테스트 가이드는 `.agent/test/test.md` 참고.

---

## 7. 로컬 서버 실행 확인

> ⚠️ 이 단계부터는 `.env`에 **실제 Supabase 키**가 있어야 합니다.

```bash
source .venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 동작 확인

```bash
# 헬스체크
curl http://localhost:8000/health
# → {"status": "ok"}

# Swagger UI
open http://localhost:8000/docs
```

---

## 📌 FastAPI 코드 ↔ DB 스키마 정합성 TODO

> 현재 FastAPI 코드(`pipeline.py`, `lectures.py`)가 이전 스키마 기준으로 작성되어 있습니다.
> 아래 항목을 수정해야 실제 DB 연동 시 에러가 발생하지 않습니다.

| 파일 | 수정 사항 |
|------|----------|
| `app/routers/lectures.py` | Storage 버킷명: `lecture-files` → `lecture-audio` / `lecture-slides`로 분리 |
| `app/services/pipeline.py` | `coverage_results.detail`: 문자열 → `{"text": "..."}` JSON 객체로 변환 |
| `app/services/pipeline.py` | `delivery_results.detail`: 문자열 → `{"text": "..."}` JSON 객체로 변환 |
| `app/services/pipeline.py` | `delivery_results.timestamp_*`: float → `int()` 변환 |
| `app/services/pipeline.py` | `slide_analyses` 테이블에 슬라이드 인식 결과 저장 로직 추가 |

---

## 📌 추후 인프라 전환 시 해야 할 일

> 코드에서 `# TODO: [INFRA]` 태그로 검색하면 수정 필요한 위치를 모두 찾을 수 있습니다.

```bash
grep -rn "TODO: \[INFRA\]" app/ main.py
```

| 태그 | 현재 (임시) | 전환 후 (목표) | 관련 파일 |
|------|------------|---------------|-----------|
| `[INFRA] SQS` | `POST /analyze` 엔드포인트 + BackgroundTasks | SQS 폴링 워커 (`sqs_worker.py`) | `app/routers/lectures.py` |
| `[INFRA] Clerk` | `user_id`를 요청 파라미터로 전달 | Clerk JWT 미들웨어에서 자동 추출 | `app/routers/lectures.py`, `app/models/lecture.py` |
| `[INFRA] EC2` | 로컬 `uvicorn` 실행 | EC2 + systemd + nginx 배포 | 배포 스크립트 |
| `[INFRA] CORS` | `allow_origins=["*"]` | Next.js 프론트 도메인만 허용 | `main.py` |
| `[INFRA] LibreOffice` | PPTX → 플레이스홀더 이미지 | LibreOffice headless 변환 | `app/services/slide_processor.py` |

---

*마지막 업데이트: 2026-04-11*
*기반 스키마: `.agent/db/plan.md`*
