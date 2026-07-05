from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.safety import SafetyReviewRequest, review_safety

router = APIRouter()


class SafetyReviewPayload(InterviewContextPayload):
    transcript: str
    share_target: str = Field(default="family", alias="shareTarget")


@router.post("/review")
def safety_review_endpoint(payload: SafetyReviewPayload) -> dict[str, Any]:
    request = SafetyReviewRequest(
        question=payload.question,
        transcript=payload.transcript,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        share_target=payload.share_target,
    )
    return review_safety(request)
