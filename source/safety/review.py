from __future__ import annotations

import re
from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import normalize_text
from source.safety.schema import SafetyReviewRequest


def review_safety(request: SafetyReviewRequest) -> dict[str, Any]:
    text = normalize_text(f"{request.question} {request.transcript}")
    flags: list[dict[str, Any]] = []

    _append_if(
        flags,
        _has_direct_personal_info(text),
        "personal_info",
        "high",
        "직접 개인정보로 보일 수 있는 표현이 포함됨",
        "공유 전 원문 확인 및 비공개 공유 권장",
    )
    _append_if(
        flags,
        _contains(text, ("병원", "검사", "수술", "약", "암", "치매", "우울", "아프", "건강 상태")),
        "health",
        "medium",
        "건강 또는 의료 상태에 대한 언급이 포함됨",
        "공개 링크 생성 전 가족 확인 필요",
    )
    _append_if(
        flags,
        _contains(text, ("죽", "사망", "장례", "상실", "떠나", "돌아가")),
        "loss_or_death",
        "medium",
        "사망, 상실 또는 이별에 관한 민감한 언급이 포함됨",
        "공유 범위를 가족 내부로 제한하는 것을 권장",
    )
    _append_if(
        flags,
        _contains(text, ("싸움", "다툼", "원망", "폭력", "학대", "이혼", "갈등")),
        "family_conflict",
        "medium",
        "가족 갈등이나 제3자 평판에 영향을 줄 수 있는 내용이 포함됨",
        "당사자 확인 후 공유 권장",
    )
    _append_if(
        flags,
        _contains(text, ("빚", "대출", "파산", "계좌", "투자 손실", "보증")),
        "finance",
        "medium",
        "재정 상황이나 금융 정보로 보일 수 있는 언급이 포함됨",
        "공개 공유 전 비공개 검토 필요",
    )
    _append_if(
        flags,
        _contains(text, ("미성년", "어린아이", "아동", "학교폭력")),
        "minor",
        "high",
        "미성년자 관련 민감 내용일 수 있음",
        "공개 공유를 피하고 보호자 확인 필요",
    )

    public_share = request.share_target in {"public", "public_link", "link"}
    review_required = bool(flags)
    if public_share and flags:
        for flag in flags:
            flag["shareGuidance"] = f"{flag['shareGuidance']} / 공개 링크는 보류 권장"

    return {
        "reviewRequired": review_required,
        "sensitivityFlags": flags,
        "interviewContext": context_from_object(request),
    }


def _contains(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _has_direct_personal_info(text: str) -> bool:
    patterns = (
        r"\b01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}\b",
        r"\b\d{6}[-\s]?[1-4]\d{6}\b",
        r"\b\d{2,6}[-\s]\d{2,6}[-\s]\d{2,8}\b",
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        r"[가-힣]+(시|군|구)\s+[가-힣0-9]+(로|길|동)",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _append_if(
    flags: list[dict[str, Any]],
    condition: bool,
    flag_type: str,
    severity: str,
    evidence: str,
    guidance: str,
) -> None:
    if not condition:
        return
    flags.append(
        {
            "type": flag_type,
            "severity": severity,
            "evidence": evidence,
            "shareGuidance": guidance,
        }
    )
