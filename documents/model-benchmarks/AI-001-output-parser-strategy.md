# AI-001 출력 파서 전략

작성일: 2026-07-05

## 검토한 옵션

### 1. OpenRouter native structured outputs

OpenRouter는 `response_format`에 `type: json_schema`와 JSON Schema를 넣는 native structured output을 지원한다.

장점:

- 별도 LangChain dependency 없이 사용 가능
- schema를 API 요청 레벨에서 명시 가능
- 지원 모델에서는 가장 직접적인 구조화 방식

주의:

- 모든 모델이 안정적으로 따르지는 않는다.
- 일부 무료 모델은 schema 요청에도 빈 응답, 사고 과정 출력, malformed JSON을 반환할 수 있다.

현재 구현:

- 1차: OpenRouter `json_schema` 요청
- 2차: 실패 또는 파싱 실패 시 일반 JSON prompt 재시도
- 3차: 그래도 실패하면 local fallback

### 2. LangChain output parser

OpenRouter 공식 문서는 LangChain에서 `ChatOpenRouter` integration package를 사용할 수 있다고 안내한다. LangChain 쪽에서는 `PydanticOutputParser`나 `JsonOutputParser`로 출력 구조를 검증할 수 있다.

장점:

- Pydantic 모델 기준으로 parser instructions와 parse/validation을 일관되게 관리 가능
- 추후 `RetryOutputParser`, chain 구성, LangSmith 관측으로 확장하기 좋음

주의:

- 현재 컨테이너에는 `langchain-core`, `langchain-openrouter`가 설치되어 있지 않다.
- parser는 모델 출력을 검증/파싱하는 장치이지, 모델이 무조건 올바른 JSON을 내도록 보장하는 장치는 아니다.
- dependency가 늘어나므로 기본 경로는 native structured output + local validation으로 유지한다.

현재 구현:

- `source/question/output_parser.py`: Pydantic output schema와 LangChain format instructions helper
- `source/question/langchain_recommender.py`: optional LangChain `PydanticOutputParser` 경로
- `skills/question/run_recommendation.py --parser langchain`: optional 테스트
- API 요청의 `"parserMode": "langchain"`: optional endpoint 테스트

## 결론

기본값은 OpenRouter native `json_schema` + local Pydantic validation + fallback repair 구조로 둔다.

LangChain output parser는 optional 경로로 유지하고, 컨테이너 재빌드 후 아래 dependency가 설치되면 테스트한다.

```text
langchain-core
langchain-openrouter
```

참고:

- OpenRouter LangChain guide: https://openrouter.ai/docs/guides/community/langchain
- OpenRouter structured outputs: https://openrouter.ai/docs/guides/features/structured-outputs
