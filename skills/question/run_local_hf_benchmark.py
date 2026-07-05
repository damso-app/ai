from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from source.common.json_utils import extract_json_object
from source.question.prompt import build_question_messages
from source.question.recommender import _normalize_response
from source.question.schema import QuestionRecommendationRequest

MODEL_ALIASES = {
    "exaone-2.4b": (
        "source/models/models--LGAI-EXAONE--EXAONE-3.5-2.4B-Instruct/"
        "snapshots/e949c91dec92095908d34e6b560af77dd0c993f8"
    ),
    "exaone-7.8b": (
        "source/models/models--LGAI-EXAONE--EXAONE-3.5-7.8B-Instruct/"
        "snapshots/0ff6b5ec7c13b049b253a16a889aa269e6b79a94"
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark local HF models for AI-001.")
    parser.add_argument(
        "--models",
        nargs="+",
        default=["exaone-2.4b", "exaone-7.8b"],
        choices=sorted(MODEL_ALIASES),
    )
    parser.add_argument(
        "--input",
        default=str(Path(__file__).with_name("mock_input.json")),
        help="Path to request JSON.",
    )
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--max-new-tokens", type=int, default=384)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top-p", type=float, default=0.9)
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    request = QuestionRecommendationRequest.from_dict(payload)
    messages = build_question_messages(request)

    for alias in args.models:
        model_path = MODEL_ALIASES[alias]
        print(f"\n=== {alias} ===", flush=True)

        start = time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(
            model_path,
            local_files_only=True,
            trust_remote_code=True,
        )
        model = AutoModelForCausalLM.from_pretrained(
            model_path,
            local_files_only=True,
            torch_dtype=torch.bfloat16,
            device_map="auto",
            trust_remote_code=True,
        )
        load_sec = time.perf_counter() - start

        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        print(
            json.dumps(
                {
                    "model": alias,
                    "load_sec": round(load_sec, 2),
                    "prompt_tokens": int(inputs["input_ids"].shape[-1]),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

        for run_idx in range(args.runs):
            start = time.perf_counter()
            with torch.inference_mode():
                output = model.generate(
                    **inputs,
                    max_new_tokens=args.max_new_tokens,
                    do_sample=True,
                    temperature=args.temperature,
                    top_p=args.top_p,
                    pad_token_id=tokenizer.eos_token_id,
                )
            gen_sec = time.perf_counter() - start
            generated = tokenizer.decode(
                output[0][inputs["input_ids"].shape[-1] :],
                skip_special_tokens=True,
            )

            try:
                parsed = extract_json_object(generated)
                normalized = _normalize_response(parsed, request)
                parsed_ok = True
                count = len(normalized["questions"])
                first = normalized["questions"][0]["text"]
            except Exception as exc:
                parsed_ok = False
                count = 0
                first = str(exc)[:160]

            print(
                json.dumps(
                    {
                        "run": run_idx + 1,
                        "gen_sec": round(gen_sec, 2),
                        "parsed": parsed_ok,
                        "question_count": count,
                        "first": first,
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )

        del model, tokenizer
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
