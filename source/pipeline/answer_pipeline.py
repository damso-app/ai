from __future__ import annotations

from typing import Any

from source.fallback import FallbackRequest, build_fallback_result
from source.fourcut import FourCutEntry, FourCutMetadataRequest, generate_fourcut_metadata
from source.keyword import EmotionTagRequest, generate_emotion_tags
from source.safety import SafetyReviewRequest, review_safety
from source.status import ProcessingStatusRequest, calculate_processing_status
from source.stt.schema import SttRequest
from source.summary import (
    DiarySummaryRequest,
    FollowUpQuestionRequest,
    QuoteExtractionRequest,
    extract_representative_quotes,
    generate_diary_summary,
    generate_follow_up_questions,
)


def build_answer_pipeline_results(
    *,
    stt_result: dict[str, Any],
    request: SttRequest,
    job_id: str | None = None,
    family_label: str = "담소 가족",
    share_target: str = "family",
) -> dict[str, Any]:
    effective_job_id = job_id or f"answer_{request.answer_id}"
    transcript = str(stt_result.get("transcript", "") or "").strip()
    warnings = stt_result.get("warnings", [])
    stt_failed = isinstance(warnings, list) and "stt_failed" in warnings

    if not transcript or stt_failed:
        return _failed_pipeline(
            request=request,
            job_id=effective_job_id,
            failed_step="stt",
            has_transcript=bool(transcript),
        )

    try:
        summary = generate_diary_summary(
            DiarySummaryRequest(
                question=request.question,
                transcript=transcript,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
                relationship_label=request.receive_role or request.receive_user or "가족",
            )
        )
        quotes = extract_representative_quotes(
            QuoteExtractionRequest(
                question=request.question,
                transcript=transcript,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
            )
        )
        emotions = generate_emotion_tags(
            EmotionTagRequest(
                question=request.question,
                transcript=transcript,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
            )
        )
        safety = review_safety(
            SafetyReviewRequest(
                question=request.question,
                transcript=transcript,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
                share_target=share_target,
            )
        )
        follow_up = generate_follow_up_questions(
            FollowUpQuestionRequest(
                question=request.question,
                transcript=transcript,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
                sensitivity_flags=safety.get("sensitivityFlags", []),
            )
        )
        status = calculate_processing_status(
            ProcessingStatusRequest(
                job_id=effective_job_id,
                question=request.question,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
                completed_steps=["upload", "stt", "summary", "quotes", "emotion_tags", "diary"],
                review_required=bool(safety.get("reviewRequired", False)),
            )
        )
        fourcut = generate_fourcut_metadata(
            FourCutMetadataRequest(
                family_label=family_label,
                question=request.question,
                send_user=request.send_user,
                send_role=request.send_role,
                receive_user=request.receive_user,
                receive_role=request.receive_role,
                entries=[
                    FourCutEntry(
                        question=request.question,
                        quote=str(quotes.get("representativeQuote", "") or ""),
                        duration_ms=_duration_ms(stt_result),
                    )
                ],
                safety={"reviewRequired": bool(safety.get("reviewRequired", False))},
            )
        )
    except Exception as exc:
        return _failed_pipeline(
            request=request,
            job_id=effective_job_id,
            failed_step="downstream_processing",
            has_transcript=bool(transcript),
            reason=f"{type(exc).__name__}: {str(exc)[:180]}",
        )

    return {
        "AI-003": summary,
        "AI-004": quotes,
        "AI-005": emotions,
        "AI-006": follow_up,
        "AI-007": safety,
        "AI-008": status,
        "AI-009": fourcut,
    }


def _failed_pipeline(
    *,
    request: SttRequest,
    job_id: str,
    failed_step: str,
    has_transcript: bool,
    reason: str | None = None,
) -> dict[str, Any]:
    status = calculate_processing_status(
        ProcessingStatusRequest(
            job_id=job_id,
            question=request.question,
            send_user=request.send_user,
            send_role=request.send_role,
            receive_user=request.receive_user,
            receive_role=request.receive_role,
            failed_step=failed_step,
        )
    )
    fallback = build_fallback_result(
        FallbackRequest(
            job_id=job_id,
            failed_step=failed_step,
            question=request.question,
            send_user=request.send_user,
            send_role=request.send_role,
            receive_user=request.receive_user,
            receive_role=request.receive_role,
            has_transcript=has_transcript,
        )
    )
    if reason:
        fallback["fallbackReason"] = reason
    return {
        "AI-008": status,
        "AI-010": fallback,
    }


def _duration_ms(stt_result: dict[str, Any]) -> int:
    segments = stt_result.get("segments", [])
    if isinstance(segments, list) and segments:
        end_ms_values = [
            int(segment.get("endMs", 0) or 0)
            for segment in segments
            if isinstance(segment, dict)
        ]
        if end_ms_values:
            return max(end_ms_values)

    usage = stt_result.get("meta", {}).get("usage", {})
    if isinstance(usage, dict):
        seconds = float(usage.get("seconds", 0) or 0)
        if seconds > 0:
            return int(seconds * 1000)
    return 0
