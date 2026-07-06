from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from api.endpoints.common import InterviewContextPayload
from source.overlay import OverlayRenderRequest, OverlaySegment, render_question_subtitle_overlay

router = APIRouter()


class OverlaySegmentPayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    start_ms: int = Field(..., alias="startMs")
    end_ms: int = Field(..., alias="endMs")
    text: str


class OverlaySubtitleRequest(InterviewContextPayload):
    answer_id: str = Field(..., alias="answerId")
    question_id: str = Field(..., alias="questionId")
    media_path: str = Field(..., alias="mediaPath")
    output_path: str | None = Field(default=None, alias="outputPath")
    transcript: str = ""
    segments: list[OverlaySegmentPayload] = Field(default_factory=list)
    language: str = "ko"
    speaker_hint: str | None = Field(default=None, alias="speakerHint")
    run_stt_if_missing: bool = Field(
        default=True,
        alias="runSttIfMissing",
        description="segments가 비어 있으면 AI-002 STT를 먼저 실행해 자막 segment를 만든다.",
    )
    provider_mode: str = Field(
        default="auto",
        alias="providerMode",
        description="STT가 필요한 경우 사용할 provider. 기본 auto는 local faster-whisper 먼저, OpenRouter STT fallback.",
    )
    model_name: str | None = Field(default=None, alias="modelName")
    openrouter_model: str | None = Field(default=None, alias="openrouterModel")
    device: str | None = None
    compute_type: str | None = Field(default=None, alias="computeType")
    beam_size: int = Field(default=5, alias="beamSize", ge=1, le=10)
    vad_filter: bool = Field(default=True, alias="vadFilter")
    segmentation_mode: str = Field(
        default="namo-turn",
        alias="segmentationMode",
        description="none, pyannote, namo-turn 중 하나. 기본 namo-turn. pyannote는 HF token/약관 동의가 필요하다.",
    )
    upload_to_storage: bool = Field(default=False, alias="uploadToStorage")
    storage_provider: str | None = Field(default=None, alias="storageProvider")
    storage_bucket: str | None = Field(default=None, alias="storageBucket")
    storage_prefix: str | None = Field(default=None, alias="storagePrefix")
    storage_object_name: str | None = Field(default=None, alias="storageObjectName")
    storage_public_base_url: str | None = Field(default=None, alias="storagePublicBaseUrl")
    require_storage_upload: bool = Field(default=False, alias="requireStorageUpload")


@router.post("/subtitle")
def overlay_subtitle_endpoint(payload: OverlaySubtitleRequest) -> dict[str, Any]:
    request = _request_from_payload(payload, payload.media_path)
    return render_question_subtitle_overlay(
        request,
        run_stt_if_missing=payload.run_stt_if_missing,
        provider_mode=payload.provider_mode,
        model_name=payload.model_name,
        openrouter_model=payload.openrouter_model,
        device=payload.device,
        compute_type=payload.compute_type,
        beam_size=payload.beam_size,
        vad_filter=payload.vad_filter,
        segmentation_mode=payload.segmentation_mode,
    )


@router.post("/subtitle-file")
async def overlay_subtitle_file_endpoint(
    file: UploadFile = File(...),
    answer_id: str = Form(..., alias="answerId"),
    question_id: str = Form(..., alias="questionId"),
    send_user: str = Form(...),
    send_role: str = Form(...),
    question: str = Form(...),
    receive_user: str = Form(...),
    receive_role: str = Form(...),
    output_path: str | None = Form(default=None, alias="outputPath"),
    language: str = Form(default="ko"),
    speaker_hint: str | None = Form(default=None, alias="speakerHint"),
    run_stt_if_missing: bool = Form(default=True, alias="runSttIfMissing"),
    provider_mode: str = Form(default="auto", alias="providerMode"),
    model_name: str | None = Form(default=None, alias="modelName"),
    openrouter_model: str | None = Form(default=None, alias="openrouterModel"),
    device: str | None = Form(default=None),
    compute_type: str | None = Form(default=None, alias="computeType"),
    beam_size: int = Form(default=5, alias="beamSize"),
    vad_filter: bool = Form(default=True, alias="vadFilter"),
    segmentation_mode: str = Form(default="namo-turn", alias="segmentationMode"),
    upload_to_storage: bool = Form(default=False, alias="uploadToStorage"),
    storage_provider: str | None = Form(default=None, alias="storageProvider"),
    storage_bucket: str | None = Form(default=None, alias="storageBucket"),
    storage_prefix: str | None = Form(default=None, alias="storagePrefix"),
    storage_object_name: str | None = Form(default=None, alias="storageObjectName"),
    storage_public_base_url: str | None = Form(default=None, alias="storagePublicBaseUrl"),
    require_storage_upload: bool = Form(default=False, alias="requireStorageUpload"),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix or ".mp4"
    with tempfile.NamedTemporaryFile(prefix="damso_overlay_upload_", suffix=suffix, delete=False) as fp:
        temp_path = Path(fp.name)
        fp.write(await file.read())
    try:
        request = OverlayRenderRequest(
            answer_id=answer_id,
            question_id=question_id,
            media_path=str(temp_path),
            question=question,
            send_user=send_user,
            send_role=send_role,
            receive_user=receive_user,
            receive_role=receive_role,
            output_path=output_path,
            language=language,
            speaker_hint=speaker_hint or f"{receive_user}({receive_role})",
            segmentation_mode=segmentation_mode,
            upload_to_storage=upload_to_storage,
            storage_provider=storage_provider,
            storage_bucket=storage_bucket,
            storage_prefix=storage_prefix,
            storage_object_name=storage_object_name,
            storage_public_base_url=storage_public_base_url,
            require_storage_upload=require_storage_upload,
        )
        result = render_question_subtitle_overlay(
            request,
            run_stt_if_missing=run_stt_if_missing,
            provider_mode=provider_mode,
            model_name=model_name,
            openrouter_model=openrouter_model,
            device=device,
            compute_type=compute_type,
            beam_size=beam_size,
            vad_filter=vad_filter,
            segmentation_mode=segmentation_mode,
        )
        result.setdefault("meta", {})["inputMode"] = "upload_file"
        result.setdefault("meta", {})["uploadedFilename"] = file.filename
        return result
    finally:
        temp_path.unlink(missing_ok=True)


def _request_from_payload(payload: OverlaySubtitleRequest, media_path: str) -> OverlayRenderRequest:
    return OverlayRenderRequest(
        answer_id=payload.answer_id,
        question_id=payload.question_id,
        media_path=media_path,
        question=payload.question,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
        output_path=payload.output_path,
        transcript=payload.transcript,
        segments=[
            OverlaySegment(
                start_ms=item.start_ms,
                end_ms=item.end_ms,
                text=item.text,
            )
            for item in payload.segments
        ],
        language=payload.language,
        speaker_hint=payload.speaker_hint or payload.context_speaker_hint,
        segmentation_mode=payload.segmentation_mode,
        upload_to_storage=payload.upload_to_storage,
        storage_provider=payload.storage_provider,
        storage_bucket=payload.storage_bucket,
        storage_prefix=payload.storage_prefix,
        storage_object_name=payload.storage_object_name,
        storage_public_base_url=payload.storage_public_base_url,
        require_storage_upload=payload.require_storage_upload,
    )
