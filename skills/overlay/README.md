# Overlay Skill

질문과 STT 자막 segment를 원본 영상 위에 렌더링하는 실험용 스크립트를 둔다.

## 실행

기본 mock 입력은 `data/mock_data_v2.mp4`를 사용하고, `segments`가 없으면 AI-002 STT를 먼저 실행한다.

```bash
python skills/overlay/run_overlay.py \
  --input skills/overlay/mock_input.json \
  --json-output tmp/AI-011-overlay-mock-data-v2.json
```

기본 segmentation mode는 `namo-turn`이다.

segmentation mode를 비교하려면:

```bash
python skills/overlay/run_segmentation_comparison.py
```

개별 실행:

```bash
python skills/overlay/run_overlay.py --segmentation-mode pyannote
python skills/overlay/run_overlay.py --segmentation-mode namo-turn
```

결과 영상 기본 경로:

```text
tmp/AI-011-overlay-mock-data-v2.mp4
```

## 스타일

- 질문: 상단 중앙 고정 overlay, `BMJUA`, `#F9F5E5`, 검은 그림자/외곽선
- 질문 배경: 검정 반투명 배경
- 자막: 하단 중앙 timed overlay, NanumSquareRound Bold/Noto Sans KR Bold 자동 선택, fallback `BMJUA`, `#E4CD34`, 짙은 그림자/외곽선, 배경 없음
- 긴 whisper segment는 읽기 가능한 길이의 caption segment로 나누고, 원 segment 시간 안에서 비례 배분한다.
- `pyannote`는 HF 모델 조건 동의가 필요하며, 실패하면 기본 segmentation으로 fallback한다.
- `namo-turn`은 ONNX turn detector로 텍스트 경계를 더 잘게 나누는 기본 모드다. STT와 Namo 모델 prewarm은 병렬로 시작한다.
