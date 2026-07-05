from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.overlay import OverlayRenderRequest, render_question_subtitle_overlay


def main() -> None:
    parser = argparse.ArgumentParser(description="Render question and subtitle overlay video.")
    parser.add_argument("--input", default=str(Path(__file__).with_name("mock_input.json")))
    parser.add_argument("--output", default=None, help="Override output video path.")
    parser.add_argument(
        "--provider",
        choices=["auto", "openrouter", "faster-whisper", "local"],
        default="auto",
        help="STT provider if input segments are missing. auto uses local faster-whisper first.",
    )
    parser.add_argument("--model", default=None, help="faster-whisper model name/path override.")
    parser.add_argument("--device", default=None, help="cuda or cpu.")
    parser.add_argument("--compute-type", default=None, help="float16, int8_float16, or int8.")
    parser.add_argument(
        "--segmentation-mode",
        default="namo-turn",
        choices=["none", "pyannote", "namo-turn"],
        help="Caption segmentation mode. Default: namo-turn.",
    )
    parser.add_argument("--json-output", default=None, help="Optional path to save render metadata JSON.")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as fp:
        payload = json.load(fp)
    if args.output:
        payload["outputPath"] = args.output
    if args.segmentation_mode:
        payload["segmentationMode"] = args.segmentation_mode

    result = render_question_subtitle_overlay(
        OverlayRenderRequest.from_dict(payload),
        run_stt_if_missing=True,
        provider_mode=args.provider,
        model_name=args.model,
        device=args.device,
        compute_type=args.compute_type,
        segmentation_mode=args.segmentation_mode,
    )

    if args.json_output:
        output_path = Path(args.json_output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
