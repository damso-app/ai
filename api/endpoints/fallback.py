from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.fallback import FallbackRequest, build_fallback_result

router = APIRouter()


class FallbackPayload(InterviewContextPayload):
    job_id: str = Field(..., alias="jobId")
    failed_step: str = Field(..., alias="failedStep")
    has_transcript: bool = Field(default=False, alias="hasTranscript")


@router.post("/result")
def fallback_result_endpoint(payload: FallbackPayload) -> dict[str, Any]:
    request = FallbackRequest(
        job_id=payload.job_id,
        failed_step=payload.failed_step,
        question=payload.question,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        has_transcript=payload.has_transcript,
    )
    return build_fallback_result(request)
