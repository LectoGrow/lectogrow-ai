# LectoGrow 아키텍처

## 개요

1인 풀스택 개발 환경을 기준으로 구성한 아키텍처다. 배포는 AWS 프리티어와 Vercel 무료 플랜을 기반으로 하며, AI 파이프라인은 OpenAI API로 단일화한다.

## 기술 스택

| 레이어 | 기술 | 선택 이유 |
|---|---|---|
| 프론트엔드 | Next.js 14 (App Router, TypeScript) | 프론트와 API Routes를 단일 레포에서 관리, Vercel 배포 최적화 |
| 인증 | Clerk | 소셜 로그인·세션 관리를 별도 구현 없이 즉시 적용 |
| DB·스토리지 | Supabase (PostgreSQL + Storage) | DB와 파일 저장을 단일 서비스로 통합, RDS 대비 초기 셋업 간소화 |
| AI 파이프라인 | FastAPI (Python) + LangChain | 장시간 AI 작업을 Next.js 타임아웃(10초) 밖에서 비동기 처리, LangChain으로 프롬프트·체인 관리 |
| 작업 큐 | AWS SQS | 파일 업로드 후 AI 분석을 비동기로 처리, 동시 요청 과부하 방지 |
| 배포 — 프론트 | Vercel | Next.js 배포 및 CDN |
| 배포 — AI 서버 | AWS EC2 t2.micro | FastAPI 배포 |
| CI/CD | GitHub Actions | 자동 빌드·배포 파이프라인 |

## AI 구성

OpenAI API 단일 사용으로 키 관리·청구·SDK를 통일한다.

| 기능 | 모델 | 용도 |
|---|---|---|
| 음성 전사 | gpt-4o-transcribe | 강의 파일(mp3·mp4) 전사 및 타임스탬프 생성 |
| 슬라이드 인식 | gpt-4o Vision | 슬라이드를 이미지로 변환 후 텍스트·코드·도표 통합 인식 |
| 교차 분석·피드백 | gpt-4o-mini | 슬라이드 커버리지 분류, 전달력 분석, 보강 제안 |

분석 품질이 부족할 경우 gpt-4o-mini를 gpt-4o로 교체한다.

## 슬라이드 처리 방식

텍스트 추출(pdfplumber, python-pptx) 방식은 이미지·도표·코드로만 구성된 슬라이드를 처리하지 못한다. 이를 해결하기 위해 슬라이드를 페이지 단위 이미지로 변환한 뒤 GPT-4o Vision으로 분석한다.

```
PDF·PPT 업로드
    ↓
pdf2image / python-pptx로 슬라이드를 페이지별 PNG로 변환
    ↓
GPT-4o Vision API에 이미지로 전달
    ↓
텍스트·이미지·코드·도표를 통합 인식하여 분석에 활용
```

## 데이터 흐름

```
사용자
  │
  ├── 파일 업로드 (mp3·mp4 / PDF·PPT)
  │       │
  │   Next.js API Routes
  │       │
  │       ├── Supabase Storage에 파일 저장
  │       └── AWS SQS에 분석 작업 메시지 전송
  │               │
  │           FastAPI 워커 (EC2)
  │               │
  │               ├── gpt-4o-transcribe → 음성 전사
  │               ├── pdf2image → 슬라이드 이미지 변환
  │               ├── gpt-4o Vision → 슬라이드 내용 인식
  │               └── LangChain + gpt-4o-mini → 교차 분석·피드백 생성
  │                       │
  │               Supabase DB에 결과 저장
  │
  └── 분석 완료 알림 수신 → 리포트 화면 조회
```

## LangChain 활용 전략

LangChain은 FastAPI 내 AI 파이프라인 관리에 한정하여 사용한다. 단순 API 호출은 OpenAI SDK로 직접 처리하고, 아래 두 경우에만 LangChain을 적용한다.

청크 분할 처리 — 30분 이상 강의 전사본은 컨텍스트 한도를 초과할 수 있다. LangChain의 TextSplitter로 약 5분 단위로 분할하고 결과를 병합한다.

프롬프트 관리 — 커버리지 분류, 전달력 분석, 보강 제안 등 용도별 프롬프트를 PromptTemplate으로 관리하여 재사용성과 유지보수성을 확보한다.

## 프롬프트 구조

토큰 낭비 최소화 및 출력 안정성 확보를 위해 분석 호출을 두 단계로 분리한다. 각 호출은 JSON 구조화 출력을 요청하여 파싱 안정성을 확보한다.

1호출 — 슬라이드 커버리지 분류: 전사본과 슬라이드 이미지 인식 결과를 입력으로 받아 슬라이드별 설명 충실도를 JSON으로 반환한다.

2호출 — 전달력 분석·보강 제안: 구간별 속도·반복 표현·핵심 누락을 분석하고 슬라이드별 개선안을 JSON으로 반환한다.

## 토큰 최적화 전략

슬라이드 이미지는 페이지당 저해상도(768px 기준)로 변환하여 Vision 토큰 비용을 절감한다. 전사본은 무음 구간 제거 후 LangChain TextSplitter로 청크 분할하여 처리한다. 반복 사용되는 시스템 프롬프트는 OpenAI 프롬프트 캐싱을 활용해 비용을 절감하며, max_tokens를 명시 설정하여 불필요한 장문 출력을 방지한다.

## 비용 구조

### 인프라

| 서비스 | 비용 |
|---|---|
| Vercel | 무료 플랜 |
| Supabase | 무료 플랜 (DB 500MB·Storage 1GB 한도) |
| AWS SQS | 월 100만 건 영구 무료 |
| AWS EC2 t2.micro | 12개월 프리티어 |

### AI API (약 30회 분석 기준)

| 항목 | 비용 |
|---|---|
| gpt-4o-transcribe | 약 $5.40 |
| gpt-4o Vision (슬라이드 인식) | 약 $1.50~2.70 |
| gpt-4o-mini (분석·피드백) | 약 $1.00 |
| 합계 | 약 $7.90~9.10 |
