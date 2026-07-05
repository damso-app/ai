# Pipeline Source

AI 기능을 한 번의 API 호출에서 이어 실행하는 orchestration 코드를 둔다.

## 현재 구현

- `answer_pipeline.py`: AI-002 STT 결과를 입력으로 AI-003~AI-009를 순차 실행하고, 실패 시 AI-010 fallback을 반환한다.
