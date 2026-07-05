from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from api.endpoints.common import InterviewContextPayload
from source.keyword import EmotionTagRequest, generate_emotion_tags

router = APIRouter()


class EmotionTagPayload(InterviewContextPayload):
    transcript: str


@router.post("/emotion-tags")
def emotion_tags_endpoint(payload: EmotionTagPayload) -> dict[str, Any]:
    request = EmotionTagRequest(
        question=payload.question,
        transcript=payload.transcript,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
    )
    return generate_emotion_tags(request)
