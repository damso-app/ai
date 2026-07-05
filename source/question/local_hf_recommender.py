from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from source.common.interview_context import context_from_object
from source.common.json_utils import extract_json_object
from source.question.prompt import build_question_messages
from source.question.recommender import _normalize_response
from source.question.schema import QuestionRecommendationRequest

LOCAL_MODEL_ALIASES = {
    "exaone-7.8b": (
        "source/models/models--LGAI-EXAONE--EXAONE-3.5-7.8B-Instruct/"
        "snapshots/0ff6b5ec7c13b049b253a16a889aa269e6b79a94"
    ),
    "exaone-2.4b": (
        "source/models/models--LGAI-EXAONE--EXAONE-3.5-2.4B-Instruct/"
        "snapshots/e949c91dec92095908d34e6b560af77dd0c993f8"
    ),
}

DEFAULT_LOCAL_MODEL = "exaone-7.8b"

_MODEL_CACHE: dict[str, tuple[Any, Any, float]] = {}


def recommend_questions_local(
    request: QuestionRecommendationRequest,
    *,
    model_alias: str = DEFAULT_LOCAL_MODEL,
    temperature: float = 0.7,
    top_p: float = 0.9,
    max_new_tokens: int = 384,
) -> dict[str, Any]:
    tokenizer, model, load_sec = _load_local_model(model_alias)
    messages = build_question_messages(request)
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    import torch

    start = time.perf_counter()
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            pad_token_id=tokenizer.eos_token_id,
        )
    generation_sec = time.perf_counter() - start
    generated = tokenizer.decode(
        output[0][inputs["input_ids"].shape[-1] :],
        skip_special_tokens=True,
    )
    parsed = extract_json_object(generated)
    normalized = _normalize_response(parsed, request)
    normalized["meta"] = {
        "team": "담소",
        "app": "살아있는 회고록",
        "provider": "local_hf",
        "model": model_alias,
        "modelPath": LOCAL_MODEL_ALIASES[model_alias],
        "temperature": temperature,
        "topP": top_p,
        "usedFallback": False,
        "loadSec": round(load_sec, 2),
        "generationSec": round(generation_sec, 2),
    }
    normalized["interviewContext"] = context_from_object(request)
    return normalized


def _load_local_model(model_alias: str) -> tuple[Any, Any, float]:
    if model_alias not in LOCAL_MODEL_ALIASES:
        raise ValueError(f"Unknown local model alias: {model_alias}")
    if model_alias in _MODEL_CACHE:
        return _MODEL_CACHE[model_alias]

    model_path = Path(LOCAL_MODEL_ALIASES[model_alias])
    if not model_path.exists():
        raise FileNotFoundError(f"Local model path not found: {model_path}")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(
        str(model_path),
        local_files_only=True,
        trust_remote_code=True,
    )
    try:
        model = AutoModelForCausalLM.from_pretrained(
            str(model_path),
            local_files_only=True,
            dtype=dtype,
            device_map="auto",
            trust_remote_code=True,
        )
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(
            str(model_path),
            local_files_only=True,
            torch_dtype=dtype,
            device_map="auto",
            trust_remote_code=True,
        )
    load_sec = time.perf_counter() - start
    _MODEL_CACHE[model_alias] = (tokenizer, model, load_sec)
    return _MODEL_CACHE[model_alias]
