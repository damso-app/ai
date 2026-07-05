# Question Source

인터뷰 질문 추천 구현 코드를 둔다.

기준 문서: `documents/features/AI-001-question-recommendation.md`

## 구성

| 파일 | 역할 |
|---|---|
| `schema.py` | 질문 추천 요청 구조 |
| `prompt.py` | 토큰 절약형 few-shot prompt |
| `output_parser.py` | Pydantic/JSON Schema 출력 검증과 LangChain format instructions |
| `recommender.py` | OpenRouter 호출, JSON 파싱, fallback |
| `langchain_recommender.py` | optional LangChain `PydanticOutputParser` 경로 |
| `local_hf_recommender.py` | EXAONE local HF 모델 호출 |
| `service.py` | local 우선, cloud fallback provider routing |

## 입출력 요약

입력은 보내는 사람, 받는 사람, 관계명, mock 대화내용, 기존 질문 목록이다.

출력은 `light`, `medium`, `deep` 단계별 질문 3개씩 총 9개와 `meta` 정보다.

## 기본값

- provider mode: `auto`
- 1순위 local model: `exaone-7.8b`
- 2순위 cloud fallback: `nvidia/nemotron-3-ultra-550b-a55b:free`
- local temperature: `0.7`
- cloud temperature: `1.2`
- JSON mode 우선 시도 후 실패하면 일반 응답으로 재시도
- OpenRouter native `json_schema` structured output 우선 사용
- LangChain이 설치된 환경에서는 optional `PydanticOutputParser` 경로 사용 가능
- local 실패 시 cloud fallback을 호출하고, cloud도 실패하면 local template fallback 반환
