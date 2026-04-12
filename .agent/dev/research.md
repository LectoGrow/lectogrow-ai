# LectoGrow 서비스 분석 리서치

> 이 문서는 `.agent/init/introduction.md`와 `.agent/init/architecture.md`를 심층 분석하여 서비스의 본질, 기술적 세부사항, 데이터 흐름, 비즈니스 로직을 체계적으로 정리한 것이다.

---

## 1. 서비스 정체성

### 1.1 한 줄 정의

**AI 기반 강사 성장 플랫폼** — 강의 녹음과 자료를 업로드하면 AI가 교차 분석하고, 피드백을 반영할수록 성장 이력이 데이터로 축적된다.

### 1.2 핵심 가치

- **강사 전용**: 학생이 아닌 강사의 성장에 초점
- **음성 × 자료 교차 분석**: 단순 STT가 아니라 슬라이드별 설명 충실도를 자동 평가
- **성장 루프**: 피드백 → 자료 개선 → 버전 누적 → 다음 강의의 반복 구조

### 1.3 경쟁 차별점

| 기존 서비스 | 한계 | LectoGrow 차별점 |
|---|---|---|
| 다글로·클로바노트 | 강의 녹음 요약이지만 학생용 도구 | 강사 전용, 설명 충실도 평가 |
| Gamma·Brisk | 자료 생성 보조이지만 실제 강의 분석 없음 | 음성 × 자료 교차 분석 |
| 일반 LMS | 학생 관리 중심, 강사 성장 기능 부재 | 성장 루프 구조, 버전 관리 |

---

## 2. 타깃 사용자

| 타깃 | 특성 | 핵심 니즈 |
|---|---|---|
| 직업훈련원 강사 | NCS 과정 분기 반복 운영 | 수강생 반응 외 피드백 수단 필요 |
| 학원·교습소 강사 | 동일 커리큘럼 주기적 운영 | 수년간 정체된 자료 개선 기준 |
| 기업교육 강사 | 사내강사·HRD 담당자 | 교육 품질 정량 데이터 필요 |
| 프리랜서 강사 | 다수 기관 외부 출강 | 수강생 수준별 자료 조정 기준 |

---

## 3. 기능 상세 분석

### 3.1 MVP 범위 (기능 01~04)

#### 기능 01 — 강의 업로드 & 자동 전사

- **입력**: 강의 파일(mp3·mp4) + 강의자료(PDF·PPT)
- **처리**:
  - 음성 파일 → `gpt-4o-transcribe` → 전사 텍스트 + 타임스탬프 생성
  - 강의자료 → `pdf2image` / `python-pptx` → 페이지별 PNG 변환 → `gpt-4o Vision` → 텍스트·도표·코드·이미지 통합 인식
- **출력**: 전사본(타임스탬프 포함), 슬라이드별 인식 결과
- **중요**: 텍스트 추출(pdfplumber 등)이 아닌 Vision 기반 처리를 선택한 이유는 이미지·도표·코드로만 구성된 슬라이드도 처리하기 위함

#### 기능 02 — 음성 × 자료 교차 분석

- **입력**: 전사본 + 슬라이드 인식 결과
- **처리**: `gpt-4o-mini` (또는 `gpt-4o`)로 슬라이드별 설명 충실도 분류
- **출력 (JSON)**: 슬라이드별 커버리지 분류
  - ✅ **충분히 설명됨** — 자료 내용이 음성에서 충실히 다뤄진 슬라이드
  - ⚠️ **부족하게 설명됨** — 자료는 있으나 설명이 짧거나 누락된 슬라이드
  - ❌ **언급 안 됨** — 자료에 있지만 전혀 설명하지 않은 슬라이드
- **이것이 서비스의 핵심 차별점**: 기존 서비스에 없는 교차 분석

#### 기능 03 — 전달력 피드백 리포트

- **입력**: 전사본 + 타임스탬프 + 슬라이드 인식 결과
- **처리**: `gpt-4o-mini`로 구간별 전달력 분석
- **출력 (JSON)**: 타임스탬프 기반 시각화 리포트
  - 🏃 **속도 분석**: 분당 발화 속도 이상 구간
  - 🔄 **반복 표현**: 과도한 단어·표현 반복 패턴
  - 🔑 **핵심 누락**: 슬라이드 키워드가 설명에서 빠진 구간
  - ⭐ **강점 구간**: 명확하고 밀도 있는 설명 구간

#### 기능 04 — AI 자료 보강 제안

- **입력**: 교차 분석 결과 + 전달력 분석 결과
- **처리**: `gpt-4o-mini`로 슬라이드별 개선안 생성
- **출력 (JSON)**:
  - 슬라이드별 보강 제안 (예: "이 페이지에서 ○○ 개념 설명을 보완하세요")
  - 예시 추가 제안 (추상적 설명 → 구체적 예시 삽입 권고)
  - 구조 제안 (설명 순서 및 슬라이드 흐름 개선안)

### 3.2 MVP 이후 기능 (기능 05~06)

#### 기능 05 — 강의자료 버전 관리

- 피드백 반영 후 자료를 수정하면 새 버전(v1, v2, v3…)으로 자동 저장
- 버전 간 커버리지 점수·전달력 지표 비교
- 강의 반복에 따른 개선 추이 그래프 시각화
- (후순위) 버전 diff 뷰: IDE 스타일 변경 사항 비교

#### 기능 06 — 강의 이력 대시보드

- 모든 강의의 분석 결과 통합 조회
- 커버리지 추이 그래프
- 반복 약점 탐지 (여러 강의에 걸친 취약 패턴 요약)
- 과목별·날짜별 강의 목록 및 리포트 빠른 접근

---

## 4. 핵심 성장 루프 (서비스 동작 흐름)

```
STEP 1: 강의 후 업로드
  → 녹음 파일(mp3/mp4) + 강의자료(PDF/PPT) 업로드

STEP 2: AI 교차 분석
  → 음성 전사 + 슬라이드 Vision 인식
  → 슬라이드별 커버리지 분류
  → 구간별 전달력 분석
  → 보강 제안 생성

STEP 3: 피드백 확인
  → 리포트 화면에서 분석 결과 검토

STEP 4: 자료 개선 & 저장
  → 피드백 반영하여 자료 수정
  → 새 버전으로 저장 (MVP 이후)
  → 다음 강의에서 반복 → 성장 데이터 축적
```

---

## 5. 기술 아키텍처 상세

### 5.1 기술 스택

| 레이어 | 기술 | 선택 이유 |
|---|---|---|
| **프론트엔드** | Next.js (App Router, TypeScript) | 프론트와 API Routes를 단일 레포에서 관리, Vercel 배포 최적화 |
| **스타일링** | Tailwind CSS v4 | PostCSS 기반, 유틸리티 퍼스트 |
| **인증** | Clerk | 소셜 로그인·세션 관리를 별도 구현 없이 즉시 적용 |
| **DB·스토리지** | Supabase (PostgreSQL + Storage) | DB와 파일 저장을 단일 서비스로 통합 |
| **AI 파이프라인** | FastAPI (Python) + LangChain | 장시간 AI 작업을 Next.js 타임아웃 밖에서 비동기 처리 |
| **작업 큐** | AWS SQS | 비동기 AI 분석 처리, 동시 요청 과부하 방지 |
| **배포 (프론트)** | Vercel | Next.js 배포 및 CDN |
| **배포 (AI 서버)** | AWS EC2 t2.micro | FastAPI 배포 |
| **CI/CD** | GitHub Actions | 자동 빌드·배포 파이프라인 |

### 5.2 현재 프로젝트 상태

- **Next.js 16.2.2** + **React 19.2.4** (최신 버전 사용 중)
- Tailwind CSS v4 + PostCSS 설정 완료
- 프로젝트 초기 상태 (기본 create-next-app 템플릿)
- App Router 사용 중 (app/ 디렉토리)
- `@/*` 경로 별칭 설정 완료

### 5.3 시스템 아키텍처 분리

이 프로젝트는 **두 개의 독립 시스템**으로 구성된다:

1. **lectogrow-web (이 레포)**: Next.js 프론트엔드 + API Routes
   - 사용자 인터페이스
   - 파일 업로드 처리
   - Supabase Storage 파일 저장
   - AWS SQS 메시지 전송
   - 분석 결과 조회 및 리포트 렌더링

2. **FastAPI AI 서버 (별도 레포/서비스)**: EC2에 배포
   - SQS 메시지 수신 (워커)
   - gpt-4o-transcribe로 음성 전사
   - pdf2image로 슬라이드 이미지 변환
   - gpt-4o Vision으로 슬라이드 인식
   - LangChain + gpt-4o-mini로 교차 분석·피드백 생성
   - 결과를 Supabase DB에 저장

---

## 6. 데이터 흐름 상세

### 6.1 업로드 → 분석 파이프라인

```
[사용자] → 파일 업로드 (mp3/mp4 + PDF/PPT)
    ↓
[Next.js API Routes]
    ├── Supabase Storage에 파일 저장
    └── AWS SQS에 분석 작업 메시지 전송
            ↓
[FastAPI 워커 (EC2)] — SQS 메시지 수신
    ├── gpt-4o-transcribe → 음성 전사 + 타임스탬프
    ├── pdf2image → 슬라이드 페이지별 PNG 변환
    ├── gpt-4o Vision → 슬라이드 내용 통합 인식
    └── LangChain + gpt-4o-mini
        ├── 1호출: 슬라이드 커버리지 분류 (JSON)
        └── 2호출: 전달력 분석 + 보강 제안 (JSON)
            ↓
[Supabase DB] ← 분석 결과 저장
    ↓
[사용자] ← 분석 완료 알림 → 리포트 화면 조회
```

### 6.2 Next.js (이 레포)의 역할

이 레포에서 처리해야 하는 것:
1. **사용자 인증** (Clerk)
2. **파일 업로드 UI** + API Route로 Supabase Storage 저장
3. **SQS 메시지 전송** (분석 작업 요청)
4. **분석 상태 폴링/알림** (분석 완료 여부 확인)
5. **리포트 UI** (Supabase DB에서 분석 결과 조회 후 시각화)
6. **대시보드 UI** (강의 이력, 성장 추이 — MVP 이후)

---

## 7. AI 파이프라인 상세

### 7.1 모델 매핑

| 기능 | 모델 | 용도 | 비고 |
|---|---|---|---|
| 음성 전사 | gpt-4o-transcribe | 강의 파일 전사 + 타임스탬프 | OpenAI SDK 직접 호출 |
| 슬라이드 인식 | gpt-4o Vision | 이미지 기반 통합 인식 | OpenAI SDK 직접 호출 |
| 교차 분석 | gpt-4o-mini | 커버리지 분류 | LangChain으로 관리 |
| 전달력 분석 | gpt-4o-mini | 속도·반복·누락 분석 | LangChain으로 관리 |
| 보강 제안 | gpt-4o-mini | 슬라이드별 개선안 | LangChain으로 관리 |

> 분석 품질 부족 시 gpt-4o-mini → gpt-4o 교체 가능

### 7.2 프롬프트 구조

토큰 효율과 출력 안정성을 위해 **2단계 호출**로 분리:

- **1호출 — 슬라이드 커버리지 분류**
  - 입력: 전사본 + 슬라이드 이미지 인식 결과
  - 출력: 슬라이드별 설명 충실도 JSON
  
- **2호출 — 전달력 분석·보강 제안**
  - 입력: 전사본 + 1호출 결과
  - 출력: 구간별 속도·반복·핵심 누락 분석 + 슬라이드별 개선안 JSON

### 7.3 LangChain 활용 범위 (FastAPI 내에서만)

- **TextSplitter**: 30분 이상 강의 전사본 → 약 5분 단위 청크 분할 후 결과 병합
- **PromptTemplate**: 커버리지 분류, 전달력 분석, 보강 제안 용도별 프롬프트 관리
- **나머지**: 단순 API 호출은 OpenAI SDK 직접 사용 (전사, Vision 등)

### 7.4 토큰 최적화 전략

- 슬라이드 이미지: 페이지당 **저해상도(768px 기준)** 변환 → Vision 토큰 비용 절감
- 전사본: **무음 구간 제거** 후 TextSplitter로 청크 분할
- 시스템 프롬프트: **OpenAI 프롬프트 캐싱** 활용
- `max_tokens` 명시 설정: 불필요한 장문 출력 방지

---

## 8. 슬라이드 처리 방식

### 왜 Vision인가?

| 방식 | 한계 |
|---|---|
| pdfplumber (텍스트 추출) | 이미지·도표·코드로만 구성된 슬라이드 처리 불가 |
| python-pptx (텍스트 추출) | 시각적 요소 인식 불가 |
| **GPT-4o Vision (채택)** | 텍스트·이미지·코드·도표 모두 통합 인식 가능 |

### 처리 파이프라인

```
PDF/PPT 업로드
    ↓
pdf2image / python-pptx로 페이지별 PNG 변환
    ↓
GPT-4o Vision API에 이미지 전달
    ↓
텍스트·이미지·코드·도표 통합 인식 → 분석 활용
```

---

## 9. 인프라·비용 구조

### 9.1 인프라 비용

| 서비스 | 플랜 | 제약 |
|---|---|---|
| Vercel | 무료 | — |
| Supabase | 무료 | DB 500MB, Storage 1GB |
| AWS SQS | 무료 | 월 100만 건 영구 무료 |
| AWS EC2 t2.micro | 프리티어 | 12개월 한정 |

### 9.2 AI API 비용 (약 30회 분석 기준)

| 항목 | 비용 |
|---|---|
| gpt-4o-transcribe | 약 $5.40 |
| gpt-4o Vision (슬라이드 인식) | 약 $1.50~2.70 |
| gpt-4o-mini (분석·피드백) | 약 $1.00 |
| **합계** | **약 $7.90~9.10** |

### 9.3 제약 사항 및 리스크

- **Supabase 무료 플랜 한도**: Storage 1GB → 대용량 강의 파일(mp4) 저장 시 빠르게 소진 가능
- **EC2 프리티어 12개월 한정**: 이후 유료 전환 또는 대안 필요
- **Next.js API Routes 타임아웃**: Vercel 무료 플랜 기준 10초 → AI 분석은 반드시 비동기(SQS + FastAPI)로 처리
- **1인 개발**: 프론트엔드(Next.js) + AI 서버(FastAPI) 두 시스템을 혼자 관리

---

## 10. 프론트엔드(이 레포) 필요 페이지·기능 도출

### 10.1 MVP 필수 페이지

| 페이지 | 경로(예상) | 기능 |
|---|---|---|
| 랜딩/홈 | `/` | 서비스 소개, 로그인/가입 CTA |
| 로그인/가입 | `/sign-in`, `/sign-up` | Clerk 인증 |
| 대시보드(강의 목록) | `/dashboard` | 업로드한 강의 목록, 분석 상태 표시 |
| 강의 업로드 | `/upload` 또는 `/dashboard/new` | mp3/mp4 + PDF/PPT 파일 업로드 폼 |
| 분석 진행 중 | `/lectures/[id]` | 분석 상태 폴링, 진행 표시 |
| 리포트 | `/lectures/[id]/report` | 교차 분석 결과, 전달력 리포트, 보강 제안 시각화 |

### 10.2 MVP 필수 API Routes

| 엔드포인트 | 메서드 | 기능 |
|---|---|---|
| `/api/lectures` | POST | 파일 업로드 → Supabase Storage 저장 + SQS 메시지 전송 |
| `/api/lectures` | GET | 사용자의 강의 목록 조회 |
| `/api/lectures/[id]` | GET | 강의 상세 + 분석 상태 조회 |
| `/api/lectures/[id]/report` | GET | 분석 결과(리포트 데이터) 조회 |

### 10.3 필요 외부 라이브러리 (프론트엔드)

- **@clerk/nextjs**: 인증
- **@supabase/supabase-js**: DB·Storage 접근
- **@aws-sdk/client-sqs**: SQS 메시지 전송
- **차트 라이브러리** (recharts 등): 전달력 그래프, 커버리지 시각화
- **파일 업로드 UI** (react-dropzone 등): 드래그앤드롭 업로드

---

## 11. 데이터 모델 (예상 Supabase 스키마)

### 주요 테이블

```
users (Clerk 연동)
├── id (Clerk user ID)
├── email
├── name
└── created_at

lectures
├── id
├── user_id (FK → users)
├── title
├── audio_file_url (Supabase Storage)
├── slide_file_url (Supabase Storage)
├── status (uploaded | processing | completed | failed)
├── created_at
└── updated_at

transcriptions
├── id
├── lecture_id (FK → lectures)
├── content (전사 텍스트)
├── timestamps (JSON — 타임스탬프 배열)
└── created_at

slide_analyses
├── id
├── lecture_id (FK → lectures)
├── slide_number
├── image_url (PNG 변환 이미지)
├── recognized_content (Vision 인식 결과)
└── created_at

coverage_results
├── id
├── lecture_id (FK → lectures)
├── slide_number
├── coverage_level (sufficient | insufficient | not_mentioned)
├── detail (JSON — 상세 분석)
└── created_at

delivery_results
├── id
├── lecture_id (FK → lectures)
├── analysis_type (speed | repetition | key_missing | strength)
├── timestamp_start
├── timestamp_end
├── detail (JSON — 상세 내용)
└── created_at

improvement_suggestions
├── id
├── lecture_id (FK → lectures)
├── slide_number
├── suggestion_type (content | example | structure)
├── content (제안 내용)
└── created_at
```

---

## 12. 핵심 설계 결정 요약

| 결정 | 이유 |
|---|---|
| Next.js + FastAPI 분리 | Vercel 타임아웃(10초) 회피, AI 작업 비동기 처리 |
| SQS 큐 사용 | 동시 요청 과부하 방지, 안정적 비동기 처리 |
| Vision 기반 슬라이드 분석 | 텍스트 추출 방식의 한계(이미지·도표·코드 처리 불가) 극복 |
| 2단계 프롬프트 호출 | 토큰 낭비 최소화 + 출력 안정성(JSON 구조화) |
| LangChain 제한적 사용 | 청크 분할과 프롬프트 관리에만 사용, 과도한 추상화 회피 |
| OpenAI 단일화 | 키 관리·청구·SDK 통일 |
| Clerk 인증 | 소셜 로그인·세션 관리 즉시 적용, 개발 시간 절약 |
| Supabase 통합 | DB + Storage를 하나의 서비스로 관리, 초기 셋업 간소화 |


---

*마지막 업데이트: 2025-04-09*
*소스: `.agent/init/introduction.md`, `.agent/init/architecture.md`*

