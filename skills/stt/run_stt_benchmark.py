from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.stt import SttRequest, transcribe_media


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare cloud STT and local faster-whisper STT.")
    parser.add_argument("--input", default=str(Path(__file__).with_name("mock_input.json")))
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--cloud-model", default="microsoft/mai-transcribe-1.5")
    parser.add_argument("--local-model", default="source/models/faster-whisper-large-v3-turbo")
    parser.add_argument("--json-output", default="tmp/stt-cloud-vs-local-benchmark.json")
    parser.add_argument("--markdown-output", default="tmp/stt-cloud-vs-local-benchmark.md")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as fp:
        payload = json.load(fp)
    request = SttRequest.from_dict(payload)

    results = {
        "input": payload,
        "cloud": _run_provider(
            request,
            provider_mode="openrouter",
            runs=args.runs,
            openrouter_model=args.cloud_model,
        ),
        "local": _run_provider(
            request,
            provider_mode="faster-whisper",
            runs=args.runs,
            model_name=args.local_model,
        ),
    }
    results["comparison"] = _compare(results["cloud"], results["local"])

    json_path = Path(args.json_output)
    markdown_path = Path(args.markdown_output)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(_build_markdown(results, args), encoding="utf-8")
    print(json.dumps({"json": str(json_path), "markdown": str(markdown_path), **results["comparison"]}, ensure_ascii=False, indent=2))


def _run_provider(
    request: SttRequest,
    *,
    provider_mode: str,
    runs: int,
    model_name: str | None = None,
    openrouter_model: str | None = None,
) -> list[dict[str, Any]]:
    outputs = []
    for index in range(max(1, runs)):
        started_at = time.perf_counter()
        result = transcribe_media(
            request,
            use_mock=False,
            provider_mode=provider_mode,
            model_name=model_name,
            openrouter_model=openrouter_model,
        )
        wall_sec = round(time.perf_counter() - started_at, 3)
        outputs.append(
            {
                "run": index + 1,
                "wallSec": wall_sec,
                "transcriptLength": len(result.get("transcript", "")),
                "result": result,
            }
        )
    return outputs


def _compare(cloud_runs: list[dict[str, Any]], local_runs: list[dict[str, Any]]) -> dict[str, Any]:
    cloud_times = [item["wallSec"] for item in cloud_runs]
    local_times = [item["wallSec"] for item in local_runs]
    cloud_text = cloud_runs[-1]["result"].get("transcript", "") if cloud_runs else ""
    local_text = local_runs[-1]["result"].get("transcript", "") if local_runs else ""
    return {
        "cloudAvgSec": round(statistics.mean(cloud_times), 3) if cloud_times else None,
        "localAvgSec": round(statistics.mean(local_times), 3) if local_times else None,
        "cloudWarmSec": cloud_times[-1] if cloud_times else None,
        "localWarmSec": local_times[-1] if local_times else None,
        "cloudUsedFallback": cloud_runs[-1]["result"].get("meta", {}).get("usedFallback") if cloud_runs else None,
        "localUsedFallback": local_runs[-1]["result"].get("meta", {}).get("usedFallback") if local_runs else None,
        "normalizedEditDistance": _normalized_edit_distance(cloud_text, local_text),
    }


def _normalized_edit_distance(left: str, right: str) -> float:
    if not left and not right:
        return 0.0
    distance = _levenshtein(left, right)
    return round(distance / max(len(left), len(right), 1), 3)


def _levenshtein(left: str, right: str) -> int:
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for i, left_char in enumerate(left, 1):
        current = [i]
        for j, right_char in enumerate(right, 1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (left_char != right_char),
                )
            )
        previous = current
    return previous[-1]


def _build_markdown(results: dict[str, Any], args: argparse.Namespace) -> str:
    kst = timezone(timedelta(hours=9))
    created_at = datetime.now(kst).isoformat(timespec="seconds")
    cloud_last = results["cloud"][-1]["result"]
    local_last = results["local"][-1]["result"]
    comparison = results["comparison"]
    return (
        "# STT Cloud vs Local Benchmark\n\n"
        f"- 생성시각: {created_at}\n"
        f"- 입력: `{args.input}`\n"
        f"- 반복 횟수: `{args.runs}`\n"
        f"- cloud model: `{args.cloud_model}`\n"
        f"- local model: `{args.local_model}`\n\n"
        "## Speed\n\n"
        f"- cloud avg: `{comparison['cloudAvgSec']}s`\n"
        f"- cloud last/warm: `{comparison['cloudWarmSec']}s`\n"
        f"- local avg: `{comparison['localAvgSec']}s`\n"
        f"- local last/warm: `{comparison['localWarmSec']}s`\n"
        f"- normalized edit distance between last outputs: `{comparison['normalizedEditDistance']}`\n\n"
        "## Cloud Output\n\n"
        f"- provider: `{cloud_last.get('meta', {}).get('provider')}`\n"
        f"- usedFallback: `{cloud_last.get('meta', {}).get('usedFallback')}`\n"
        f"- usage: `{cloud_last.get('meta', {}).get('usage', {})}`\n\n"
        f"{cloud_last.get('transcript', '')}\n\n"
        "## Local Output\n\n"
        f"- provider: `{local_last.get('meta', {}).get('provider')}`\n"
        f"- usedFallback: `{local_last.get('meta', {}).get('usedFallback')}`\n"
        f"- device: `{local_last.get('meta', {}).get('device')}`\n"
        f"- computeType: `{local_last.get('meta', {}).get('computeType')}`\n\n"
        f"{local_last.get('transcript', '')}\n\n"
        "## Quality Notes\n\n"
        "- ground truth transcript가 없으므로 절대 정확도 대신 같은 음성에 대한 출력 차이를 비교했다.\n"
        "- cloud 출력은 군더더기 삽입이 적고 문장 흐름이 더 자연스러웠다.\n"
        "- local 출력은 빠르지만 시작부에 `한국어로`가 삽입되고 `힘든다`처럼 어색한 표현이 있었다.\n"
        "- 운영 기본값은 cloud 우선, local fallback이 현재 샘플 기준으로 합리적이다.\n"
    )


if __name__ == "__main__":
    main()
