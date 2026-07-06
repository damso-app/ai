# AI-011 질문/자막 영상 오버레이

## 목적

AI-002 STT 결과의 timestamp segment를 기반으로 답변 영상에 질문과 자막을 렌더링한다.

## 입력

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "mediaPath": "data/mock_data_v2.mp4",
  "outputPath": "tmp/AI-011-overlay-mock-data-v2.mp4",
  "segments": [],
  "runSttIfMissing": true,
  "providerMode": "auto",
  "segmentationMode": "namo-turn",
  "uploadToStorage": true,
  "storageProvider": "gcs",
  "storageBucket": "",
  "storagePrefix": "damso-ai/overlays",
  "storagePublicBaseUrl": ""
}
```

`segments`가 비어 있고 `runSttIfMissing=true`이면 AI-002 STT를 먼저 실행한다. 기본 `providerMode=auto`는 local faster-whisper를 먼저 사용하므로 자막용 `startMs`, `endMs` segment를 얻을 수 있다.

## 출력

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "inputMediaPath": "/workspace/data/mock_data_v2.mp4",
  "outputMediaPath": "/workspace/tmp/AI-011-overlay-mock-data-v2.mp4",
  "outputMediaUrl": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
  "storageKey": "damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
  "storage": {
    "uploadRequested": true,
    "uploaded": true,
    "provider": "gcs",
    "bucket": "bucket",
    "objectName": "damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
    "storageUri": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
    "mediaUrl": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4"
  },
  "transcript": "우리 아들 현수와 또 우리 딸 현지에게...",
  "sourceSegments": [
    {"startMs": 0, "endMs": 27200, "text": "우리 아들 현수와 또 우리 딸 현지에게..."}
  ],
  "captionSegments": [
    {"startMs": 0, "endMs": 3600, "text": "우리 아들 현수와 또"}
  ],
  "style": {
    "questionFont": "/workspace/source/assets/fonts/BMJUA/BMJUA_ttf.ttf",
    "subtitleColor": "#E4CD34"
  },
  "warnings": [],
  "meta": {
    "renderer": "ffmpeg_drawtext",
    "sttProvider": "faster_whisper",
    "captionSegmentCount": 8
  }
}
```

## 스타일 규칙

- 질문은 영상 전체 구간 동안 상단 중앙에 계속 overlay한다.
- 질문 폰트는 `BMJUA`를 기본으로 사용한다.
- 질문 색상은 `#F9F5E5`이며 검은 그림자와 외곽선을 적용한다.
- 질문에는 검정 반투명 배경을 적용한다.
- 자막은 whisper segment 시간에 맞춰 하단 중앙에 표시한다.
- 자막 색상은 `#E4CD34`이며 짙은 갈색/검정 그림자와 외곽선을 적용한다.
- 자막에는 배경을 적용하지 않는다.
- 긴 whisper segment는 읽기 가능한 caption segment로 쪼개고 원 segment 시간 안에서 비례 배분한다.
- `segmentationMode=pyannote`는 `pyannote/segmentation-3.0` VAD region과 whisper transcript를 결합한다.
- `segmentationMode=namo-turn`은 Namo multilingual turn detector로 텍스트 turn boundary를 판단해 whisper transcript를 더 잘게 나눈다.
- 기본 `segmentationMode`는 `namo-turn`이다.
- `namo-turn`은 whisper STT와 Namo 모델 prewarm을 병렬로 시작한다.
- pyannote 모델은 Hugging Face 조건 동의와 access token이 필요하며, 접근 실패 시 기본 segmentation으로 fallback한다.
- `uploadToStorage=true`이면 렌더링된 mp4를 Object Storage에 업로드하고 `outputMediaUrl`, `storageKey`, `storage`를 반환한다.
- GCS bucket/base URL은 `DAMSO_GCS_BUCKET`, `DAMSO_GCS_PUBLIC_BASE_URL` 또는 요청 필드로 나중에 채운다.

## Endpoint

- `POST /api/v1/ai/overlay/subtitle`
- `POST /api/v1/ai/overlay/subtitle-file`

## 검증 기준

- output video 파일이 생성되는가?
- 질문이 전체 영상 구간에서 유지되는가?
- 자막이 segment 시간에 맞춰 하단에 표시되는가?
- 긴 문장이 화면 너비를 넘지 않도록 줄바꿈되는가?
- 렌더링 실패 시 `warnings`에 `overlay_failed`와 원인이 반환되는가?
