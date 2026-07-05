# 담소 AI 문서

이 폴더는 `살아있는 회고록` 서비스의 AI 기능 명세, 프롬프트, 파이프라인 설계, 검증 기준, 운영 문서를 관리하는 공간이다.

## 프로젝트 용어

- 팀명: `담소`
- 앱 이름: `살아있는 회고록`
- AI 작업 공간: `/ai`

자세한 표기 기준은 `PROJECT_TERMS.md`를 따른다.

## 작업 범위 선언

- AI 기능 명세 정리, AI 개발, AI 문서화 작업은 `/ai` 폴더 안에서만 진행한다.
- `/backend`와 `/frontend` 폴더는 열람, 참조, 수정하지 않는다.
- 본 초기 명세는 사용자의 명시 지시에 따라 `/design`, `/proposal`, `/ai` 자료만 확인해 작성했다.
- 이후 AI 관련 문서와 구현은 `/ai` 내부 문서와 사용자가 새로 제공하는 자료를 기준으로 갱신한다.

## 문서 목록

| 문서 | 목적 |
|---|---|
| `PROJECT_TERMS.md` | 팀명, 앱 이름, 주요 기능명 표기 기준을 정의한다. |
| `AI_FUNCTIONAL_SPEC.md` | AI 기능 범위, 입출력, 처리 흐름, 안전 정책, 우선순위를 정의한다. |
| `features/` | 기능별 세부 명세를 하나의 `.md` 파일 단위로 관리한다. |
| `notion/` | Notion 페이지/DB로 옮기기 쉬운 기능별 명세를 관리한다. |
| `model-benchmarks/` | 기능별 모델 latency와 품질 비교 결과를 기록한다. |
| `model-benchmarks/AI-001-output-parser-strategy.md` | 질문 추천 출력 파서와 structured output 전략을 기록한다. |

## 공통 API 입력 컨텍스트

모든 AI POST API는 기능별 입력 외에 아래 컨텍스트를 공통으로 받는다.

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지"
}
```

- `send_user`: 질문을 보내는 사용자 이름
- `send_role`: 질문을 보내는 사용자의 가족 내 역할
- `question`: 답변자가 응답할 질문 원문
- `receive_user`: 질문을 받는 사용자 이름
- `receive_role`: 질문을 받는 사용자의 가족 내 역할
- 각 기능 응답은 저장과 추적을 위해 `interviewContext`로 동일 컨텍스트를 반환한다.

## 기능별 명세 파일

| 기능 | 문서 |
|---|---|
| 인터뷰 질문 추천 | `features/AI-001-question-recommendation.md` |
| 답변 영상 STT | `features/AI-002-stt.md` |
| 다이어리 요약 생성 | `features/AI-003-diary-summary.md` |
| 대표 명대사 추출 | `features/AI-004-quote-extraction.md` |
| 감정 태그 생성 | `features/AI-005-emotion-tags.md` |
| 후속 질문 추천 | `features/AI-006-follow-up-question.md` |
| 민감정보/공유 검토 | `features/AI-007-safety-review.md` |
| 처리 상태 산출 | `features/AI-008-processing-status.md` |
| 인생네컷 메타데이터 | `features/AI-009-fourcut-metadata.md` |
| 실패 시 fallback | `features/AI-010-fallback.md` |
| 질문/자막 영상 오버레이 | `features/AI-011-overlay-subtitles.md` |

## 작성 원칙

- `AI_FUNCTIONAL_SPEC.md`는 전체 구조와 통합 계약을 설명하는 상위 문서로 둔다.
- 기능별 상세 정책, 입출력 예시, 검증 기준은 `features/` 안에서 개별 관리한다.
- 프롬프트, 스키마, 파이프라인, 평가 문서는 기능별 명세가 안정화된 뒤 별도 문서로 확장한다.
