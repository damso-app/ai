# STT Skill

답변 영상 또는 음성 파일을 transcript로 변환하는 기능을 실험하고 정리하는 폴더다.

기준 문서: `documents/features/AI-002-stt.md`

## 담당 범위

- 영상/음성 입력 처리
- STT 모델 호출 실험
- segment, confidence, warning 구조 정리
- 불명확 구간 표기 규칙 검증

## 실행

기본 실행은 모델 다운로드를 피하기 위해 mock STT를 사용한다.

```bash
python skills/stt/run_transcribe.py
```

실제 STT를 실행하려면 `--live`를 붙인다. 기본 provider는 `auto`이며 자막용 timestamp segment를 만들기 위해 local faster-whisper `/workspace/source/models/faster-whisper-large-v3-turbo`를 먼저 호출하고 실패하면 OpenRouter `microsoft/mai-transcribe-1.5`로 fallback한다.

```bash
python skills/stt/run_transcribe.py --live
```

provider를 직접 지정할 수도 있다.

```bash
python skills/stt/run_transcribe.py --live --provider openrouter
python skills/stt/run_transcribe.py --live --provider faster-whisper
```

실제 API에서는 공통 인터뷰 컨텍스트와 영상/음성 파일을 함께 보낸다.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/stt/transcribe-file \
  -F "file=@data/mock_data.mov" \
  -F "answerId=ans_001" \
  -F "questionId=q_001" \
  -F "send_user=최대현" \
  -F "send_role=둘째 아들" \
  -F "question=자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?" \
  -F "receive_user=최기섭" \
  -F "receive_role=아버지" \
  -F "language=ko" \
  -F "speakerHint=최기섭(아버지)" \
  -F "includeDownstream=true" \
  -F "providerMode=auto"
```

API endpoint는 기본적으로 `includeDownstream=true`로 동작한다. 따라서 STT 결과와 함께 AI-003~AI-009 결과가 `pipelineResults`에 포함된다.
