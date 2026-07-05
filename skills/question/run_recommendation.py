from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.question import (
    QuestionRecommendationRequest,
    recommend_questions,
    recommend_questions_langchain,
    recommend_questions_local,
    recommend_questions_with_fallback,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AI-001 question recommendation.")
    parser.add_argument(
        "--input",
        default=str(Path(__file__).with_name("mock_input.json")),
        help="Path to request JSON.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Call a real model. Default provider auto uses local first then cloud fallback.",
    )
    parser.add_argument("--model", default=None, help="Override OpenRouter model.")
    parser.add_argument(
        "--provider",
        choices=["auto", "local", "cloud"],
        default="auto",
        help="auto: local first then cloud fallback. local: local HF only. cloud: OpenRouter only.",
    )
    parser.add_argument("--local-model", default="exaone-7.8b", help="Local HF model alias.")
    parser.add_argument(
        "--cloud-model",
        default=None,
        help="Cloud OpenRouter model. Defaults to source/question/service.py setting.",
    )
    parser.add_argument(
        "--parser",
        choices=["native", "langchain"],
        default="native",
        help="Output parser path. langchain requires optional dependencies.",
    )
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as fp:
        payload = json.load(fp)

    request = QuestionRecommendationRequest.from_dict(payload)
    if args.parser == "langchain" and args.live:
        try:
            result = recommend_questions_langchain(request, model=args.model)
        except Exception as exc:
            result = recommend_questions(request, use_mock=False, model=args.model)
            result.setdefault("warnings", []).append(f"langchain_parser_unavailable:{exc}")
    elif args.live and args.provider == "auto":
        result = recommend_questions_with_fallback(
            request,
            provider_mode="auto",
            local_model=args.local_model,
            cloud_model=args.cloud_model or args.model or "nvidia/nemotron-3-ultra-550b-a55b:free",
        )
    elif args.live and args.provider == "local":
        result = recommend_questions_local(request, model_alias=args.local_model)
    elif args.live and args.provider == "cloud":
        result = recommend_questions(request, use_mock=False, model=args.cloud_model or args.model)
    else:
        result = recommend_questions(request, use_mock=not args.live, model=args.model)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
