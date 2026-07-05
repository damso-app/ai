from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.summary import FollowUpQuestionRequest, generate_follow_up_questions

router = APIRouter()


class FollowUpPayload(InterviewContextPayload):
    transcript: str
    sensitivity_flags: list[dict[str, Any]] = Field(default_factory=list, alias="sensitivityFlags")


@router.post("/follow-up")
def follow_up_endpoint(payload: FollowUpPayload) -> dict[str, Any]:
    request = FollowUpQuestionRequest(
        question=payload.question,
        transcript=payload.transcript,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        sensitivity_flags=payload.sensitivity_flags,
    )
    return generate_follow_up_questions(request)
