from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import shorten_text
from source.fallback.schema import FallbackRequest


def build_fallback_result(request: FallbackRequest) -> dict[str, Any]:
    has_transcript = request.has_transcript
    if has_transcript:
        one_line = "AI 정리를 완료하지 못했습니다. 저장된 답변 원문을 확인해 주세요."
        body_note = "답변 원문은 저장되어 있으므로 잠시 후 요약을 다시 시도할 수 있습니다."
    else:
        one_line = "AI 처리를 완료하지 못했습니다. 영상 저장 상태를 확인해 주세요."
        body_note = "transcript가 없어 요약, 명대사, 감정 태그를 추측하지 않았습니다."

    return {
        "jobId": request.job_id,
        "failedStep": request.failed_step,
        "diaryTitle": "영상 답변이 저장되었어요.",
        "oneLineSummary": one_line,
        "diaryBody": body_note,
        "representativeQuote": "답변 영상에서 직접 확인해 주세요.",
        "emotionTags": ["기록"],
        "reviewRequired": True,
        "fallbackUsed": True,
        "retryable": True,
        "question": shorten_text(request.question, 80),
        "interviewContext": context_from_object(request),
    }
