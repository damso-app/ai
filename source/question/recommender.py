from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.json_utils import extract_json_object
from source.common.openrouter_client import OpenRouterConfig, create_openrouter_client
from source.question.output_parser import QUESTION_RECOMMENDATION_JSON_SCHEMA, validate_question_output
from source.question.prompt import build_question_messages
from source.question.schema import QuestionRecommendationRequest

DEPTHS = ("light", "medium", "deep")


def recommend_questions(
    request: QuestionRecommendationRequest,
    *,
    use_mock: bool = False,
    model: str | None = None,
) -> dict[str, Any]:
    config = OpenRouterConfig.from_env()
    selected_model = model or config.model

    if use_mock:
        return _fallback_response(request, selected_model, "mock")

    try:
        client = create_openrouter_client()
        raw = _call_openrouter(client, request, config, selected_model, use_json_mode=True)
    except Exception as first_error:
        if not _should_retry_without_json_mode(first_error):
            return _fallback_response(request, selected_model, str(first_error))
        try:
            client = create_openrouter_client()
            raw = _call_openrouter(client, request, config, selected_model, use_json_mode=False)
        except Exception:
            return _fallback_response(request, selected_model, str(first_error))

    try:
        parsed = extract_json_object(raw)
        normalized = _normalize_response(parsed, request)
    except Exception as first_parse_error:
        try:
            client = create_openrouter_client()
            raw = _call_openrouter(client, request, config, selected_model, use_json_mode=False)
            parsed = extract_json_object(raw)
            normalized = _normalize_response(parsed, request)
        except Exception:
            return _fallback_response(request, selected_model, f"parse_error:{first_parse_error}")

    normalized["meta"] = {
        "team": "담소",
        "app": "살아있는 회고록",
        "model": selected_model,
        "temperature": config.temperature,
        "usedFallback": False,
    }
    normalized["interviewContext"] = context_from_object(request)
    return normalized


def _call_openrouter(
    client: Any,
    request: QuestionRecommendationRequest,
    config: OpenRouterConfig,
    model: str,
    *,
    use_json_mode: bool,
) -> str:
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": build_question_messages(request),
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "extra_headers": {
            "HTTP-Referer": config.site_url,
            "X-OpenRouter-Title": config.app_title,
        },
    }
    if use_json_mode:
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": QUESTION_RECOMMENDATION_JSON_SCHEMA,
        }

    completion = client.chat.completions.create(**kwargs)
    content = completion.choices[0].message.content
    if not content:
        raise RuntimeError("OpenRouter returned an empty response.")
    return content


def _should_retry_without_json_mode(error: Exception) -> bool:
    message = str(error).lower()
    retry_markers = ("response_format", "json_schema", "structured", "json mode", "empty response")
    return any(marker in message for marker in retry_markers)


def _normalize_response(
    parsed: dict[str, Any],
    request: QuestionRecommendationRequest,
) -> dict[str, Any]:
    raw_questions = parsed.get("questions", [])
    if not isinstance(raw_questions, list):
        raise ValueError("questions must be a list.")

    try:
        validate_question_output(parsed)
    except Exception:
        # Keep normalization/repair path for models that mostly follow the schema.
        pass

    existing = set(request.existing_questions)
    questions: list[dict[str, str]] = []
    depth_counts = {depth: 0 for depth in DEPTHS}

    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        depth = str(item.get("depth", "")).strip()
        text = str(item.get("text", "")).strip()
        if depth not in DEPTHS or not text or text in existing:
            continue
        if depth_counts[depth] >= 3:
            continue
        questions.append({"depth": depth, "text": text})
        depth_counts[depth] += 1

    if not questions:
        raise ValueError("No valid questions returned.")

    used_repair = False
    for fallback in _fallback_questions(request):
        depth = fallback["depth"]
        if depth_counts[depth] >= 3:
            continue
        if fallback["text"] in existing:
            continue
        questions.append(fallback)
        depth_counts[depth] += 1
        used_repair = True

    questions = _sort_questions_by_depth(questions)
    response: dict[str, Any] = {"questions": questions}
    if used_repair:
        response["warnings"] = ["filled_missing_depth_questions"]
    return response


def _sort_questions_by_depth(questions: list[dict[str, str]]) -> list[dict[str, str]]:
    sorted_questions: list[dict[str, str]] = []
    for depth in DEPTHS:
        sorted_questions.extend([question for question in questions if question["depth"] == depth][:3])
    return sorted_questions


def _fallback_response(
    request: QuestionRecommendationRequest,
    model: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "questions": _fallback_questions(request),
        "interviewContext": context_from_object(request),
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "model": model,
            "temperature": 1.2,
            "usedFallback": True,
            "fallbackReason": reason[:160],
        },
    }


def _fallback_questions(request: QuestionRecommendationRequest) -> list[dict[str, str]]:
    recipient = request.relationship_label or request.recipient_role
    return [
        {"depth": "light", "text": f"{recipient}의 요즘 하루 중 가장 편안한 순간은 언제인가요?"},
        {"depth": "light", "text": f"{recipient}가 최근에 작게라도 웃었던 일은 무엇인가요?"},
        {"depth": "light", "text": f"{recipient}가 요즘 자주 떠올리는 음식이나 장소는 무엇인가요?"},
        {"depth": "medium", "text": f"{recipient}의 어린 시절에서 아직도 선명한 장면은 무엇인가요?"},
        {"depth": "medium", "text": f"{recipient}가 가족과 함께하며 가장 고마웠던 순간은 언제인가요?"},
        {"depth": "medium", "text": f"{recipient}가 젊은 시절 꼭 이루고 싶었던 일은 무엇이었나요?"},
        {"depth": "deep", "text": f"{recipient}가 가족에게 오래 남기고 싶은 마음은 무엇인가요?"},
        {"depth": "deep", "text": f"{recipient}의 삶을 버티게 해준 말이나 믿음은 무엇이었나요?"},
        {"depth": "deep", "text": f"{recipient}가 자녀에게 꼭 전하고 싶은 삶의 태도는 무엇인가요?"},
    ]
