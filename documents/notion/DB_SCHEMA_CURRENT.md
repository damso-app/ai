# 살아있는 회고록 AI DB 테이블 구조

## 1. 문서 목적

AI API 응답을 저장하기 위한 DB 테이블 구조를 정리한다.

대상 테이블:

- `answers`
- `video_clips`
- `ai_jobs`

작업 범위:

- 이 문서는 `/ai` 기능 출력값 저장 관점의 테이블 구조만 다룬다.
- 실제 migration SQL, ORM 모델, 백엔드 저장 로직은 비범위다.
- `/backend`, `/frontend` 폴더는 열람, 참조, 수정하지 않는다.

---

## 2. 저장 원칙

- 원본 영상 파일 blob은 DB에 저장하지 않는다.
- 원본 영상은 storage object path 또는 URL로만 저장한다.
- `answers`는 제출된 답변 원본과 AI 처리 상태를 저장한다.
- `video_clips`는 STT, 요약, 명대사, 감정 태그, 민감정보 검토, 네컷 메타데이터 등 AI 가공 결과를 저장한다.
- `ai_jobs`는 비동기 AI 처리 작업의 queue 상태, callback 상태, 실패/재시도 메타데이터를 저장한다.
- 질문 발송 관계의 정규 데이터는 `question_sends`에서 추적한다.
- AI API가 반환하는 `interviewContext`는 재처리, 감사, 디버깅을 위해 `answers.ai_input_context`에 snapshot으로 저장한다.

---

## 3. enum 후보

### 3.1 answer_status

서비스 관점의 coarse 상태값이다.

```text
submitted
processing
completed
failed
```

### 3.2 ai_processing_status

AI-008 API의 세부 상태값이다.

```text
queued
processing
uploaded
stt_processing
stt_completed
llm_processing
diary_generating
review_required
completed
failed
```

---

## 4. answers

목적: 부모님이 제출한 답변 영상 파일 메타데이터와 AI 처리 상태 메타데이터를 저장한다.

| Column | Type | PK | FK | Unique | Nullable | Notes |
|---|---|---|---|---|---|---|
| id | BIGINT | Y | N | Y | N | 내부 PK |
| question_send_id | BIGINT | N | question_sends.id | Y | N | MVP는 질문 발송당 답변 1개. 누가 누구에게 언제 보냈는지 추적 |
| user_id | BIGINT | N | users.id | N | N | 답변자 |
| family_id | BIGINT | N | families.id | N | N | `question_sends.family_id` 비정규화 복사. 네컷 그리드 조회용 |
| video_origin_url | TEXT | N | N | N | Y | 영상 원본 storage object path, 파일 blob 저장 금지 |
| video_mime_type | VARCHAR(100) | N | N | N | Y | 예: `video/mp4` |
| video_duration_seconds | INTEGER | N | N | N | Y | 영상 길이 |
| video_size_bytes | INTEGER | N | N | N | Y | 파일 크기 |
| status | answer_status | N | N | N | N | coarse 상태. `submitted`, `processing`, `completed`, `failed` |
| ai_job_id | VARCHAR(100) | N | N | N | Y | AI-008 `jobId`. 비동기 처리 추적용 |
| ai_status | ai_processing_status | N | N | N | Y | AI-008 세부 상태 |
| ai_progress | SMALLINT | N | N | N | Y | AI-008 `progress`. 0~100 |
| ai_current_step_label | VARCHAR(100) | N | N | N | Y | AI-008 `currentStepLabel` |
| ai_estimated_remaining_seconds | INTEGER | N | N | N | Y | AI-008 `estimatedRemainingSeconds` |
| ai_can_leave_screen | BOOLEAN | N | N | N | Y | AI-008 `canLeaveScreen` |
| ai_failed_step | VARCHAR(100) | N | N | N | Y | AI-010 `failedStep` 또는 실패한 AI 단계 |
| ai_retryable | BOOLEAN | N | N | N | N | AI-010 `retryable`. 기본값 `false` |
| ai_fallback_used | BOOLEAN | N | N | N | N | AI-010 `fallbackUsed` 또는 STT/LLM fallback 발생 여부. 기본값 `false` |
| ai_error_message | TEXT | N | N | N | Y | 실패 사유 또는 fallbackReason 요약 |
| ai_input_context | JSONB | N | N | N | Y | API 공통 `interviewContext` snapshot |
| submitted_at | TIMESTAMPTZ | N | N | N | N | 제출 시각 |
| created_at | TIMESTAMPTZ | N | N | N | N | 생성 시각 |
| updated_at | TIMESTAMPTZ | N | N | N | N | 수정 시각 |
| deleted_at | TIMESTAMPTZ | N | N | N | Y | soft delete |

### 4.1 answers 인덱스 후보

- `ux_answers_question_send_id` unique index on `(question_send_id)`
- `ix_answers_user_submitted_at` on `(user_id, submitted_at DESC)`
- `ix_answers_family_created_at` on `(family_id, created_at DESC)`
- `ix_answers_ai_job_id` on `(ai_job_id)`
- `ix_answers_ai_status_updated_at` on `(ai_status, updated_at DESC)`
- `ix_answers_family_ai_status_created_at` on `(family_id, ai_status, created_at DESC)`

---

## 5. video_clips

목적: 답변 영상의 AI 가공 결과를 저장한다. STT, 요약, 명대사, 감정 태그, 후속 질문, 안전 검토, 네컷 메타데이터를 포함한다.

| Column | Type | PK | FK | Unique | Nullable | Notes |
|---|---|---|---|---|---|---|
| id | BIGINT | Y | N | Y | N | 내부 PK |
| answer_id | BIGINT | N | answers.id | Y | N | 원본 답변. MVP는 답변당 클립 1개 |
| thumbnail_url | TEXT | N | N | N | Y | 네컷 그리드/썸네일 표시용 |
| hls_url | TEXT | N | N | N | Y | 가공된 스트리밍용 영상 URL |
| transcript | TEXT | N | N | N | Y | AI-002 전체 전사 |
| transcript_language | VARCHAR(10) | N | N | N | Y | AI-002 `language`. 기본 `ko` |
| transcript_segments | JSONB | N | N | N | Y | AI-002 `segments` |
| stt_confidence | NUMERIC(5,4) | N | N | N | Y | AI-002 `confidence`. 0~1 |
| stt_warnings | JSONB | N | N | N | Y | AI-002 `warnings` |
| stt_provider | VARCHAR(50) | N | N | N | Y | AI-002 `meta.provider`. 예: `openrouter_stt`, `faster_whisper` |
| stt_model | VARCHAR(150) | N | N | N | Y | AI-002 `meta.model` |
| stt_audio_format | VARCHAR(20) | N | N | N | Y | AI-002 `meta.audioFormat`. 예: `m4a` |
| stt_usage | JSONB | N | N | N | Y | AI-002 `meta.usage` |
| stt_processing_seconds | NUMERIC(10,3) | N | N | N | Y | AI-002 `meta.processingSec` |
| stt_used_fallback | BOOLEAN | N | N | N | N | AI-002 `meta.usedFallback`. 기본값 `false` |
| input_mode | VARCHAR(30) | N | N | N | Y | AI-002 `meta.inputMode`. 예: `upload_file` |
| uploaded_filename | VARCHAR(255) | N | N | N | Y | AI-002 `meta.uploadedFilename` |
| title | VARCHAR(200) | N | N | N | Y | AI-003 `diaryTitle` |
| one_line_summary | TEXT | N | N | N | Y | AI-003 `oneLineSummary` |
| summary | TEXT | N | N | N | Y | AI-003 `diaryBody` |
| source_grounded | BOOLEAN | N | N | N | Y | AI-003 `sourceGrounded` |
| quote | TEXT | N | N | N | Y | AI-004 `representativeQuote` |
| quote_candidates | JSONB | N | N | N | Y | AI-004 `quoteCandidates` |
| emotion_tags | JSONB | N | N | N | Y | AI-005 `emotionTags` |
| keyword_candidates | JSONB | N | N | N | Y | AI-005 `keywordCandidates` |
| follow_up_questions | JSONB | N | N | N | Y | AI-006 `followUpQuestions` |
| review_required | BOOLEAN | N | N | N | N | AI-007 `reviewRequired`. 기본값 `false` |
| sensitivity_flags | JSONB | N | N | N | Y | AI-007 `sensitivityFlags` |
| fourcut_title | VARCHAR(200) | N | N | N | Y | AI-009 `fourCutTitle` |
| share_title | VARCHAR(200) | N | N | N | Y | AI-009 `shareTitle` |
| share_description | TEXT | N | N | N | Y | AI-009 `shareDescription` |
| share_recommended | BOOLEAN | N | N | N | Y | AI-009 `shareRecommended` |
| fourcut_slot | SMALLINT | N | N | N | Y | AI-009 `clips[].slot`. MVP는 답변당 1개 |
| fourcut_question | TEXT | N | N | N | Y | AI-009 `clips[].question`. 카드 표시용으로 줄인 질문 |
| duration_label | VARCHAR(20) | N | N | N | Y | AI-009 `clips[].durationLabel`. 예: `00:20` |
| thumbnail_tone | VARCHAR(50) | N | N | N | Y | AI-009 `clips[].thumbnailTone`. 예: `warm`, `nostalgic`, `calm`, `natural` |
| ai_warnings | JSONB | N | N | N | Y | AI-003~AI-009 처리 중 발생한 warning 통합 |
| ai_meta | JSONB | N | N | N | Y | 모델명, provider, 처리 시간 등 기능별 기타 meta snapshot |
| created_at | TIMESTAMPTZ | N | N | N | N | 생성 시각 |
| updated_at | TIMESTAMPTZ | N | N | N | N | AI 결과 갱신 시각 |

### 5.1 video_clips 인덱스 후보

- `ux_video_clips_answer_id` unique index on `(answer_id)`
- `ix_video_clips_review_required_created_at` on `(review_required, created_at DESC)`
- `ix_video_clips_thumbnail_tone_created_at` on `(thumbnail_tone, created_at DESC)`
- `ix_video_clips_created_at` on `(created_at DESC)`
- `gin_video_clips_emotion_tags` GIN index on `(emotion_tags)`
- `gin_video_clips_sensitivity_flags` GIN index on `(sensitivity_flags)`
- `gin_video_clips_transcript_segments` GIN index on `(transcript_segments)` if segment-level search/filter is needed

---

## 6. API -> answers 저장 매핑

| API field | answers column |
|---|---|
| `answerId` | `id` |
| `questionId` | `question_send_id` 기준으로 추적 |
| `interviewContext` | `ai_input_context` |
| `pipelineResults.AI-008.jobId` | `ai_job_id` |
| `pipelineResults.AI-008.status` | `ai_status` |
| `pipelineResults.AI-008.progress` | `ai_progress` |
| `pipelineResults.AI-008.currentStepLabel` | `ai_current_step_label` |
| `pipelineResults.AI-008.estimatedRemainingSeconds` | `ai_estimated_remaining_seconds` |
| `pipelineResults.AI-008.canLeaveScreen` | `ai_can_leave_screen` |
| `pipelineResults.AI-010.failedStep` | `ai_failed_step` |
| `pipelineResults.AI-010.retryable` | `ai_retryable` |
| `pipelineResults.AI-010.fallbackUsed` | `ai_fallback_used` |

---

## 7. API -> video_clips 저장 매핑

| API field | video_clips column |
|---|---|
| `transcript` | `transcript` |
| `language` | `transcript_language` |
| `segments` | `transcript_segments` |
| `confidence` | `stt_confidence` |
| `warnings` | `stt_warnings` |
| `meta.provider` | `stt_provider` |
| `meta.model` | `stt_model` |
| `meta.audioFormat` | `stt_audio_format` |
| `meta.usage` | `stt_usage` |
| `meta.processingSec` | `stt_processing_seconds` |
| `meta.usedFallback` | `stt_used_fallback` |
| `meta.inputMode` | `input_mode` |
| `meta.uploadedFilename` | `uploaded_filename` |
| `pipelineResults.AI-003.diaryTitle` | `title` |
| `pipelineResults.AI-003.oneLineSummary` | `one_line_summary` |
| `pipelineResults.AI-003.diaryBody` | `summary` |
| `pipelineResults.AI-003.sourceGrounded` | `source_grounded` |
| `pipelineResults.AI-004.representativeQuote` | `quote` |
| `pipelineResults.AI-004.quoteCandidates` | `quote_candidates` |
| `pipelineResults.AI-005.emotionTags` | `emotion_tags` |
| `pipelineResults.AI-005.keywordCandidates` | `keyword_candidates` |
| `pipelineResults.AI-006.followUpQuestions` | `follow_up_questions` |
| `pipelineResults.AI-007.reviewRequired` | `review_required` |
| `pipelineResults.AI-007.sensitivityFlags` | `sensitivity_flags` |
| `pipelineResults.AI-009.fourCutTitle` | `fourcut_title` |
| `pipelineResults.AI-009.shareTitle` | `share_title` |
| `pipelineResults.AI-009.shareDescription` | `share_description` |
| `pipelineResults.AI-009.shareRecommended` | `share_recommended` |
| `pipelineResults.AI-009.clips[0].slot` | `fourcut_slot` |
| `pipelineResults.AI-009.clips[0].question` | `fourcut_question` |
| `pipelineResults.AI-009.clips[0].durationLabel` | `duration_label` |
| `pipelineResults.AI-009.clips[0].thumbnailTone` | `thumbnail_tone` |

---

## 8. ai_jobs 권장 테이블

목적: 앱서버가 비동기 AI 작업 상태, polling, callback, 재시도를 안정적으로 관리하기 위한 테이블이다. AI 서버는 Redis queue와 Redis polling snapshot을 사용하지만, 영속 상태의 주인은 앱서버 DB가 되는 것을 권장한다.

| Column | Type | PK | FK | Unique | Nullable | Notes |
|---|---|---|---|---|---|---|
| id | BIGINT | Y | N | Y | N | 내부 PK |
| job_id | VARCHAR(100) | N | N | Y | N | AI 서버 `jobId` |
| answer_id | BIGINT | N | answers.id | N | N | 처리 대상 답변 |
| question_send_id | BIGINT | N | question_sends.id | N | N | 질문 발송 추적 |
| status | ai_processing_status | N | N | N | N | `queued`, `processing`, `completed`, `failed`를 포함하도록 enum 확장 권장 |
| progress | SMALLINT | N | N | N | Y | AI job 응답 `progress` |
| current_step_label | VARCHAR(100) | N | N | N | Y | AI job 응답 `currentStepLabel` |
| media_storage_key | TEXT | N | N | N | Y | Object Storage key |
| media_signed_url_expires_at | TIMESTAMPTZ | N | N | N | Y | signed URL 만료 시각 |
| callback_url | TEXT | N | N | N | Y | AI 서버가 완료 시 호출할 앱서버 내부 URL |
| callback_delivered | BOOLEAN | N | N | N | N | callback 성공 여부. 기본값 `false` |
| callback_status_code | INTEGER | N | N | N | Y | callback HTTP status |
| callback_error_message | TEXT | N | N | N | Y | callback 실패 사유 |
| callback_delivered_at | TIMESTAMPTZ | N | N | N | Y | callback 완료 시각 |
| requested_payload | JSONB | N | N | N | Y | AI 서버에 보낸 요청 snapshot. token/secret 저장 금지 |
| result_payload | JSONB | N | N | N | Y | AI 서버 최종 응답 snapshot |
| error_message | TEXT | N | N | N | Y | AI 처리 실패 사유 |
| retry_count | SMALLINT | N | N | N | N | 기본값 `0` |
| next_retry_at | TIMESTAMPTZ | N | N | N | Y | 재시도 예약 시각 |
| created_at | TIMESTAMPTZ | N | N | N | N | 생성 시각 |
| started_at | TIMESTAMPTZ | N | N | N | Y | AI 서버 처리 시작 시각 |
| completed_at | TIMESTAMPTZ | N | N | N | Y | 완료 시각 |
| updated_at | TIMESTAMPTZ | N | N | N | N | 수정 시각 |

### 8.1 ai_jobs 인덱스 후보

- `ux_ai_jobs_job_id` unique index on `(job_id)`
- `ix_ai_jobs_answer_id_created_at` on `(answer_id, created_at DESC)`
- `ix_ai_jobs_status_updated_at` on `(status, updated_at DESC)`
- `ix_ai_jobs_next_retry_at` on `(next_retry_at)` where `status = 'failed'`

---

## 9. 설계 메모

- `answers.status`는 서비스 관점의 coarse 상태로 유지한다.
- AI-008의 세부 상태는 `answers.ai_status`에 저장한다.
- 운영형 비동기 처리에서는 앱서버가 `ai_jobs`를 만들고, AI 서버의 `POST /api/v1/ai/jobs` 응답을 `ai_jobs`와 `answers.ai_job_id`에 반영한다.
- `video_clips.summary`는 AI-003 `diaryBody` 저장에 사용하고, 짧은 카드 문구는 `one_line_summary`에 저장한다.
- AI-009의 공유 메타데이터는 네컷 묶음 단위 성격이 강하다. MVP에서는 답변당 클립 1개라 `video_clips`에 저장해도 되지만, 추후 여러 클립을 하나의 네컷으로 묶으면 `fourcut_collections` 테이블로 분리하는 것이 좋다.
