# Notion 기능명세서

`살아있는 회고록` AI 기능명세를 Notion 페이지 또는 Notion DB 항목으로 옮기기 쉽게 정리한 문서 모음이다.

## 작업 범위

- 이 문서는 `/ai` 폴더의 AI 기능만 다룬다.
- `/backend`, `/frontend` 폴더는 열람, 참조, 수정하지 않는다.
- 실제 서비스 인증, DB 저장, 화면 구현은 비범위다.
- AI API 입출력 계약과 기능별 처리 정책만 정의한다.

## 공통 입력 컨텍스트

모든 AI POST API는 기능별 입력 외에 아래 5개 필드를 공통으로 받는다.

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지"
}
```

각 API 응답은 저장과 추적을 위해 동일 값을 `interviewContext`로 반환한다.

## 문서 목록

| ID | 기능 | 문서 | 우선순위 |
|---|---|---|---|
| API | 현재 AI API 기능명세서 | `API_FUNCTIONAL_SPEC_CURRENT.md` | P0 |
| DB | 현재 AI DB 테이블 구조 | `DB_SCHEMA_CURRENT.md` | P0 |
| COMMON | 공통 API 입력 계약 | `00-common-api-context.md` | P0 |
| AI-001 | 인터뷰 질문 추천 | `AI-001-question-recommendation.md` | P0 |
| AI-002 | 답변 영상 STT | `AI-002-stt.md` | P0 |
| AI-003 | 다이어리 요약 생성 | `AI-003-diary-summary.md` | P0 |
| AI-004 | 대표 명대사 추출 | `AI-004-quote-extraction.md` | P0 |
| AI-005 | 감정 태그 생성 | `AI-005-emotion-tags.md` | P0 |
| AI-006 | 후속 질문 추천 | `AI-006-follow-up-question.md` | P1 |
| AI-007 | 민감정보/공유 검토 | `AI-007-safety-review.md` | P0 |
| AI-008 | 처리 상태 산출 | `AI-008-processing-status.md` | P0 |
| AI-009 | 인생네컷 메타데이터 | `AI-009-fourcut-metadata.md` | P1 |
| AI-010 | 실패 시 fallback | `AI-010-fallback.md` | P0 |
| AI-011 | 질문/자막 영상 오버레이 | `AI-011-overlay-subtitles.md` | P1 |
