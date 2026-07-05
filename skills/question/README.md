# Question Skill

가족 관계, 주제, 질문 깊이에 맞춰 인터뷰 질문을 추천하는 기능을 실험하는 폴더다.

기준 문서: `documents/features/AI-001-question-recommendation.md`

## 담당 범위

- 질문 후보 생성
- 질문 깊이 설계
- 시니어 친화 문장 검토
- 기존 질문과의 중복 방지

## 현재 구현

- mock 입력: `mock_input.json`
- 실행 스크립트: `run_recommendation.py`
- 실제 구현: `source/question`

기본 실행은 토큰을 쓰지 않는 mock fallback이다.

```bash
cd /workspace
python skills/question/run_recommendation.py
```

실제 LLM을 호출하려면 `--live`를 붙인다. 기본값은 `auto` provider로, local EXAONE 7.8B를 먼저 사용하고 실패하면 OpenRouter cloud LLM으로 fallback한다.

```bash
cd /workspace
python skills/question/run_recommendation.py --live
```

provider를 직접 지정하려면 다음처럼 실행한다.

```bash
python skills/question/run_recommendation.py --live --provider local
python skills/question/run_recommendation.py --live --provider cloud
python skills/question/run_recommendation.py --live --provider local --local-model exaone-2.4b
```

LangChain output parser를 테스트하려면 컨테이너에 optional dependency가 설치된 상태에서 `--parser langchain`을 붙인다.

```bash
python skills/question/run_recommendation.py --live --parser langchain
```

로컬 Hugging Face 모델 latency/품질을 비교하려면 다음을 실행한다.

```bash
CUDA_VISIBLE_DEVICES=0 python skills/question/run_local_hf_benchmark.py
```
