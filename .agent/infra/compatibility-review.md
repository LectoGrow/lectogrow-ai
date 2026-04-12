# Next.js ↔ FastAPI 연동 호환성 검토

> **비교 대상**
> - `lectogrow-web/.agent/infra/plan.md` (Next.js — SQS 발신 측)
> - `lectogrow-ai/.agent/infra/plan.md` (FastAPI — SQS 수신 측)
>
> 두 계획이 프로덕션에서 실제로 통신할 때 **불일치·누락·장애 가능 지점**을 식별한다.

---

## ✅ 일치 항목 (문제 없음)

| # | 항목 | Next.js (발신) | FastAPI (수신) | 상태 |
|---|------|---------------|---------------|:---:|
| 1 | SQS 메시지 필드명 | `lectureId`, `userId`, `audioFileKey`, `slideFileKey` | `body["lectureId"]`, `body["userId"]`, `body["audioFileKey"]`, `body["slideFileKey"]` | ✅ 일치 |
| 2 | Storage 버킷명 | `lecture-audio`, `lecture-slides` | `from_("lecture-audio")`, `from_("lecture-slides")` | ✅ 일치 |
| 3 | Storage 파일 경로 | `{userId}/{lectureId}/audio.mp4`, `{userId}/{lectureId}/original.{ext}` | `parsed["audio_file_key"].split("/")[-1]` → 파일명 추출 | ✅ 일치 |
| 4 | slide-images 버킷 | 읽기 안 함 (AI 서버 전용) | `from_("slide-images").upload(...)` 으로 업로드 | ✅ 역할 분리 OK |
| 5 | slide-images 경로 | `{user_id}/{lecture_id}/slide_001.png` (문서 명시) | `f"{user_id}/{lecture_id}/slide_{slide_number:03d}.png"` | ✅ 일치 |
| 6 | DB 테이블명 | `lectures`, `coverage_results`, `delivery_results`, `improvement_suggestions` | 동일 테이블에 INSERT | ✅ 일치 |
| 7 | lectures.status 값 | `"uploaded"` → (FastAPI) → `"processing"` / `"completed"` / `"failed"` | `_update_status(lecture_id, "processing"/"completed"/"failed")` | ✅ 일치 |
| 8 | 인증 분리 | Clerk 인증은 Next.js에서만 수행 | FastAPI에 인증 코드 없음 | ✅ 일치 |
| 9 | HTTP 통신 없음 | Next.js → SQS만 전송, FastAPI에 HTTP 호출 안 함 | FastAPI에 API 엔드포인트 없음 (health만) | ✅ 일치 |
| 10 | private Storage | key 기반 참조, getPublicUrl 미사용 | `storage.from_(bucket).download(key)` | ✅ 일치 |

---

## ⚠️ 잠재적 불일치 / 주의 사항

### 1. `pipeline.run()`에 `user_id` 파라미터 미존재 (🔴 반드시 수정 필요)

| | 현재 상태 | 필요 상태 |
|---|---|---|
| **현재 `pipeline.run()` 시그니처** | `run(audio_bytes, audio_file_name, slide_bytes, slide_file_name, lecture_id)` | `run(..., lecture_id, user_id)` 추가 필요 |
| **FastAPI plan의 `sqs_worker.py`** | `pipeline.run(..., lecture_id=lecture_id, user_id=user_id)` 호출 | — |
| **FastAPI plan의 `_save_results()`** | `image_key = f"{user_id}/{lecture_id}/slide_{slide_number:03d}.png"` — `user_id` 필요 | — |

**문제**: 현재 `AnalysisPipeline.run()`은 `user_id` 파라미터를 받지 않는다. FastAPI plan에서는 `user_id`를 `run()`에 전달하고, `_save_results()`에서 slide-images 업로드 경로 생성에 사용한다.

**해결**: FastAPI infra plan 구현 시 `pipeline.run()`과 `_save_results()`에 `user_id` 파라미터를 추가해야 한다.

---

### 2. `lectures.id` 타입: UUID vs String (🟡 확인 필요)

| | Next.js | FastAPI |
|---|---|---|
| **DB 스키마** | `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` | 동일 |
| **lecture_id 생성** | DB가 자동 생성 (`gen_random_uuid()`) → INSERT 후 `.select().single()`로 획득 | SQS 메시지에서 수신 (Next.js가 생성한 UUID) |
| **SQS 메시지** | `lectureId: string` (UUID 문자열) | `parsed["lecture_id"]` → 문자열로 사용 |
| **DB 쿼리** | `.eq("id", id)` | `.eq("id", lecture_id)` |

**상태**: 양쪽 모두 UUID를 문자열로 취급하므로 **문제 없음**. 단, Supabase Python 클라이언트에서 UUID 컬럼에 문자열을 넘겨도 자동 변환되는지 확인 필요 (일반적으로 문제 없음).

---

### 3. `audio_file_url` 컬럼에 key 저장 — 의미적 불일치 (🟢 영향 없음)

| | 값 | 컬럼명 |
|---|---|---|
| **Next.js** | `"user-001/lecture-001/audio.mp4"` (Storage key) | `audio_file_url` |
| **FastAPI** | DB에서 읽지 않음 — SQS 메시지의 `audioFileKey`를 사용 | — |

**상태**: DB 컬럼명은 `audio_file_url`이지만 실제 저장 값은 Storage key이다. 양쪽 모두 이를 인지하고 있으며, FastAPI는 SQS 메시지의 key를 사용하므로 **DB의 값을 직접 읽지 않는다**. 문제 없음.

---

### 4. `slide_analyses.image_url` 컬럼에 key 저장 (🟢 영향 없음)

| | FastAPI (쓰기) | Next.js (읽기) |
|---|---|---|
| **저장 형태** | `f"{user_id}/{lecture_id}/slide_{slide_number:03d}.png"` (Storage key) | DB에서 읽어 `storage.from("slide-images").download(key)` 또는 `createSignedUrl(key)` |

**상태**: 양쪽 모두 private 버킷의 key로 처리하므로 **문제 없음**. Next.js에서 이미지를 클라이언트에 보여줄 때 Signed URL을 생성해야 하는데, 이는 Next.js 측 구현 사항이다.

---

### 5. SQS 메시지의 `audioFileKey`가 빈 문자열일 수 있음 (🟡 방어 코드 필요)

| | Next.js (발신) | FastAPI (수신) |
|---|---|---|
| **코드** | `audioFileKey: audioKey ?? ""` | `db.storage.from_("lecture-audio").download(parsed["audio_file_key"])` |

**문제**: Next.js에서 오디오 파일이 없으면 `audioFileKey`가 `""`(빈 문자열)로 전송된다. FastAPI에서 빈 문자열로 `download("")`를 호출하면 에러가 발생한다.

**해결**: FastAPI `sqs_worker.py`에서 빈 key에 대한 방어 코드 추가:
```python
if parsed["audio_file_key"]:
    audio_bytes = db.storage.from_("lecture-audio").download(parsed["audio_file_key"])
else:
    raise ValueError("audio_file_key가 비어 있습니다")
```

> 단, 현재 LectoGrow MVP에서는 오디오 + 슬라이드 **모두 필수**이므로 실제로 빈 값이 올 가능성은 낮다.

---

### 6. Supabase 클라이언트 키 종류 (🟡 확인 필요)

| | Next.js | FastAPI |
|---|---|---|
| **사용 키** | `SUPABASE_SERVICE_ROLE_KEY` (Service Role) | `SUPABASE_KEY` (어떤 키?) |
| **환경변수명** | `SUPABASE_SERVICE_ROLE_KEY` | `SUPABASE_KEY` |

**잠재 문제**: FastAPI의 `SUPABASE_KEY`가 anon key인 경우, private 버킷에서 파일 다운로드가 **RLS에 의해 차단**될 수 있다.

**해결**: FastAPI의 `.env`에 **Service Role Key**를 설정해야 한다. 변수명이 다르지만 (`SUPABASE_KEY` vs `SUPABASE_SERVICE_ROLE_KEY`), 값은 동일한 Service Role Key여야 한다.

---

### 7. `lectures` 테이블 상태 전이 순서 (🟡 타이밍 주의)

```
Next.js: INSERT → status="uploaded" → SQS 전송
             ↓
FastAPI: SQS 수신 → status="processing" → 파이프라인 실행 → status="completed"/"failed"
```

| 시나리오 | 위험 |
|---|---|
| Next.js가 status="uploaded"로 INSERT하기 전에 SQS 메시지가 도착 | ❌ 불가능 — Next.js가 INSERT 후 SQS 전송 |
| FastAPI가 존재하지 않는 lecture_id에 대해 UPDATE 시도 | ❌ 거의 불가능 — Next.js가 INSERT를 먼저 수행 |
| Next.js에서 상태 폴링(5초) 중 FastAPI가 아직 processing | ⚠️ 정상 동작 — processing이 표시됨 |

**상태**: 문제 없음. Next.js는 INSERT → SQS 순서를 보장한다.

---

### 8. FastAPI `_update_status()`가 `processing`을 두 번 설정할 수 있음 (🟢 무해)

| 호출 지점 | 설정 값 |
|---|---|
| ~~기존 `lectures.py` analyze 엔드포인트~~ | ~~`processing` → 삭제 예정~~ |
| `pipeline.run()` 내부 `_update_status()` | `processing` |

**상태**: HTTP 엔드포인트가 삭제되므로 `processing`은 `pipeline.run()` 내부에서만 설정된다. **문제 없음**.

---

### 9. 오디오 파일 확장자 가정 (🟡 경미한 불일치)

| | Next.js | FastAPI |
|---|---|---|
| **고정 파일명** | `audio.mp4` (항상 `.mp4`) | `audio_file_name = key.split("/")[-1]` → `"audio.mp4"` |
| **Transcription 서비스** | — | `file_name` 매개변수로 전달 → OpenAI Whisper API |

**잠재 문제**: Next.js `buildAudioKey()`는 항상 `audio.mp4`로 고정하는데, 실제 업로드 파일이 `.mp3`일 수 있다. Supabase Storage는 Content-Type 기반이므로 파일 확장자 불일치는 저장/다운로드에 영향 없으나, OpenAI Whisper API가 파일명의 확장자를 참조하는 경우 문제가 될 수 있다.

**해결**: 
- Next.js에서 원본 확장자를 유지하도록 `buildAudioKey(userId, lectureId, originalFileName)` 변경, 또는
- FastAPI에서 파일 바이트의 매직 바이트로 실제 형식을 판별

> 현재 MVP에서는 mp4 업로드만 예상되므로 **당장 문제되지 않음**.

---

## 🔴 반드시 해결해야 할 항목 (1건)

| # | 문제 | 위치 | 해결 방법 |
|---|------|------|----------|
| 1 | `pipeline.run()`에 `user_id` 파라미터 없음 | `app/services/pipeline.py` | `run()`과 `_save_results()`에 `user_id: str` 매개변수 추가 |

---

## 🟡 권장 조치 항목 (3건)

| # | 항목 | 위치 | 해결 방법 |
|---|------|------|----------|
| 1 | 빈 `audioFileKey`/`slideFileKey` 방어 | `sqs_worker.py` | 빈 문자열 체크 후 에러 발생 또는 스킵 |
| 2 | `SUPABASE_KEY`에 Service Role Key 사용 확인 | FastAPI `.env` | 문서에 명시 (현재 setting.md에 이미 기재) |
| 3 | 오디오 확장자 고정 (`audio.mp4`) 확인 | Next.js `lib/storage.ts` | MVP에서는 mp4만 지원한다고 명시, 추후 확장자 보존 로직 추가 |

---

## 🟢 영향 없는 차이 (참고용)

| # | 항목 | 설명 |
|---|------|------|
| 1 | 환경변수명 차이 | Next.js: `SUPABASE_SERVICE_ROLE_KEY` / FastAPI: `SUPABASE_KEY` — 값만 같으면 OK |
| 2 | DB 컬럼명 `audio_file_url` | 실제 저장 값은 key — 양쪽 모두 인지함 |
| 3 | `slide_analyses.image_url` | FastAPI가 쓰고 Next.js가 읽음 — key 형태 합의됨 |

---

## 데이터 흐름 정합성 요약

```
┌──────────────────────────────────────────────────────────────────────┐
│ Next.js (lectogrow-web)                                              │
│                                                                      │
│  1. Clerk auth() → userId 추출                               ✅      │
│  2. lectures INSERT (status="uploaded")                      ✅      │
│  3. Storage upload: lecture-audio/{userId}/{lectureId}/audio.mp4 ✅  │
│  4. Storage upload: lecture-slides/{userId}/{lectureId}/original.pdf ✅│
│  5. lectures UPDATE (audio_file_url=key, slide_file_url=key) ✅      │
│  6. SQS sendMessage({lectureId, userId, audioFileKey, slideFileKey}) ✅│
└──────────────────────────┬───────────────────────────────────────────┘
                           │ SQS 큐
┌──────────────────────────▼───────────────────────────────────────────┐
│ FastAPI (lectogrow-ai)                                               │
│                                                                      │
│  7. SQS 수신 → parse_sqs_message() → snake_case 변환         ✅      │
│  8. storage.download(audio_file_key) → audio_bytes            ✅      │
│  9. storage.download(slide_file_key) → slide_bytes            ✅      │
│ 10. pipeline.run(audio, slide, lecture_id, user_id)           🔴      │
│     └── user_id 파라미터 추가 필요                                    │
│ 11. _save_results() → slide-images 업로드                            │
│     └── {user_id}/{lecture_id}/slide_001.png                  ✅      │
│ 12. DB INSERT (transcriptions, slide_analyses, coverage_results, ..) ✅│
│ 13. lectures UPDATE (status="completed"/"failed")             ✅      │
└──────────────────────────┬───────────────────────────────────────────┘
                           │ Supabase DB
┌──────────────────────────▼───────────────────────────────────────────┐
│ Next.js (lectogrow-web) — 읽기                                       │
│                                                                      │
│ 14. StatusPoller (5초 폴링) → 페이지 reload                  ✅      │
│ 15. lectures.status 읽기 → completed 시 리포트 표시           ✅      │
│ 16. coverage_results, delivery_results, improvement_suggestions 읽기 ✅│
└──────────────────────────────────────────────────────────────────────┘
```

---

## 결론

**두 계획은 거의 완벽하게 정합**되어 있다. 유일한 **필수 수정 사항**은:

> `pipeline.run()`에 `user_id` 파라미터를 추가하는 것

이것은 FastAPI infra plan의 STEP 1 (slide-images 업로드) 구현 시 자연스럽게 해결된다. plan.md에 이미 `run()`에 `user_id`를 전달하는 코드가 명시되어 있으므로, **plan대로 구현하면 문제 없다**.

---

*마지막 업데이트: 2026-04-12*
*비교 대상: `lectogrow-web/.agent/infra/plan.md`, `lectogrow-ai/.agent/infra/plan.md`*

