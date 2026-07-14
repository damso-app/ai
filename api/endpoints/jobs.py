from __future__ import annotations

import copy
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.jobs import AiJobRequest, cancel_ai_job, enqueue_ai_job, get_ai_job
from source.status import ProcessingStatusRequest, calculate_processing_status

router = APIRouter()


class AiJobCreatePayload(InterviewContextPayload):
    answer_id: str = Field(..., alias="answerId")
    question_id: str = Field(..., alias="questionId")
    job_id: str | None = Field(default=None, alias="jobId")
    media_path: str | None = Field(default=None, alias="mediaPath")
    media_url: str | None = Field(default=None, alias="mediaUrl")
    media_storage_key: str | None = Field(default=None, alias="mediaStorageKey")
    edited_video_upload_url: str | None = Field(default=None, alias="editedVideoUploadUrl")
    edited_video_upload_method: str = Field(default="PUT", alias="editedVideoUploadMethod")
    edited_video_content_type: str = Field(default="video/mp4", alias="editedVideoContentType")
    process_edited_video: bool | None = Field(default=None, alias="processEditedVideo")
    require_edited_video_upload: bool = Field(default=False, alias="requireEditedVideoUpload")
    segmentation_mode: str = Field(default="namo-turn", alias="segmentationMode")
    media_duration_seconds: float | None = Field(default=None, alias="mediaDurationSeconds")
    estimated_processing_seconds: float | None = Field(default=None, alias="estimatedProcessingSeconds")
    timeout_seconds: float | None = Field(default=None, alias="timeoutSeconds")
    trace_id: str | None = Field(default=None, alias="traceId")
    language: str = "ko"
    speaker_hint: str | None = Field(default=None, alias="speakerHint")
    provider_mode: str = Field(
        default="auto",
        alias="providerMode",
        description="auto, openrouter, faster-whisper, local 중 하나. 기본값 auto는 자막 세그먼트 생성을 위해 faster-whisper 먼저, OpenRouter STT fallback.",
    )
    model_name: str | None = Field(default=None, alias="modelName")
    openrouter_model: str | None = Field(default=None, alias="openrouterModel")
    device: str | None = None
    compute_type: str | None = Field(default=None, alias="computeType")
    beam_size: int = Field(default=5, alias="beamSize", ge=1, le=10)
    vad_filter: bool = Field(default=True, alias="vadFilter")
    include_downstream: bool = Field(default=True, alias="includeDownstream")
    use_mock: bool = Field(default=False, alias="useMock")
    family_label: str = Field(default="담소 가족", alias="familyLabel")
    share_target: str = Field(default="family", alias="shareTarget")
    callback_url: str | None = Field(default=None, alias="callbackUrl")
    callback_token: str | None = Field(default=None, alias="callbackToken")


@router.post("/", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
@router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_ai_job_endpoint(payload: AiJobCreatePayload) -> dict[str, Any]:
    request = AiJobRequest(
        job_id=payload.job_id,
        answer_id=payload.answer_id,
        question_id=payload.question_id,
        question=payload.question,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        media_path=payload.media_path,
        media_url=payload.media_url,
        media_storage_key=payload.media_storage_key,
        edited_video_upload_url=payload.edited_video_upload_url,
        edited_video_upload_method=payload.edited_video_upload_method,
        edited_video_content_type=payload.edited_video_content_type,
        process_edited_video=payload.process_edited_video,
        require_edited_video_upload=payload.require_edited_video_upload,
        segmentation_mode=payload.segmentation_mode,
        media_duration_seconds=payload.media_duration_seconds,
        estimated_processing_seconds=payload.estimated_processing_seconds,
        timeout_seconds=payload.timeout_seconds,
        trace_id=payload.trace_id,
        language=payload.language,
        speaker_hint=payload.speaker_hint or payload.context_speaker_hint,
        provider_mode=payload.provider_mode,
        model_name=payload.model_name,
        openrouter_model=payload.openrouter_model,
        device=payload.device,
        compute_type=payload.compute_type,
        beam_size=payload.beam_size,
        vad_filter=payload.vad_filter,
        include_downstream=payload.include_downstream,
        use_mock=payload.use_mock,
        family_label=payload.family_label,
        share_target=payload.share_target,
        callback_url=payload.callback_url,
        callback_token=payload.callback_token,
    )
    return enqueue_ai_job(request)


@router.get("/{job_id}/", include_in_schema=False)
@router.get("/{job_id}")
def get_job_status_endpoint(
    job_id: str,
    send_user: str = Query(default="사용자"),
    send_role: str = Query(default="가족"),
    question: str = Query(default=""),
    receive_user: str = Query(default="가족"),
    receive_role: str = Query(default="가족"),
    status_value: str | None = Query(default=None, alias="status"),
    review_required: bool = Query(default=False, alias="reviewRequired"),
    include_result: bool = Query(
        default=True,
        alias="includeResult",
        description="false이면 polling용으로 result 본문을 제외하고 상태/소요시간만 반환한다.",
    ),
) -> dict[str, Any]:
    job = get_ai_job(job_id)
    if job is not None:
        return _format_job_polling_response(job, include_result=include_result)

    if status_value is None and not question:
        raise HTTPException(status_code=404, detail=f"AI job not found: {job_id}")

    request = ProcessingStatusRequest(
        job_id=job_id,
        question=question,
        send_user=send_user,
        send_role=send_role,
        receive_user=receive_user,
        receive_role=receive_role,
        status=status_value,
        review_required=review_required,
    )
    return calculate_processing_status(request)


@router.post("/{job_id}/cancel/", include_in_schema=False)
@router.post("/{job_id}/cancel")
def cancel_job_endpoint(job_id: str) -> dict[str, Any]:
    canceled = cancel_ai_job(job_id)
    if not canceled:
        raise HTTPException(status_code=404, detail=f"AI job not found: {job_id}")
    job = get_ai_job(job_id)
    return _format_job_polling_response(job or {"jobId": job_id, "status": "canceled"}, include_result=False)


def _format_job_polling_response(job: dict[str, Any], *, include_result: bool) -> dict[str, Any]:
    response = copy.deepcopy(job)
    has_result = response.get("result") is not None
    response["hasResult"] = has_result
    if not include_result:
        response.pop("result", None)
        response["resultOmitted"] = True
        response["resultDelivery"] = (
            "callback" if response.get("callbackRegistered") else "polling-use-includeResult-true"
        )
    else:
        response["resultOmitted"] = False
    return response
