# Overlay Source

AI-002 STT 결과를 기반으로 질문과 자막을 영상에 렌더링한다.

## 현재 구현

- renderer: FFmpeg `drawtext`
- 질문 overlay: 영상 전체 구간 상단 중앙 고정
- 자막 overlay: `segments[].startMs`, `segments[].endMs` 기준 하단 중앙 표시
- 기본 STT provider: `auto`
  - 1순위: local faster-whisper
  - fallback: OpenRouter STT
- 기본 질문 폰트: `source/assets/fonts/BMJUA/BMJUA_ttf.ttf`
- 기본 자막 폰트: 시스템 `NanumSquareRound Bold` 또는 `Noto Sans CJK KR Bold`, 없으면 `BMJUA`
- 기본 caption segmentation mode: `namo-turn`
- caption segmentation mode:
  - `none`: whisper segment를 짧은 caption segment로 비례 분할
  - `pyannote`: `pyannote/segmentation-3.0` VAD speech region과 whisper transcript를 결합
  - `namo-turn`: `videosdk-live/Namo-Turn-Detector-v1-Multilingual`로 텍스트 turn boundary를 판단해 whisper transcript를 재분할

`pyannote` mode는 `HF_TOKEN`과 Hugging Face 모델 조건 동의가 필요하다. 접근 권한이 없으면 `warnings`에 실패 원인을 남기고 `none` 방식으로 fallback한다.

`namo-turn` mode에서 segments가 비어 있으면 whisper STT와 Namo 모델 prewarm을 병렬로 시작한다. Namo는 transcript 텍스트가 필요하므로 최종 turn boundary 판단은 STT 이후 수행하지만, 모델 로딩 시간을 STT 시간과 겹치게 처리한다.

## 출력

렌더링 결과는 `outputMediaPath`에 저장한다. `outputPath`를 입력하지 않으면 `tmp/AI-011-overlay-*.mp4`로 생성한다.

`uploadToStorage=true`이면 렌더링 직후 Object Storage 업로드를 시도하고 `outputMediaUrl`, `storageKey`, `storage`를 반환한다.

- `storageProvider=gcs`: Google Cloud Storage 업로드. `DAMSO_GCS_BUCKET` 또는 `storageBucket`이 필요하다.
- `storageProvider=local`: 개발 검증용 로컬 복사. 운영용이 아니다.
- GCS bucket/base URL이 비어 있으면 영상 생성은 성공하고 `storage.uploaded=false`와 `skippedReason`을 반환한다.

긴 whisper segment는 자막으로 바로 쓰기 어렵기 때문에 caption segment로 다시 나누며, 반환값의 `sourceSegments`와 `captionSegments`를 함께 제공한다.
