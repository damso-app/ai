# 담소 프로젝트 용어 기준

이 문서는 `/ai` 폴더의 AI 기능 명세, 개발 문서, 프롬프트, API 예시에서 사용할 표준 용어를 정의한다.

## 기본 명칭

| 구분 | 표준 표기 | 사용 위치 |
|---|---|---|
| 팀명 | 담소 | 문서 제목, 설명, 발표/공유 문구 |
| 앱 이름 | 살아있는 회고록 | 사용자 화면 문구, AI 출력 문구, 기능명세 |
| AI 작업 공간 | `/ai` | 개발/문서화 범위 설명 |
| 기능명세 폴더 | `documents/` | AI 기능 명세와 설계 문서 |
| 기능 구현 폴더 | `source/` | 안정화된 AI 기능 구현 |
| 기능 실험 폴더 | `skills/` | 기능별 프롬프트, 실험 코드, 샘플 |
| API 예시 폴더 | `api/` | endpoint 형태의 실행 예시 |
| 서버 세팅 폴더 | `server/` | Docker, 설치, 실행 스크립트 |
| 로컬 데이터 폴더 | `data/` | mock 영상과 테스트 입력 |

## 표기 원칙

- 사용자-facing 문구에는 `살아있는 회고록`을 사용한다.
- 팀이나 프로젝트 주체를 말할 때는 `담소`를 사용한다.
- `DAMSO`, `damso-ai` 같은 영문 표기는 Docker 컨테이너명, 패키지명, 파일명, 환경변수명 등 기술 식별자에 한해 사용한다.
- `Living Memoir` 같은 영문 설명은 필요할 때 보조 표기로만 사용하고, 기본 표기는 `살아있는 회고록`으로 유지한다.

## 기능명 표준

| 기능 ID | 표준 기능명 | 연결 폴더 |
|---|---|---|
| AI-001 | 인터뷰 질문 추천 | `skills/question`, `source/question` |
| AI-002 | 답변 영상 STT | `skills/stt`, `source/stt` |
| AI-003 | 다이어리 요약 생성 | `skills/summary`, `source/summary` |
| AI-004 | 대표 명대사 추출 | `skills/summary`, `source/summary` |
| AI-005 | 감정 태그 생성 | `skills/keyword`, `source/keyword` |
| AI-006 | 후속 질문 추천 | `skills/summary`, `source/summary` |
| AI-007 | 민감정보/공유 검토 | `skills/safety`, `source/safety` |
| AI-008 | 처리 상태 산출 | `source/common` |
| AI-009 | 인생네컷 메타데이터 | `skills/fourcut`, `source/fourcut` |
| AI-010 | 실패 시 fallback | `source/common` |

## 문체 기준

- 따뜻하지만 과장하지 않는다.
- 가족 기록 서비스의 정서적 톤을 유지하되 추모/장례 서비스처럼 무겁게 쓰지 않는다.
- 고령 사용자도 이해할 수 있도록 짧고 쉬운 한국어를 쓴다.
- AI 출력은 transcript에 없는 사실을 만들지 않는다.
