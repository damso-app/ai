# STT Source

답변 영상 또는 음성 파일을 transcript로 변환하는 실제 구현 코드를 둔다.

기준 문서: `documents/features/AI-002-stt.md`

## 현재 구현

- 1순위 엔진: local faster-whisper
- 1순위 모델: `/workspace/source/models/faster-whisper-large-v3-turbo`
- 2순위 fallback 엔진: OpenRouter STT
- 2순위 모델: `microsoft/mai-transcribe-1.5`
- faster-whisper alias fallback: `turbo`, `mobiuslabsgmbh/faster-whisper-large-v3-turbo`
- 기본 언어: `ko`
- 기본 device: `cuda`
- 기본 compute type: `float16`
- 기본 faster-whisper worker: `DAMSO_WHISPER_NUM_WORKERS=8`

로컬 `source/stt/faster-whisper` 소스를 우선 import하고, Docker 빌드 시 `server/requirements.txt`의 `faster-whisper==1.2.1`로 런타임 의존성을 맞춘다.

자막 오버레이에 필요한 시간 싱크는 `segments[].startMs`, `segments[].endMs`가 필요하므로 local faster-whisper를 기본 경로로 사용한다. OpenRouter STT는 `/api/v1/audio/transcriptions`에 base64 audio를 전송한다. `mov`, `mp4` 입력은 `ffmpeg`가 있으면 `m4a`로 변환해서 보내며, 현재 연동에서는 전체 transcript 중심으로 반환되므로 명시 호출 또는 local STT 실패 fallback으로 사용한다.

API endpoint에서는 기본적으로 AI-002 STT 결과를 받은 뒤 `source/pipeline`을 통해 AI-003~AI-009 후속 결과를 `pipelineResults`에 함께 반환한다.
