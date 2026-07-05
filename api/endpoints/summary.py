from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.summary import DiarySummaryRequest, generate_diary_summary

router = APIRouter()


class DiarySummaryPayload(InterviewContextPayload):
    transcript: str
    relationship_label: str | None = Field(default=None, alias="relationshipLabel")
    recorded_at: str | None = Field(default=None, alias="recordedAt")


@router.post("/generate")
def generate_summary_endpoint(payload: DiarySummaryPayload) -> dict[str, Any]:
    request = DiarySummaryRequest(
        question=payload.question,
        transcript=payload.transcript,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        relationship_label=payload.relationship_label or payload.context_relationship_label,
        recorded_at=payload.recorded_at,
    )
    return generate_diary_summary(request)
