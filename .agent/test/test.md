# LectoGrow AI — 테스트 가이드

> 모든 단위/통합 테스트는 외부 서비스(Supabase, OpenAI)를 **Mock** 처리하므로, 실제 API 키 없이도 실행 가능합니다.

---

## 사전 준비

```bash
# 1. 가상환경 활성화
source .venv/bin/activate

# 2. 의존성 설치 (최초 1회)
pip install -r requirements.txt

# 3. import 에러 방지용 더미 환경변수 설정 (실제 접속 안 함)
export SUPABASE_URL="https://dummy.supabase.co"
export SUPABASE_KEY="dummy-key"
export OPENAI_API_KEY="sk-dummy"
```

---

## 전체 테스트 실행

```bash
# 전체 테스트 스위트 (43개)
pytest tests/ -v 

# 단위 테스트만 (34개)
pytest tests/unit/ -v

# 통합 테스트만 (9개)
pytest tests/integration/ -v
```

---

## 스텝별 테스트 실행

| 스텝 | 대상 | 명령어 | 예상 결과 |
|------|------|--------|-----------|
| **Step 0** | 모델 + 설정 | `pytest tests/unit/test_models.py tests/unit/test_config.py -v` | 8 passed |
| **Step 1** | 음성 전사 | `pytest tests/unit/test_transcription.py -v` | 5 passed |
| **Step 2** | 슬라이드 처리 | `pytest tests/unit/test_slide_processor.py -v` | 6 passed |
| **Step 3** | 교차 분석 (커버리지) | `pytest tests/unit/test_coverage_analyzer.py -v` | 4 passed |
| **Step 4** | 전달력 분석 | `pytest tests/unit/test_delivery_analyzer.py -v` | 4 passed |
| **Step 5** | 보강 제안 | `pytest tests/unit/test_suggestion_generator.py -v` | 3 passed |
| **Step 6** | 파이프라인 오케스트레이터 | `pytest tests/unit/test_pipeline.py -v` | 4 passed |
| **Step 7** | API 통합 | `pytest tests/integration/ -v` | 9 passed |

---

## 누적 검증 (스텝 완료 시점별)

각 스텝을 순서대로 구현할 때 이전 스텝 테스트가 깨지지 않았는지 확인:

```bash
# Step 0 완료 시
pytest tests/unit/test_models.py tests/unit/test_config.py -v

# Step 1 완료 시
pytest tests/unit/ -k "models or config or transcription" -v

# Step 2 완료 시
pytest tests/unit/ -k "models or config or transcription or slide" -v

# Step 3 완료 시
pytest tests/unit/ -k "not delivery and not suggestion and not pipeline" -v

# Step 4 완료 시
pytest tests/unit/ -k "not suggestion and not pipeline" -v

# Step 5 완료 시
pytest tests/unit/ -k "not pipeline" -v

# Step 6 완료 시
pytest tests/unit/ -v

# Step 7 완료 시 (최종)
pytest tests/ -v --tb=short
```

---

## 테스트 파일 구조

```
tests/
├── __init__.py
├── conftest.py                          # 공통 픽스처 (client, mock_supabase, mock_openai, sample_*)
├── unit/
│   ├── __init__.py
│   ├── test_models.py                   # Pydantic 모델 직렬화 검증 (6개)
│   ├── test_config.py                   # 환경변수 로드 검증 (2개)
│   ├── test_transcription.py            # 음성 전사 서비스 (5개)
│   ├── test_slide_processor.py          # 슬라이드 처리 서비스 (6개)
│   ├── test_coverage_analyzer.py        # 교차 분석 서비스 (4개)
│   ├── test_delivery_analyzer.py        # 전달력 분석 서비스 (4개)
│   ├── test_suggestion_generator.py     # 보강 제안 서비스 (3개)
│   └── test_pipeline.py                 # 파이프라인 오케스트레이터 (4개)
└── integration/
    ├── __init__.py
    ├── test_lecture_api.py              # 강의 CRUD + 분석 트리거 API (6개)
    └── test_report_api.py               # 분석 리포트 조회 API (3개)
```

---

## 테스트 검증 포인트 상세

### 단위 테스트 — 무엇을 검증하는가

| 테스트 파일 | 핵심 검증 사항 |
|------------|---------------|
| `test_models.py` | Pydantic 필드 검증, enum 값 확인, 빈 제목 거부 |
| `test_config.py` | 환경변수 로드 성공, 필수 키 누락 시 에러 |
| `test_transcription.py` | 전사 결과 구조, 빈 오디오 거부, mp3/mp4 지원, wav 거부, 무음 필터링 |
| `test_slide_processor.py` | PDF→이미지 변환, PPTX 변환, Vision 인식 결과, 전체 처리, 768px 리사이즈, docx 거부 |
| `test_coverage_analyzer.py` | 전체 슬라이드 커버리지, enum 검증, 긴 텍스트 청크 처리, detail 필수 |
| `test_delivery_analyzer.py` | 4가지 분석 타입, 타임스탬프 범위, start < end 보장, detail 필수 |
| `test_suggestion_generator.py` | 약한 슬라이드 제안 생성, 제안 타입 검증, actionable 내용 |
| `test_pipeline.py` | 실행 순서 보장, 결과 완전성, DB 상태 업데이트, 에러 전파 |

### 통합 테스트 — 무엇을 검증하는가

| 테스트 파일 | 핵심 검증 사항 |
|------------|---------------|
| `test_lecture_api.py` | 업로드 201 + lecture_id 반환, 파일 누락 시 422, 분석 트리거 202, 중복 분석 409, 상태 조회 200, 미존재 404 |
| `test_report_api.py` | 리포트 전체 조회 200 (3개 섹션), 미완료 400, 미존재 404 |

---

## 실제 API 테스트 (수동 — Supabase + OpenAI 연동 후)

> ⚠️ 아래는 실제 서버 실행 후 진행하는 E2E 테스트입니다. `.env`에 진짜 키가 있어야 합니다.

### 서버 실행

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Swagger UI

```
http://localhost:8000/docs
```

브라우저에서 열면 모든 엔드포인트를 UI로 테스트 가능합니다.

### curl 테스트

```bash
# 1. 헬스체크
curl http://localhost:8000/health
# → {"status": "ok"}

# 2. 강의 업로드
curl -X POST http://localhost:8000/api/v1/lectures/upload \
  -F "title=파이썬 기초 1강" \
  -F "user_id=user-test-001" \
  -F "audio_file=@/path/to/lecture.mp3" \
  -F "slide_file=@/path/to/slide.pdf"
# → {"lecture_id": "...", "status": "uploaded", "message": "강의 업로드 완료"}

# 3. 분석 트리거 (lecture_id를 위 응답에서 복사)
curl -X POST http://localhost:8000/api/v1/lectures/{lecture_id}/analyze
# → {"lecture_id": "...", "status": "processing", "message": "분석을 시작합니다"}

# 4. 상태 확인 (폴링)
curl http://localhost:8000/api/v1/lectures/{lecture_id}
# → processing / completed / failed

# 5. 리포트 조회 (completed 이후)
curl http://localhost:8000/api/v1/lectures/{lecture_id}/report
# → {"lecture_id": "...", "coverage_results": [...], "delivery_results": [...], "suggestion_results": [...]}

# 6. 강의 목록
curl "http://localhost:8000/api/v1/lectures?user_id=user-test-001"
```

---

## 트러블슈팅

| 증상 | 원인 | 해결 |
|------|------|------|
| `ModuleNotFoundError: No module named 'app'` | 가상환경 미활성화 또는 의존성 미설치 | `source .venv/bin/activate && pip install -r requirements.txt` |
| `ValidationError` on Settings | 환경변수 미설정 | 더미 환경변수 export (위 사전 준비 참고) |
| `pdf2image.exceptions.PDFInfoNotInstalledError` | poppler 미설치 | `brew install poppler` |
| 테스트에서 `asyncio` 관련 warning | `asyncio_mode` 설정 | `pyproject.toml`에 `asyncio_mode = "auto"` 이미 설정됨 (정상) |

---

*마지막 업데이트: 2026-04-11*

