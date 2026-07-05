from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.fallback import FallbackRequest, build_fallback_result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AI-010 fallback generation.")
    parser.add_argument("--input", default=str(Path(__file__).with_name("mock_input.json")))
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as fp:
        payload = json.load(fp)

    result = build_fallback_result(FallbackRequest.from_dict(payload))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
