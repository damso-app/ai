from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.stt import SttRequest, transcribe_media


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AI-002 STT transcription.")
    parser.add_argument("--input", default=str(Path(__file__).with_name("mock_input.json")))
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use real STT. Default provider auto calls local faster-whisper first, then OpenRouter fallback.",
    )
    parser.add_argument(
        "--provider",
        choices=["auto", "openrouter", "faster-whisper", "local"],
        default="auto",
        help="auto: local faster-whisper first, then OpenRouter fallback.",
    )
    parser.add_argument("--model", default=None, help="faster-whisper model name/path. Default: local faster-whisper-large-v3-turbo path when available.")
    parser.add_argument(
        "--openrouter-model",
        default=None,
        help="OpenRouter STT model. Default: microsoft/mai-transcribe-1.5.",
    )
    parser.add_argument("--device", default=None, help="cuda or cpu. Default: DAMSO_STT_DEVICE or cuda.")
    parser.add_argument("--compute-type", default=None, help="float16, int8_float16, or int8.")
    parser.add_argument("--output", default=None, help="Optional path to save raw JSON result.")
    parser.add_argument("--markdown-output", default=None, help="Optional path to save a markdown report.")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as fp:
        payload = json.load(fp)

    request = SttRequest.from_dict(payload)
    result = transcribe_media(
        request,
        use_mock=not args.live,
        provider_mode=args.provider,
        model_name=args.model,
        openrouter_model=args.openrouter_model,
        device=args.device,
        compute_type=args.compute_type,
    )
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.markdown_output:
        markdown_path = Path(args.markdown_output)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(_build_markdown_report(result, args), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


def _build_markdown_report(result: dict, args: argparse.Namespace) -> str:
    meta = result.get("meta", {})
    kst = timezone(timedelta(hours=9))
    created_at = datetime.now(kst).isoformat(timespec="seconds")
    segments = result.get("segments", [])
    segment_lines = "\n".join(
        f"- {segment.get('startMs')}ms ~ {segment.get('endMs')}ms: {segment.get('text')}"
        for segment in segments
    )
    if not segment_lines:
        segment_lines = "- 없음"

    return (
        "# AI-002 답변 영상 STT 테스트 결과\n\n"
        f"- 생성시각: {created_at}\n"
        f"- 입력 파일: `{args.input}`\n"
        f"- question: `{result.get('question', '')}`\n"
        f"- provider mode: `{args.provider}`\n"
        f"- STT model: `{meta.get('model')}`\n"
        f"- provider: `{meta.get('provider')}`\n"
        f"- audio format: `{meta.get('audioFormat')}`\n"
        f"- fallback 사용: `{meta.get('usedFallback')}`\n"
        f"- confidence: `{result.get('confidence')}`\n"
        f"- warnings: `{result.get('warnings', [])}`\n"
        f"- usage: `{meta.get('usage', {})}`\n\n"
        "## Transcript\n\n"
        f"{result.get('transcript', '')}\n\n"
        "## Segments\n\n"
        f"{segment_lines}\n"
    )


if __name__ == "__main__":
    main()
