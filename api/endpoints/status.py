from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.status import ProcessingStatusRequest, calculate_processing_status

router = APIRouter()


class ProcessingStatusPayload(InterviewContextPayload):
    job_id: str = Field(..., alias="jobId")
    status: str | None = None
    completed_steps: list[str] = Field(default_factory=list, alias="completedSteps")
    failed_step: str | None = Field(default=None, alias="failedStep")
    review_required: bool = Field(default=False, alias="reviewRequired")


@router.post("/calculate")
def calculate_status_endpoint(payload: ProcessingStatusPayload) -> dict[str, Any]:
    request = ProcessingStatusRequest(
        job_id=payload.job_id,
        question=payload.question,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        status=payload.status,
        completed_steps=payload.completed_steps,
        failed_step=payload.failed_step,
        review_required=payload.review_required,
    )
    return calculate_processing_status(request)
