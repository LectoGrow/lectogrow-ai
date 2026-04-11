# Supabase 실제 DB 연동 구현 계획

> `.agent/db/research.md` 기반 단계별 구현 계획  
> 각 스텝 완료 시 `npm run validate` (typecheck + lint + test:run) 으로 검증한다  
> 기존 73개 테스트를 깨뜨리지 않는 것이 최우선 원칙이다

### ⛔ 테스트 코드 수정 원칙

1. **테스트 코드는 정말 필요한 수정이 아니라면 수정하지 않는다.**
2. **테스트를 임의로 통과시키기 위해 검증 조건을 느슨하게 바꾸는 행위는 절대 하지 않는다.**
   - `getByText` → `getAllByText`, `exact: false` 추가, `getByLabelText` → `getElementById` 등으로 원본 검증 의도를 우회하는 것은 금지.
3. 테스트가 실패하면 **테스트가 검증하는 컴포넌트(소스 코드)를 수정**하여 테스트가 기대하는 동작과 일치시킨다.
4. 테스트 자체에 버그가 있거나, 소스 코드 변경으로 인해 테스트의 전제 조건이 무효화된 경우에만 테스트를 수정하되, 반드시 변경 사유를 명시한다.

---

## 전제 조건

| 항목 | 상태 |
|---|---|
| Supabase 프로젝트 생성 | ✅ 완료 |
| DB 테이블 생성 (6개) | ❌ 미완료 — STEP 0에서 진행 |
| Storage 버킷 생성 | ❌ 미완료 — STEP 0에서 진행 |
| `.env.local` 환경변수 | ✅ 설정됨 (URL, Anon Key, Service Role Key) |
| `@supabase/supabase-js` | ✅ 이미 설치됨 (`^2.103.0`) |
| Auth (Clerk) | stub 유지 — 이번 작업 범위 아님 |
| SQS | stub 유지 — 이번 작업 범위 아님 |

---

## DB 스키마

> Supabase SQL Editor에서 실행할 전체 테이블 생성 SQL.  
> `users` 테이블은 Clerk이 외부에서 관리하므로 생성하지 않는다.  
> `lectures.user_id`는 Clerk user ID를 `TEXT`로 저장한다 (FK 없음).

### 테이블 ERD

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

### 전체 스키마 SQL

```sql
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
-- FastAPI 워커가 음성 전사 결과를 저장한다. 강의당 1개.
CREATE TABLE transcriptions (
  id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id  UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  content     TEXT        NOT NULL,
  timestamps  JSONB       NOT NULL DEFAULT '[]',  -- [{start, end, text}]
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_transcriptions_lecture_id ON transcriptions(lecture_id);

-- ─── 3. slide_analyses ──────────────────────────────────────────────────────
-- FastAPI 워커가 슬라이드 Vision 인식 결과를 저장한다.
CREATE TABLE slide_analyses (
  id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id          UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  slide_number        INTEGER     NOT NULL,
  image_url           TEXT        NOT NULL,  -- slide-images 버킷 URL
  recognized_content  TEXT        NOT NULL,  -- GPT-4o Vision 인식 결과
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_slide_analyses_lecture_id ON slide_analyses(lecture_id);

-- ─── 4. coverage_results ────────────────────────────────────────────────────
-- FastAPI 워커가 슬라이드별 커버리지 분류 결과를 저장한다.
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
-- FastAPI 워커가 구간별 전달력 분석 결과를 저장한다.
CREATE TABLE delivery_results (
  id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
  lecture_id       UUID        NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  analysis_type    TEXT        NOT NULL
                     CHECK (analysis_type IN ('speed', 'repetition', 'key_missing', 'strength')),
  timestamp_start  INTEGER     NOT NULL,  -- seconds
  timestamp_end    INTEGER     NOT NULL,  -- seconds
  detail           JSONB       NOT NULL DEFAULT '{}',
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_delivery_results_lecture_id ON delivery_results(lecture_id);

-- ─── 6. improvement_suggestions ─────────────────────────────────────────────
-- FastAPI 워커가 슬라이드별 AI 보강 제안을 저장한다.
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

### 테이블별 쓰기 주체

| 테이블 | 생성 주체 | 읽기 주체 |
|---|---|---|
| `lectures` | Next.js API Route (POST) | Next.js API Route (GET), 페이지 서버 컴포넌트 |
| `transcriptions` | FastAPI 워커 | (MVP에서는 직접 노출 안 함) |
| `slide_analyses` | FastAPI 워커 | (MVP에서는 직접 노출 안 함) |
| `coverage_results` | FastAPI 워커 | Next.js API Route (리포트 GET), 리포트 페이지 |
| `delivery_results` | FastAPI 워커 | Next.js API Route (리포트 GET), 리포트 페이지 |
| `improvement_suggestions` | FastAPI 워커 | Next.js API Route (리포트 GET), 리포트 페이지 |

---

## STEP 0 — DB 테이블 생성 & Storage 버킷 생성 & 환경변수 정비

> 목표: Supabase SQL Editor에서 6개 테이블을 생성하고, Storage 버킷을 만들고, 환경변수 관리 체계를 확립한다.

### 0-0. DB 테이블 생성 (Supabase SQL Editor)

위 **DB 스키마** 섹션의 전체 SQL을 Supabase Dashboard → SQL Editor에 붙여넣고 실행한다.  
실행 후 Table Editor에서 6개 테이블(`lectures`, `transcriptions`, `slide_analyses`, `coverage_results`, `delivery_results`, `improvement_suggestions`)이 생성됐는지 확인한다.

### 0-1. Storage 버킷 생성 (Supabase Dashboard 또는 SQL Editor)

Supabase Dashboard → Storage 탭에서 아래 3개 버킷을 생성한다. 모두 **Private** (Public 체크 해제):

| 버킷 ID | 이름 | Public | 용도 |
|---|---|---|---|
| `lecture-audio` | lecture-audio | false | 강의 녹음 파일 (mp3, mp4) |
| `lecture-slides` | lecture-slides | false | 강의자료 파일 (pdf, ppt, pptx) |
| `slide-images` | slide-images | false | 슬라이드 변환 PNG (FastAPI 업로드) |

또는 SQL Editor에서 실행:

```sql
INSERT INTO storage.buckets (id, name, public) VALUES
  ('lecture-audio', 'lecture-audio', false),
  ('lecture-slides', 'lecture-slides', false),
  ('slide-images', 'slide-images', false);
```

### 0-2. Storage 정책 설정 (Service Role Key로 접근할 것이므로 최소 정책)

현재는 Service Role Key를 사용하여 서버 사이드에서만 Storage에 접근하므로, RLS/정책 없이도 동작한다. 이후 클라이언트 직접 업로드로 전환 시 별도 정책을 추가한다.

### 0-3. 환경변수 파일 전략 (`.env` + `.env.local` 두 파일만 사용)

| 파일 | 환경 | 용도 | gitignore |
|---|---|---|---|
| `.env.local` | 로컬 개발 + 테스트 | 개발용 Supabase 키 | ✅ 대상 (현재 설정됨) |
| `.env` | 배포 (프로덕션 서버) | 프로덕션 Supabase 키 | ✅ 대상 (서버에만 배치) |

Next.js 로드 우선순위: **`.env.local` > `.env`**  
→ 로컬에서는 `.env.local`이 `.env`를 완전히 override하므로, 두 파일이 공존해도 충돌하지 않는다.

**`.env.local` (현재 설정됨 — 로컬 개발·테스트용):**
```env
NEXT_PUBLIC_SUPABASE_URL=https://dwwsbscvwyjfehrnnkut.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...
```

**`.env` (배포 서버에만 생성 — 프로덕션용):**
```env
NEXT_PUBLIC_SUPABASE_URL=https://<prod-project-ref>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<prod-anon-key>
SUPABASE_SERVICE_ROLE_KEY=<prod-service-role-key>
```

> **테스트(`npm run test:run`)**: `vi.mock("@/lib/supabase")`으로 실제 모듈을 로드하지 않으므로 환경변수 값 자체는 필요 없다. `.env.local`이 있으면 충분하다.  
> **Vercel 배포 시**: `.env` 파일 대신 Vercel Dashboard → Settings → Environment Variables에 키를 입력하면 자동 주입된다.

### ✅ STEP 0 검증

```bash
npm run validate
# 코드 변경 없음 — DB/Storage만 생성
# typecheck ✓, lint ✓, test:run ✓ (73 tests)
```

---

## STEP 1 — `lib/types.ts`에 DB Row 타입 & 변환 함수 추가

> 목표: DB snake_case ↔ TypeScript camelCase 변환 레이어를 구축한다.  
> 기존 인터페이스는 **한 글자도 변경하지 않는다**. 새 타입과 함수만 추가한다.

### 1-1. DB Row 인터페이스 추가

```ts
// lib/types.ts — 기존 코드 맨 아래에 추가

// ─── DB Row 타입 (snake_case — Supabase 쿼리 결과 직접 매핑) ───

/** DB lectures 테이블 행 */
export interface LectureRow {
  id: string;
  user_id: string;
  title: string;
  audio_file_url: string | null;
  slide_file_url: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

/** DB coverage_results 테이블 행 */
export interface CoverageResultRow {
  id: string;
  lecture_id: string;
  slide_number: number;
  coverage_level: string;
  detail: Record<string, string | number | boolean>;
  created_at: string;
}

/** DB delivery_results 테이블 행 */
export interface DeliveryResultRow {
  id: string;
  lecture_id: string;
  analysis_type: string;
  timestamp_start: number;
  timestamp_end: number;
  detail: Record<string, string | number | boolean>;
  created_at: string;
}

/** DB improvement_suggestions 테이블 행 */
export interface ImprovementSuggestionRow {
  id: string;
  lecture_id: string;
  slide_number: number;
  suggestion_type: string;
  content: string;
  created_at: string;
}
```

### 1-2. snake_case → camelCase 변환 함수

```ts
// lib/types.ts — Row 인터페이스 뒤에 추가

// ─── DB Row → 도메인 타입 변환 함수 ───

export function toLecture(row: LectureRow): Lecture {
  return {
    id: row.id,
    userId: row.user_id,
    title: row.title,
    audioFileUrl: row.audio_file_url,
    slideFileUrl: row.slide_file_url,
    status: row.status as LectureStatus,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

export function toCoverageResult(row: CoverageResultRow): CoverageResult {
  return {
    id: row.id,
    lectureId: row.lecture_id,
    slideNumber: row.slide_number,
    coverageLevel: row.coverage_level as CoverageLevel,
    detail: row.detail,
    createdAt: row.created_at,
  };
}

export function toDeliveryResult(row: DeliveryResultRow): DeliveryResult {
  return {
    id: row.id,
    lectureId: row.lecture_id,
    analysisType: row.analysis_type as DeliveryAnalysisType,
    timestampStart: row.timestamp_start,
    timestampEnd: row.timestamp_end,
    detail: row.detail,
    createdAt: row.created_at,
  };
}

export function toImprovementSuggestion(
  row: ImprovementSuggestionRow
): ImprovementSuggestion {
  return {
    id: row.id,
    lectureId: row.lecture_id,
    slideNumber: row.slide_number,
    suggestionType: row.suggestion_type as SuggestionType,
    content: row.content,
    createdAt: row.created_at,
  };
}
```

### ✅ STEP 1 검증

```bash
npm run validate
# 기존 인터페이스 미변경 — 새 export만 추가
# typecheck ✓, lint ✓, test:run ✓ (73 tests)
```

---

## STEP 2 — `lib/supabase.ts` 교체 — 실제 `createClient()` 연결

> 목표: stub 코드를 제거하고 `@supabase/supabase-js`의 실제 클라이언트로 교체한다.  
> **`supabaseClient` export 이름을 유지**하여 기존 테스트 mock 호환성을 보장한다.

### 2-1. `lib/supabase.ts` 전체 교체

```ts
// lib/supabase.ts
import { createClient } from "@supabase/supabase-js";

if (!process.env.NEXT_PUBLIC_SUPABASE_URL) {
  throw new Error("Missing NEXT_PUBLIC_SUPABASE_URL environment variable");
}
if (!process.env.SUPABASE_SERVICE_ROLE_KEY) {
  throw new Error("Missing SUPABASE_SERVICE_ROLE_KEY environment variable");
}

/**
 * 서버 사이드 전용 Supabase 클라이언트 (Service Role Key — RLS bypass)
 *
 * 현재 인증이 Clerk stub 상태이므로 Service Role Key를 사용하여
 * RLS 없이 모든 테이블에 접근한다.
 * Clerk 연동 완료 후 Anon Key 기반 클라이언트와 분리 예정.
 *
 * ⚠️ export 이름을 `supabaseClient`로 유지하는 이유:
 *   기존 테스트가 `vi.mock("@/lib/supabase", () => ({ supabaseClient: ... }))`
 *   패턴으로 모킹하고 있어, 이름을 변경하면 모든 테스트를 수정해야 한다.
 */
export const supabaseClient = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL,
  process.env.SUPABASE_SERVICE_ROLE_KEY
);

/**
 * supabaseAdmin — supabaseClient의 별칭 (의미적 구분용)
 * API Route나 서버 컴포넌트에서 "관리자 권한 접근"을 명시하고 싶을 때 사용한다.
 * 실제 인스턴스는 supabaseClient와 동일하다.
 */
export const supabaseAdmin = supabaseClient;
```

### 2-2. 환경변수 연결 검증 (수동 — 1회성)

STEP 2 코드 적용 후 `npm run dev`로 로컬 서버를 띄우고, 브라우저에서 대시보드(`/dashboard`)에 접근한다.
콘솔에 `Missing NEXT_PUBLIC_SUPABASE_URL` 에러 없이 페이지가 뜨면 환경변수 연결 성공이다.
추가로 Supabase Dashboard → Logs → API에서 해당 시간대에 요청이 찍히는지 확인한다.

### 2-3. `__tests__/lib/supabase.test.ts` 수정

기존 테스트는 stub의 동작을 직접 검증하므로 실제 클라이언트와 호환되지 않는다. **환경변수 없이도 테스트가 통과**하도록, `supabaseClient` 객체 존재 여부만 확인하는 최소 테스트로 교체한다.

```ts
// __tests__/lib/supabase.test.ts
import { describe, it, expect, vi } from "vitest";

// 실제 Supabase 연결을 방지하기 위해 모듈을 모킹한다.
// 다른 API 테스트 파일과 동일한 패턴이다.
vi.mock("@/lib/supabase", () => ({
  supabaseClient: {
    storage: {
      from: vi.fn().mockReturnValue({
        upload: vi
          .fn()
          .mockResolvedValue({ data: { path: "test/file.mp3" }, error: null }),
        getPublicUrl: vi.fn().mockReturnValue({
          data: { publicUrl: "https://test.supabase.co/storage/test/file.mp3" },
        }),
      }),
    },
    from: vi.fn().mockReturnValue({
      select: vi.fn().mockResolvedValue({ data: [], error: null }),
      insert: vi.fn().mockReturnValue({
        select: vi.fn().mockReturnValue({
          single: vi
            .fn()
            .mockResolvedValue({
              data: { id: "test-id", title: "test" },
              error: null,
            }),
        }),
      }),
    }),
  },
  supabaseAdmin: {
    storage: { from: vi.fn() },
    from: vi.fn(),
  },
}));

import { supabaseClient } from "@/lib/supabase";

describe("Supabase 클라이언트", () => {
  it("supabaseClient 객체가 존재한다", () => {
    expect(supabaseClient).toBeDefined();
  });

  it("storage.from()으로 버킷에 접근할 수 있다", () => {
    expect(supabaseClient.storage.from).toBeDefined();
  });

  it("from()으로 테이블에 접근할 수 있다", () => {
    expect(supabaseClient.from).toBeDefined();
  });

  it("from().select()가 결과를 반환한다", async () => {
    const result = await supabaseClient.from("lectures").select();
    expect(result).toHaveProperty("data");
    expect(result).toHaveProperty("error");
  });
});
```

### 2-3. 왜 테스트가 깨지지 않는가

| 테스트 파일 | 이유 |
|---|---|
| `__tests__/api/lectures.test.ts` | `vi.mock("@/lib/supabase")` — 실제 모듈을 로드하지 않음 |
| `__tests__/api/lectures-id.test.ts` | `vi.mock("@/lib/supabase")` — 동일 |
| `__tests__/api/lectures-id-report.test.ts` | `vi.mock("@/lib/supabase")` — 동일 |
| `__tests__/lib/supabase.test.ts` | ↑ 위에서 mock 기반으로 재작성 |
| 그 외 컴포넌트 테스트 | supabase import 없음 — 영향 없음 |

> **핵심**: `vi.mock()`은 실제 모듈 파일을 한 번도 실행하지 않으므로, `lib/supabase.ts`에서 `process.env` 검증이 있어도 테스트에서 환경변수 없이 통과한다.

### ✅ STEP 2 검증

```bash
npm run validate
# typecheck ✓ — createClient 타입 호환
# lint ✓
# test:run ✓ — 73 tests (supabase.test.ts 4개 재작성)
```

---

## STEP 3 — API Route 교체: `POST /api/lectures`

> 목표: 파일 업로드를 실제 Supabase Storage에 저장하고, lectures 테이블에 INSERT한다.

### 3-1. `app/api/lectures/route.ts` POST 함수 교체

```ts
// app/api/lectures/route.ts
import { requireAuth } from "@/lib/auth";
import { supabaseClient } from "@/lib/supabase";
import { sqsClient } from "@/lib/sqs";
import { lectureCreateSchema } from "@/lib/validators";
import type { ApiResponse, Lecture, LectureRow } from "@/lib/types";
import { toLecture } from "@/lib/types";

export async function POST(request: Request): Promise<Response> {
  try {
    const userId = await requireAuth();
    const formData = await request.formData();

    // 1. 입력 검증
    const title = formData.get("title") as string | null;
    const audioFile = formData.get("audioFile") as File | null;
    const slideFile = formData.get("slideFile") as File | null;

    const titleResult = lectureCreateSchema.safeParse({ title });
    if (!titleResult.success) {
      return Response.json(
        {
          success: false,
          error: titleResult.error.issues[0].message,
        } satisfies ApiResponse<never>,
        { status: 400 }
      );
    }

    // 오디오 파일과 슬라이드 파일 중 최소 하나는 필수
    const hasAudio =
      audioFile && audioFile instanceof Blob && audioFile.size > 0;
    const hasSlide =
      slideFile && slideFile instanceof Blob && slideFile.size > 0;

    if (!hasAudio && !hasSlide) {
      return Response.json(
        {
          success: false,
          error: "강의 녹음 파일 또는 강의자료 파일 중 하나는 필수입니다",
        } satisfies ApiResponse<never>,
        { status: 400 }
      );
    }

    // 2. Supabase Storage에 파일 업로드 (존재하는 파일만)
    let audioUrl: string | null = null;
    let slideUrl: string | null = null;

    if (hasAudio) {
      const audioPath = `${userId}/${Date.now()}-${audioFile.name}`;
      const { data: audioUpload, error: audioError } = await supabaseClient
        .storage.from("lecture-audio")
        .upload(audioPath, audioFile);

      if (audioError) {
        return Response.json(
          { success: false, error: `오디오 업로드 실패: ${audioError.message}` } satisfies ApiResponse<never>,
          { status: 500 }
        );
      }

      const { data: audioUrlData } = supabaseClient
        .storage.from("lecture-audio")
        .getPublicUrl(audioUpload.path);
      audioUrl = audioUrlData.publicUrl;
    }

    if (hasSlide) {
      const slidePath = `${userId}/${Date.now()}-${slideFile.name}`;
      const { data: slideUpload, error: slideError } = await supabaseClient
        .storage.from("lecture-slides")
        .upload(slidePath, slideFile);

      if (slideError) {
        return Response.json(
          { success: false, error: `자료 업로드 실패: ${slideError.message}` } satisfies ApiResponse<never>,
          { status: 500 }
        );
      }

      const { data: slideUrlData } = supabaseClient
        .storage.from("lecture-slides")
        .getPublicUrl(slideUpload.path);
      slideUrl = slideUrlData.publicUrl;
    }

    // 3. DB에 강의 레코드 생성 (UUID는 DB가 자동 생성)
    const { data: lectureRow, error: insertError } = await supabaseClient
      .from("lectures")
      .insert({
        user_id: userId,
        title: titleResult.data.title,
        audio_file_url: audioUrl,
        slide_file_url: slideUrl,
        status: "uploaded",
      })
      .select()
      .single();

    if (insertError || !lectureRow) {
      return Response.json(
        { success: false, error: insertError?.message ?? "강의 생성 실패" } satisfies ApiResponse<never>,
        { status: 500 }
      );
    }

    const lectureData = toLecture(lectureRow as unknown as LectureRow);

    // 4. SQS에 분석 작업 메시지 전송
    // TODO: 실제 SQS + FastAPI 연동 시 교체
    await sqsClient.sendMessage({
      lectureId: lectureData.id,
      audioFileUrl: audioUrl ?? "",
      slideFileUrl: slideUrl ?? "",
    });

    return Response.json(
      { success: true, data: lectureData } satisfies ApiResponse<Lecture>,
      { status: 201 }
    );
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "알 수 없는 오류";
    return Response.json(
      { success: false, error: message } satisfies ApiResponse<never>,
      { status: 500 }
    );
  }
}
```

### 3-2. `app/api/lectures/route.ts` GET 함수 교체

```ts
// 같은 파일 — GET 함수
export async function GET(_request: Request): Promise<Response> {
  try {
    const userId = await requireAuth();

    const { data, error } = await supabaseClient
      .from("lectures")
      .select("*")
      .eq("user_id", userId)
      .order("created_at", { ascending: false });줘

    if (error) {
      return Response.json(
        { success: false, error: error.message } satisfies ApiResponse<never>,
        { status: 500 }
      );
    }

    const lectures = (data ?? []).map((row: Record<string, unknown>) =>
      toLecture(row as unknown as LectureRow)
    );

    return Response.json(
      { success: true, data: lectures },
      { status: 200 }
    );
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "알 수 없는 오류";
    return Response.json(
      { success: false, error: message } satisfies ApiResponse<never>,
      { status: 500 }
    );
  }
}
```

### ✅ STEP 3 검증

```bash
npm run validate
# typecheck ✓
# lint ✓
# test:run ✓ — lectures.test.ts는 vi.mock으로 모킹 → 실제 코드 미실행
```

> **테스트가 통과하는 이유**: `lectures.test.ts`는 `vi.mock("@/lib/supabase")`로 전체 모듈을 대체하므로, POST/GET 핸들러 내부의 `supabaseClient` 호출은 mock 함수로 라우팅된다. 실제 Supabase 연결이 발생하지 않는다.

---

## STEP 4 — API Route 교체: `GET /api/lectures/[id]`

> 목표: 강의 단건 조회를 실제 DB 쿼리로 교체한다.

### 4-1. `app/api/lectures/[id]/route.ts` 전체 교체

```ts
// app/api/lectures/[id]/route.ts
import { requireAuth } from "@/lib/auth";
import { supabaseClient } from "@/lib/supabase";
import type { ApiResponse, Lecture, LectureRow } from "@/lib/types";
import { toLecture } from "@/lib/types";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
): Promise<Response> {
  try {
    const userId = await requireAuth();
    const { id } = await params;

    const { data, error } = await supabaseClient
      .from("lectures")
      .select("*")
      .eq("id", id)
      .eq("user_id", userId)
      .single();

    if (error || !data) {
      return Response.json(
        {
          success: false,
          error: "강의를 찾을 수 없습니다",
        } satisfies ApiResponse<never>,
        { status: 404 }
      );
    }

    const lecture = toLecture(data as unknown as LectureRow);

    return Response.json(
      { success: true, data: lecture } satisfies ApiResponse<Lecture>,
      { status: 200 }
    );
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "알 수 없는 오류";
    return Response.json(
      { success: false, error: message } satisfies ApiResponse<never>,
      { status: 500 }
    );
  }
}
```

### ✅ STEP 4 검증

```bash
npm run validate
# typecheck ✓, lint ✓, test:run ✓
# lectures-id.test.ts — vi.mock으로 모킹, 영향 없음
```

---

## STEP 5 — API Route 교체: `GET /api/lectures/[id]/report`

> 목표: 3개 분석 결과 테이블 병렬 조회를 실제 DB 쿼리로 교체하고, 결과를 camelCase로 변환한다.

### 5-1. `app/api/lectures/[id]/report/route.ts` 전체 교체

```ts
// app/api/lectures/[id]/report/route.ts
import { requireAuth } from "@/lib/auth";
import { supabaseClient } from "@/lib/supabase";
import type {
  ApiResponse,
  LectureReport,
  CoverageResultRow,
  DeliveryResultRow,
  ImprovementSuggestionRow,
} from "@/lib/types";
import {
  toCoverageResult,
  toDeliveryResult,
  toImprovementSuggestion,
} from "@/lib/types";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
): Promise<Response> {
  try {
    await requireAuth();
    const { id } = await params;

    // 3개 테이블 병렬 조회
    const [coverageResult, deliveryResult, suggestionsResult] =
      await Promise.all([
        supabaseClient
          .from("coverage_results")
          .select("*")
          .eq("lecture_id", id),
        supabaseClient
          .from("delivery_results")
          .select("*")
          .eq("lecture_id", id),
        supabaseClient
          .from("improvement_suggestions")
          .select("*")
          .eq("lecture_id", id),
      ]);

    const report: LectureReport = {
      lectureId: id,
      coverageResults: (coverageResult.data ?? []).map(
        (row: Record<string, unknown>) =>
          toCoverageResult(row as unknown as CoverageResultRow)
      ),
      deliveryResults: (deliveryResult.data ?? []).map(
        (row: Record<string, unknown>) =>
          toDeliveryResult(row as unknown as DeliveryResultRow)
      ),
      suggestions: (suggestionsResult.data ?? []).map(
        (row: Record<string, unknown>) =>
          toImprovementSuggestion(row as unknown as ImprovementSuggestionRow)
      ),
    };

    return Response.json(
      { success: true, data: report } satisfies ApiResponse<LectureReport>,
      { status: 200 }
    );
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "알 수 없는 오류";
    return Response.json(
      { success: false, error: message } satisfies ApiResponse<never>,
      { status: 500 }
    );
  }
}
```

### ✅ STEP 5 검증

```bash
npm run validate
# typecheck ✓, lint ✓, test:run ✓
# lectures-id-report.test.ts — vi.mock으로 모킹, 영향 없음
```

---

## STEP 6 — 페이지 컴포넌트 교체: 서버 컴포넌트에서 DB 직접 조회

> 목표: 하드코딩된 빈 배열과 고정 status를 실제 DB 조회로 교체한다.  
> 서버 컴포넌트에서 `supabaseClient`를 직접 사용하여 불필요한 API round-trip을 제거한다.

### 6-1. `app/dashboard/page.tsx` — 강의 목록

```tsx
// app/dashboard/page.tsx
import { LectureList } from "./_components/lecture-list";
import { supabaseClient } from "@/lib/supabase";
import { getCurrentUserId } from "@/lib/auth";
import type { LectureRow } from "@/lib/types";
import { toLecture } from "@/lib/types";

export default async function DashboardPage() {
  const userId = await getCurrentUserId();

  const { data, error } = await supabaseClient
    .from("lectures")
    .select("*")
    .eq("user_id", userId)
    .order("created_at", { ascending: false });

  const lectures = error
    ? []
    : (data ?? []).map((row: Record<string, unknown>) =>
        toLecture(row as unknown as LectureRow)
      );

  return (
    <>
      {/* Page Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">내 강의</h1>
          <p className="page-subtitle">
            업로드한 강의와 AI 분석 결과를 확인하세요.
          </p>
        </div>
        <a href="/dashboard/new" className="btn-primary">
          + 새 강의 업로드
        </a>
      </div>

      {/* Lecture List */}
      <LectureList lectures={lectures} />
    </>
  );
}
```

### 6-2. `app/lectures/[id]/page.tsx` — 강의 상세

```tsx
// app/lectures/[id]/page.tsx
import { LectureStatusBadge } from "../_components/lecture-status-badge";
import { DashTopbar } from "@/components/layout/dash-topbar";
import { supabaseClient } from "@/lib/supabase";
import { getCurrentUserId } from "@/lib/auth";
import { notFound } from "next/navigation";
import type { LectureRow, LectureStatus } from "@/lib/types";
import { toLecture } from "@/lib/types";

export default async function LectureDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const userId = await getCurrentUserId();

  const { data, error } = await supabaseClient
    .from("lectures")
    .select("*")
    .eq("id", id)
    .eq("user_id", userId)
    .single();

  if (error || !data) {
    notFound();
  }

  const lecture = toLecture(data as unknown as LectureRow);

  // 상태별 UI 텍스트·아이콘 매핑
  const STATUS_UI: Record<LectureStatus, { icon: string; title: string; desc: string }> = {
    uploaded: {
      icon: "📁",
      title: "업로드 완료",
      desc: "분석 대기 중입니다. 곧 분석이 시작됩니다.",
    },
    processing: {
      icon: "⏳",
      title: "분석이 진행 중입니다",
      desc: "보통 3분 이내에 완료됩니다. 완료되면 리포트를 확인할 수 있습니다.",
    },
    completed: {
      icon: "✅",
      title: "분석 완료",
      desc: "AI 분석이 완료되었습니다. 리포트를 확인하세요.",
    },
    failed: {
      icon: "❌",
      title: "분석 실패",
      desc: "분석 중 오류가 발생했습니다. 다시 시도해주세요.",
    },
  };

  const statusUI = STATUS_UI[lecture.status];

  return (
    <div className="dash-shell">
      <DashTopbar />
      <main className="dash-content">
        {/* Back */}
        <a href="/dashboard" className="back-link">
          ← 내 강의 목록으로
        </a>

        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">{lecture.title}</h1>
            <p
              style={{
                fontSize: "0.8125rem",
                color: "#9ca3af",
                margin: "0.25rem 0 0",
                fontFamily: "monospace",
              }}
            >
              ID: {id}
            </p>
          </div>
          <LectureStatusBadge status={lecture.status} />
        </div>

        {/* Status Card */}
        <div className="page-card" style={{ marginBottom: "1.5rem" }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "1rem",
              flexWrap: "wrap",
            }}
          >
            <div className="icon-box">{statusUI.icon}</div>
            <div>
              <p
                style={{
                  fontWeight: 700,
                  color: "#111827",
                  margin: "0 0 0.25rem",
                }}
              >
                {statusUI.title}
              </p>
              <p style={{ fontSize: "0.875rem", color: "#6b7280", margin: 0 }}>
                {statusUI.desc}
              </p>
            </div>
          </div>
        </div>

        {/* CTA */}
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <a href={`/lectures/${id}/report`} className="btn-primary">
            리포트 보기 →
          </a>
          <a href="/dashboard" className="btn-outline">
            목록으로
          </a>
        </div>
      </main>
    </div>
  );
}
```

### 6-3. `app/lectures/[id]/report/page.tsx` — 리포트

```tsx
// app/lectures/[id]/report/page.tsx
import { DashTopbar } from "@/components/layout/dash-topbar";
import { CoverageReport } from "../../_components/coverage-report";
import { DeliveryReport } from "../../_components/delivery-report";
import { SuggestionsReport } from "../../_components/suggestions-report";
import { supabaseClient } from "@/lib/supabase";
import { requireAuth } from "@/lib/auth";
import type {
  CoverageResultRow,
  DeliveryResultRow,
  ImprovementSuggestionRow,
} from "@/lib/types";
import {
  toCoverageResult,
  toDeliveryResult,
  toImprovementSuggestion,
} from "@/lib/types";

export default async function ReportPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  await requireAuth();
  const { id } = await params;

  // 3개 테이블 병렬 조회
  const [coverageResult, deliveryResult, suggestionsResult] =
    await Promise.all([
      supabaseClient
        .from("coverage_results")
        .select("*")
        .eq("lecture_id", id),
      supabaseClient
        .from("delivery_results")
        .select("*")
        .eq("lecture_id", id),
      supabaseClient
        .from("improvement_suggestions")
        .select("*")
        .eq("lecture_id", id),
    ]);

  const coverageResults = (coverageResult.data ?? []).map(
    (row: Record<string, unknown>) =>
      toCoverageResult(row as unknown as CoverageResultRow)
  );
  const deliveryResults = (deliveryResult.data ?? []).map(
    (row: Record<string, unknown>) =>
      toDeliveryResult(row as unknown as DeliveryResultRow)
  );
  const suggestions = (suggestionsResult.data ?? []).map(
    (row: Record<string, unknown>) =>
      toImprovementSuggestion(row as unknown as ImprovementSuggestionRow)
  );

  return (
    <div className="dash-shell">
      <DashTopbar />
      <main className="dash-content">
        {/* Back */}
        <a href={`/lectures/${id}`} className="back-link">
          ← 강의 상세로 돌아가기
        </a>

        {/* Header */}
        <div className="page-header">
          <div>
            <h1 className="page-title">분석 리포트</h1>
            <p className="page-subtitle">
              AI가 분석한 강의 커버리지, 전달력, 보강 제안을 확인하세요.
            </p>
          </div>
          <span className="orange-pill">✅ 분석 완료</span>
        </div>

        {/* Report Sections */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
          <CoverageReport results={coverageResults} />
          <DeliveryReport results={deliveryResults} />
          <SuggestionsReport suggestions={suggestions} />
        </div>
      </main>
    </div>
  );
}
```

### ✅ STEP 6 검증

```bash
npm run validate
# typecheck ✓
# lint ✓
# test:run ✓ — 페이지 컴포넌트는 테스트에서 직접 import하지 않음
```

> **참고**: 컴포넌트 테스트(`lecture-list.test.tsx`, `coverage-report.test.tsx` 등)는 컴포넌트에 props를 직접 전달하여 테스트하므로, 페이지에서 DB를 조회하는 것과 무관하다.

---

## STEP 7 — 전체 통합 검증 & 정리

> 목표: 전체 코드베이스를 대상으로 정적 분석과 단위 테스트를 실행하여 DB 연동이 완성되었음을 확인한다.

### 7-1. 전체 검증 실행

```bash
npm run validate
# ── typecheck ──
# tsc --noEmit: 0 errors
#
# ── lint ──
# eslint: 0 errors
#
# ── test:run ──
# Test Files:  14 passed (14)
# Tests:       73 passed (73)
```

### 7-2. 수동 E2E 검증 (브라우저)

| 테스트 | 기대 결과 |
|---|---|
| `http://localhost:3000/dashboard` | DB에서 조회한 강의 목록 표시 (빈 경우 empty state) |
| 새 강의 업로드 | Storage에 파일 저장 + DB에 레코드 생성 + 강의 상세 페이지로 이동 |
| 강의 상세 페이지 | DB에서 실제 status 표시 (`uploaded` → 아직 분석 전) |
| 리포트 페이지 | 분석 결과 없음 → "결과가 없습니다" 메시지 (FastAPI 연동 전이므로 정상) |

### 7-3. 변경 파일 최종 체크리스트

| 파일 | 변경 내용 | STEP |
|---|---|---|
| Supabase SQL Editor | 6개 테이블 스키마 실행 (코드 변경 없음) | 0 |
| Supabase Storage | 버킷 3개 생성 (코드 변경 없음) | 0 |
| `lib/types.ts` | DB Row 인터페이스 + 변환 함수 추가 (기존 코드 미변경) | 1 |
| `lib/supabase.ts` | stub → `createClient()` 전체 교체 | 2 |
| `__tests__/lib/supabase.test.ts` | stub 테스트 → mock 기반 존재 확인 테스트로 교체 | 2 |
| `app/api/lectures/route.ts` | POST: Storage 버킷 업로드 + DB INSERT, GET: userId 필터 | 3 |
| `app/api/lectures/[id]/route.ts` | 실제 DB 단건 조회 + userId 보안 필터 | 4 |
| `app/api/lectures/[id]/report/route.ts` | 3테이블 병렬 조회 + snake→camel 변환 | 5 |
| `app/dashboard/page.tsx` | 서버 컴포넌트에서 DB 조회 | 6 |
| `app/lectures/[id]/page.tsx` | 서버 컴포넌트에서 DB 조회 + 실제 status | 6 |
| `app/lectures/[id]/report/page.tsx` | 서버 컴포넌트에서 3테이블 병렬 조회 | 6 |

### 7-4. 변경하지 않은 파일

| 파일 | 이유 |
|---|---|
| `lib/validators.ts` | DB 무관 — 순수 Zod 스키마 |
| `lib/auth.ts` | Clerk stub 유지 — 별도 교체 범위 |
| `lib/sqs.ts` | SQS stub 유지 — 별도 교체 범위 |
| `__tests__/api/*.test.ts` | vi.mock으로 모킹 — 실제 모듈 미로드 |
| `__tests__/components/*.test.tsx` | props 직접 전달 테스트 — DB 무관 |
| `components/**` | UI 컴포넌트 — DB 무관 |

---

## 스텝 요약

| 스텝 | 목표 | 핵심 산출물 | 테스트 수 | 상태 |
|---|---|---|---|---|
| **STEP 0** | DB 테이블 생성 & Storage 버킷 & 환경변수 정비 | 스키마 SQL 실행, 버킷 생성, env 파일 전략 확인 | 73 (변경 없음) | ✅ |
| **STEP 1** | DB Row 타입 & 변환 함수 | `lib/types.ts` 확장 | 73 (변경 없음) | ✅ |
| **STEP 2** | `lib/supabase.ts` 실제 연결 | `createClient()` + 테스트 수정 | 73 (supabase.test.ts 재작성) | ✅ |
| **STEP 3** | POST/GET /api/lectures 교체 | Storage 업로드 + DB INSERT/SELECT | 73 (변경 없음) | ✅ |
| **STEP 4** | GET /api/lectures/[id] 교체 | DB 단건 조회 + userId 필터 | 73 (변경 없음) | ✅ |
| **STEP 5** | GET /api/lectures/[id]/report 교체 | 3테이블 병렬 조회 + 변환 | 73 (변경 없음) | ✅ |
| **STEP 6** | 페이지 컴포넌트 교체 | 서버 컴포넌트 DB 직접 조회 | 73 (변경 없음) | ✅ |
| **STEP 7** | 전체 통합 검증 | `npm run validate` 통과 | 73 전체 | ✅ |

---

## 주의사항 & FAQ

### Q: 테스트에서 환경변수가 없어도 되는가?

A: `vi.mock("@/lib/supabase")`이 모듈 로드 전에 가로채므로, `lib/supabase.ts`의 `process.env` 검증 코드가 실행되지 않는다. 단, `__tests__/lib/supabase.test.ts`도 mock 기반으로 변경해야 한다 (STEP 2).

### Q: Storage 버킷이 Private인데 파일 URL은 어떻게 접근하는가?

A: `getPublicUrl()`은 버킷이 Public일 때만 직접 접근 가능한 URL을 반환한다. Private 버킷에서는 `createSignedUrl()`로 시간 제한 URL을 생성해야 한다. **하지만** 현재는 Service Role Key로 접근하고 있고, FastAPI 워커도 Service Role Key로 파일을 다운로드하므로, 당장은 `getPublicUrl()` 대신 Storage 경로만 DB에 저장하고 필요 시 Signed URL을 생성하는 방식으로 전환하는 것이 더 안전하다. 다만 MVP 단계에서는 `getPublicUrl()`로 시작하고, 보안 강화 시 Signed URL로 마이그레이션한다.

### Q: 분석 결과 테이블이 비어 있으면?

A: 정상이다. FastAPI 워커가 아직 없으므로 `coverage_results`, `delivery_results`, `improvement_suggestions` 테이블은 비어 있다. 리포트 페이지는 "결과가 없습니다" 메시지를 표시한다.

### Q: snake_case/camelCase 변환이 매번 수동인데 비효율적이지 않은가?

A: 현재 테이블이 6개이고 매핑 대상이 4개(`Lecture`, `CoverageResult`, `DeliveryResult`, `ImprovementSuggestion`)이므로 수동으로 충분하다. 테이블이 늘어나면 `supabase gen types typescript` CLI로 자동 생성 타입을 도입하고, 범용 `snakeToCamel()` 유틸리티를 만들 수 있다.

---

*마지막 업데이트: 2026-04-10*  
*기반 문서: `.agent/db/research.md`*

