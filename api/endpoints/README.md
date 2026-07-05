# API Endpoints

AI 기능을 endpoint 형태로 보여주는 예시 코드를 둘 공간이다.

## 예상 파일

```text
endpoints/
├── common.py
├── questions.py
├── stt.py
├── summary.py
├── quotes.py
├── keywords.py
├── followup.py
├── safety.py
├── status.py
├── jobs.py
├── fourcut.py
└── fallback.py
```

## 규칙

- endpoint는 `source/` 기능을 호출하는 얇은 wrapper로 작성한다.
- 실제 HTTP endpoint는 `api/main.py`에서 `/api/v1/ai/{기능}` prefix를 붙인다.
- 실제 서비스 백엔드 구현을 대신하지 않는다.
- 요청/응답 예시는 `documents/features/` 명세를 따른다.
- 모든 POST endpoint는 `common.py`의 `InterviewContextPayload`를 통해 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통으로 받는다.

## 현재 구현

| 파일 | Endpoint | 기능 |
|---|---|---|
| `common.py` | - | 공통 인터뷰 입력 컨텍스트 |
| `questions.py` | `POST /api/v1/ai/questions/recommend` | AI-001 인터뷰 질문 추천 |
| `stt.py` | `POST /api/v1/ai/stt/transcribe` | AI-002 답변 영상 STT. 기본적으로 AI-003~AI-009 결과를 `pipelineResults`에 함께 반환 |
| `stt.py` | `POST /api/v1/ai/stt/transcribe-file` | AI-002 업로드 파일 기반 답변 영상 STT. 기본적으로 AI-003~AI-009 결과를 `pipelineResults`에 함께 반환 |
| `jobs.py` | `POST /api/v1/ai/jobs` | 비동기 AI 작업 생성. 내부 queue에 넣고 즉시 `202` 반환 |
| `jobs.py` | `GET /api/v1/ai/jobs/{job_id}` | 비동기 AI 작업 상태/결과 조회 |
| `summary.py` | `POST /api/v1/ai/summary/generate` | AI-003 다이어리 요약 |
| `quotes.py` | `POST /api/v1/ai/quotes/extract` | AI-004 대표 명대사 추출 |
| `keywords.py` | `POST /api/v1/ai/keywords/emotion-tags` | AI-005 감정 태그 생성 |
| `followup.py` | `POST /api/v1/ai/questions/follow-up` | AI-006 후속 질문 추천 |
| `safety.py` | `POST /api/v1/ai/safety/review` | AI-007 민감정보/공유 검토 |
| `status.py` | `POST /api/v1/ai/status/calculate` | AI-008 처리 상태 산출 |
| `fourcut.py` | `POST /api/v1/ai/fourcut/metadata` | AI-009 인생네컷 메타데이터 |
| `fallback.py` | `POST /api/v1/ai/fallback/result` | AI-010 실패 시 fallback |
