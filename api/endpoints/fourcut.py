from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from api.endpoints.common import InterviewContextPayload
from source.fourcut import FourCutMetadataRequest, generate_fourcut_metadata

router = APIRouter()


class FourCutEntryPayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question: str
    quote: str
    duration_ms: int = Field(default=0, alias="durationMs")


class FourCutMetadataPayload(InterviewContextPayload):
    family_label: str = Field(default="우리 가족", alias="familyLabel")
    entries: list[FourCutEntryPayload] = Field(default_factory=list)
    safety: dict[str, Any] = Field(default_factory=dict)


@router.post("/metadata")
def fourcut_metadata_endpoint(payload: FourCutMetadataPayload) -> dict[str, Any]:
    request = FourCutMetadataRequest.from_dict(payload.model_dump(by_alias=True))
    return generate_fourcut_metadata(request)
