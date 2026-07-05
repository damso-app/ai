from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.status.schema import ProcessingStatusRequest

STATUS_META: dict[str, dict[str, Any]] = {
    "uploaded": {"progress": 20, "label": "영상 업로드 완료", "remaining": 180},
    "stt_processing": {"progress": 45, "label": "음성을 텍스트로 변환 중", "remaining": 140},
    "stt_completed": {"progress": 60, "label": "STT 변환 완료", "remaining": 100},
    "llm_processing": {"progress": 75, "label": "요약과 태그 생성 중", "remaining": 70},
    "diary_generating": {"progress": 90, "label": "다이어리 엔트리 생성 중", "remaining": 30},
    "review_required": {"progress": 95, "label": "공유 전 검토 필요", "remaining": 0},
    "completed": {"progress": 100, "label": "AI 처리 완료", "remaining": 0},
    "failed": {"progress": None, "label": "처리 실패", "remaining": None},
}


def calculate_processing_status(request: ProcessingStatusRequest) -> dict[str, Any]:
    status = request.status or _derive_status(request)
    if status not in STATUS_META:
        status = "failed"

    meta = STATUS_META[status]
    can_leave = status not in {"uploaded"} and status != "failed"
    response = {
        "jobId": request.job_id,
        "status": status,
        "progress": meta["progress"],
        "currentStepLabel": meta["label"],
        "estimatedRemainingSeconds": meta["remaining"],
        "canLeaveScreen": can_leave,
        "interviewContext": context_from_object(request),
    }
    if status == "failed":
        response["retryable"] = True
        response["failedStep"] = request.failed_step or "unknown"
    return response


def _derive_status(request: ProcessingStatusRequest) -> str:
    if request.failed_step:
        return "failed"
    if request.review_required:
        return "review_required"

    completed = set(request.completed_steps)
    if "diary" in completed or "fourcut" in completed:
        return "completed"
    if "summary" in completed or "quotes" in completed or "emotion_tags" in completed:
        return "diary_generating"
    if "stt" in completed:
        return "llm_processing"
    if "upload" in completed or "uploaded" in completed:
        return "stt_processing"
    return "uploaded"
