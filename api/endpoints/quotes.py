from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from api.endpoints.common import InterviewContextPayload
from source.summary import QuoteExtractionRequest, extract_representative_quotes

router = APIRouter()


class QuoteExtractionPayload(InterviewContextPayload):
    transcript: str


@router.post("/extract")
def extract_quotes_endpoint(payload: QuoteExtractionPayload) -> dict[str, Any]:
    request = QuoteExtractionRequest(
        question=payload.question,
        transcript=payload.transcript,
        send_user=payload.send_user,
        send_role=payload.send_role,
        receive_user=payload.receive_user,
        receive_role=payload.receive_role,
    )
    return extract_representative_quotes(request)
