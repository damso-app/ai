from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.question import (
    QuestionRecommendationRequest,
    recommend_questions,
    recommend_questions_langchain,
    recommend_questions_local,
    recommend_questions_with_fallback,
)

router = APIRouter()


class QuestionRecommendRequest(InterviewContextPayload):
    conversation: str = Field(..., examples=["아들: 엄마 요즘 저녁에 뭐 할 때 제일 편해?"])
    existing_questions: list[str] = Field(default_factory=list, alias="existingQuestions")
    use_mock: bool = Field(
        default=False,
        alias="useMock",
        description="true면 실제 모델을 호출하지 않고 mock fallback 결과를 반환한다.",
    )
    model: str | None = Field(default=None, description="OpenRouter model override")
    provider_mode: str = Field(
        default="auto",
        alias="providerMode",
        description="auto, local, cloud 중 하나. 기본값 auto는 local 먼저, cloud fallback.",
    )
    local_model: str = Field(default="exaone-7.8b", alias="localModel")
    cloud_model: str | None = Field(default=None, alias="cloudModel")
    parser_mode: str = Field(
        default="native",
        alias="parserMode",
        description="native 또는 langchain. langchain은 optional dependency가 필요하다.",
    )


@router.post("/recommend")
def recommend_question_endpoint(payload: QuestionRecommendRequest) -> dict[str, Any]:
    request = QuestionRecommendationRequest(
        send_user=payload.send_user,
        send_role=payload.send_role,
        question=payload.question,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        conversation=payload.conversation,
        existing_questions=payload.existing_questions,
    )
    if payload.parser_mode == "langchain" and not payload.use_mock:
        try:
            return recommend_questions_langchain(request, model=payload.model)
        except Exception as exc:
            result = recommend_questions(request, use_mock=False, model=payload.model)
            result.setdefault("warnings", []).append(f"langchain_parser_unavailable:{exc}")
            return result

    if payload.provider_mode == "local" and not payload.use_mock:
        return recommend_questions_local(request, model_alias=payload.local_model)

    if payload.provider_mode == "cloud" and not payload.use_mock:
        return recommend_questions(
            request,
            use_mock=False,
            model=payload.cloud_model or payload.model,
        )

    return recommend_questions_with_fallback(
        request,
        provider_mode="auto",
        use_mock=payload.use_mock,
        local_model=payload.local_model,
        cloud_model=payload.cloud_model or payload.model or "nvidia/nemotron-3-ultra-550b-a55b:free",
    )
