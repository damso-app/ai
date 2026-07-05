from __future__ import annotations

import json
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.overlay import OverlayRenderRequest, render_question_subtitle_overlay


def main() -> None:
    input_path = Path(__file__).with_name("mock_input.json")
    with input_path.open(encoding="utf-8") as fp:
        base_payload = json.load(fp)

    outputs: dict[str, dict] = {}
    for mode in ("pyannote", "namo-turn"):
        payload = dict(base_payload)
        payload["segmentationMode"] = mode
        payload["outputPath"] = f"tmp/AI-011-overlay-{mode}-mock-data-v2.mp4"
        result = render_question_subtitle_overlay(
            OverlayRenderRequest.from_dict(payload),
            run_stt_if_missing=True,
            provider_mode="auto",
            segmentation_mode=mode,
        )
        json_path = AI_ROOT / "tmp" / f"AI-011-overlay-{mode}-mock-data-v2.json"
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        outputs[mode] = {
            "outputMediaPath": result.get("outputMediaPath"),
            "jsonPath": str(json_path),
            "warnings": result.get("warnings", []),
            "meta": result.get("meta", {}),
            "captionSegments": result.get("captionSegments", []),
        }

    print(json.dumps(outputs, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
