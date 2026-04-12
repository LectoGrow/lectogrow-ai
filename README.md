# LectoGrow AI

강의 음성과 슬라이드를 분석하여 강사에게 개선 피드백을 제공하는 AI 기반 강의 분석 백엔드 서비스이다.

## 주요 기능

- **음성 전사** - 강의 오디오를 텍스트로 변환 (OpenAI gpt-4o-transcribe)
- **슬라이드 인식** - PDF 슬라이드에서 텍스트와 이미지 추출
- **커버리지 분석** - 슬라이드 내용 대비 실제 강의에서 다룬 범위 분석
- **전달력 분석** - 강의 속도, 반복, 핵심 누락 등 전달 품질 평가
- **개선 제안** - 내용, 예시, 구조에 대한 구체적 개선안 생성

## 기술 스택

| 구분 | 기술 |
|------|------|
| 언어 | Python 3.13 |
| 프레임워크 | FastAPI, Uvicorn |
| AI | OpenAI API (gpt-4o-transcribe, gpt-4o-mini, Vision) |
| 메시지 큐 | AWS SQS |
| 데이터베이스/스토리지 | Supabase |
| 슬라이드 처리 | pdf2image, python-pptx, Pillow |
| 텍스트 처리 | LangChain (청크 분할, 프롬프트 관리) |

## 설치 및 실행

### 사전 요구사항

- Python 3.13 이상
- poppler (PDF 이미지 변환에 필요)
- LibreOffice (PPTX 이미지 변환에 필요)
- `.env` 파일 설정 (`.env.example` 참고)

```bash
# macOS
brew install poppler
brew install --cask libreoffice

# Linux (Ubuntu/Debian)
sudo apt-get install -y poppler-utils
sudo apt-get install -y libreoffice-core libreoffice-impress
```

### 환경 변수 설정

```bash
cp .env.example .env
```

필수 환경 변수:

- `SUPABASE_URL` - Supabase 프로젝트 URL
- `SUPABASE_KEY` - Service role API 키
- `OPENAI_API_KEY` - OpenAI API 키
- `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` - AWS 인증 정보
- `SQS_QUEUE_URL` - SQS 큐 URL

### 의존성 설치

```bash
pip install -r requirements.txt
```

### 실행

개발 서버:

```bash
uvicorn main:app --reload
```

SQS 워커 (프로덕션):

```bash
python sqs_worker.py
```

### 테스트

```bash
pytest tests/
```
