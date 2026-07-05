from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import Field

from api.endpoints.common import InterviewContextPayload
from source.pipeline import build_answer_pipeline_results
from source.stt import SttRequest, transcribe_media

router = APIRouter()


class SttTranscribeRequest(InterviewContextPayload):
    answer_id: str = Field(..., alias="answerId")
    question_id: str = Field(..., alias="questionId")
    media_path: str = Field(..., alias="mediaPath")
    language: str = "ko"
    speaker_hint: str | None = Field(default=None, alias="speakerHint")
    use_mock: bool = Field(default=False, alias="useMock")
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
    include_downstream: bool = Field(
        default=True,
        alias="includeDownstream",
        description="true면 STT 이후 AI-003~AI-009 결과를 pipelineResults에 함께 반환한다.",
    )
    job_id: str | None = Field(default=None, alias="jobId")
    family_label: str = Field(default="담소 가족", alias="familyLabel")
    share_target: str = Field(default="family", alias="shareTarget")


@router.post("/transcribe")
def transcribe_endpoint(payload: SttTranscribeRequest) -> dict[str, Any]:
    request = SttRequest(
        answer_id=payload.answer_id,
        question_id=payload.question_id,
        question=payload.question,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        media_path=payload.media_path,
        language=payload.language,
        speaker_hint=payload.speaker_hint or payload.context_speaker_hint,
    )
    result = transcribe_media(
        request,
        use_mock=payload.use_mock,
        provider_mode=payload.provider_mode,
        model_name=payload.model_name,
        openrouter_model=payload.openrouter_model,
        device=payload.device,
        compute_type=payload.compute_type,
        beam_size=payload.beam_size,
        vad_filter=payload.vad_filter,
    )
    if payload.include_downstream:
        result["pipelineResults"] = build_answer_pipeline_results(
            stt_result=result,
            request=request,
            job_id=payload.job_id,
            family_label=payload.family_label,
            share_target=payload.share_target,
        )
    return result


@router.post("/transcribe-file")
async def transcribe_file_endpoint(
    file: UploadFile = File(...),
    answer_id: str = Form(..., alias="answerId"),
    question_id: str = Form(..., alias="questionId"),
    send_user: str = Form(...),
    send_role: str = Form(...),
    question: str = Form(...),
    receive_user: str = Form(...),
    receive_role: str = Form(...),
    language: str = Form(default="ko"),
    speaker_hint: str | None = Form(default=None, alias="speakerHint"),
    provider_mode: str = Form(default="auto", alias="providerMode"),
    model_name: str | None = Form(default=None, alias="modelName"),
    openrouter_model: str | None = Form(default=None, alias="openrouterModel"),
    device: str | None = Form(default=None),
    compute_type: str | None = Form(default=None, alias="computeType"),
    beam_size: int = Form(default=5, alias="beamSize"),
    vad_filter: bool = Form(default=True, alias="vadFilter"),
    include_downstream: bool = Form(default=True, alias="includeDownstream"),
    job_id: str | None = Form(default=None, alias="jobId"),
    family_label: str = Form(default="담소 가족", alias="familyLabel"),
    share_target: str = Form(default="family", alias="shareTarget"),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix or ".bin"
    with tempfile.NamedTemporaryFile(prefix="damso_upload_", suffix=suffix, delete=False) as fp:
        temp_path = Path(fp.name)
        fp.write(await file.read())
    try:
        request = SttRequest(
            answer_id=answer_id,
            question_id=question_id,
            question=question,
            send_user=send_user,
            send_role=send_role,
            receive_user=receive_user,
            receive_role=receive_role,
            media_path=str(temp_path),
            language=language,
            speaker_hint=speaker_hint or f"{receive_user}({receive_role})",
        )
        result = transcribe_media(
            request,
            use_mock=False,
            provider_mode=provider_mode,
            model_name=model_name,
            openrouter_model=openrouter_model,
            device=device,
            compute_type=compute_type,
            beam_size=beam_size,
            vad_filter=vad_filter,
        )
        result.setdefault("meta", {})["inputMode"] = "upload_file"
        result.setdefault("meta", {})["uploadedFilename"] = file.filename
        if include_downstream:
            result["pipelineResults"] = build_answer_pipeline_results(
                stt_result=result,
                request=request,
                job_id=job_id,
                family_label=family_label,
                share_target=share_target,
            )
        return result
    finally:
        temp_path.unlink(missing_ok=True)
