from __future__ import annotations

from typing import Any, Literal

from source.question.local_hf_recommender import DEFAULT_LOCAL_MODEL, recommend_questions_local
from source.question.recommender import recommend_questions
from source.question.schema import QuestionRecommendationRequest

DEFAULT_CLOUD_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
ProviderMode = Literal["auto", "local", "cloud"]


def recommend_questions_with_fallback(
    request: QuestionRecommendationRequest,
    *,
    provider_mode: ProviderMode = "auto",
    use_mock: bool = False,
    local_model: str = DEFAULT_LOCAL_MODEL,
    cloud_model: str = DEFAULT_CLOUD_MODEL,
) -> dict[str, Any]:
    if use_mock:
        return recommend_questions(request, use_mock=True, model=cloud_model)

    if provider_mode == "cloud":
        return recommend_questions(request, use_mock=False, model=cloud_model)

    if provider_mode == "local":
        return recommend_questions_local(request, model_alias=local_model)

    local_error: Exception | None = None
    try:
        return recommend_questions_local(request, model_alias=local_model)
    except Exception as exc:
        local_error = exc

    result = recommend_questions(request, use_mock=False, model=cloud_model)
    result.setdefault("warnings", []).append(
        f"primary_local_failed:{type(local_error).__name__}:{str(local_error)[:160]}"
    )
    result.setdefault("meta", {})["fallbackFromProvider"] = "local_hf"
    result.setdefault("meta", {})["fallbackToProvider"] = "cloud_openrouter"
    return result
