from __future__ import annotations

from source.common.json_utils import compact_json
from source.question.output_parser import get_langchain_format_instructions
from source.question.schema import QuestionRecommendationRequest

SYSTEM_PROMPT = (
    "너는 팀 담소의 앱 '살아있는 회고록'에서 가족 인터뷰 질문을 추천하는 AI다. "
    "따뜻하지만 과장하지 말고, 고령 사용자도 이해할 쉬운 한국어를 쓴다. "
    "응답은 JSON 객체만 반환한다."
)

FEW_SHOT_USER = (
    "보내는 사람: 최대현(아들)\n"
    "받는 사람: 최미정(어머니)\n"
    "현재 질문: 자녀와 함께한 저녁 중 가장 기억나는 순간은 언제였나요?\n"
    "대화내용: 엄마는 저녁에 조용히 앉아 있을 때가 제일 편하다고 했다.\n"
    "기존 질문: 요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?"
)

FEW_SHOT_ASSISTANT = compact_json(
    {
        "questions": [
            {"depth": "light", "text": "요즘 하루 중 가장 마음이 편안한 순간은 언제예요?"},
            {"depth": "light", "text": "최근에 작지만 기분 좋았던 일은 무엇이었나요?"},
            {"depth": "light", "text": "요즘 집에서 가장 좋아하는 시간은 언제인가요?"},
            {"depth": "medium", "text": "어머니가 젊었을 때 가장 오래 기억나는 하루는 언제였나요?"},
            {"depth": "medium", "text": "가족과 함께한 시간 중 아직도 선명한 장면은 무엇인가요?"},
            {"depth": "medium", "text": "어머니를 가장 많이 웃게 했던 사람이나 순간은 무엇이었나요?"},
            {"depth": "deep", "text": "가족에게 오래 기억되었으면 하는 어머니의 마음은 무엇인가요?"},
            {"depth": "deep", "text": "살아오면서 어머니를 버티게 해준 말이나 믿음은 무엇이었나요?"},
            {"depth": "deep", "text": "자녀에게 꼭 남기고 싶은 삶의 태도가 있다면 무엇인가요?"},
        ]
    }
)


def build_question_messages(request: QuestionRecommendationRequest) -> list[dict[str, str]]:
    existing = "; ".join(request.existing_questions[:5]) or "없음"
    user_prompt = (
        f"보내는 사람: {request.send_user}({request.send_role})\n"
        f"받는 사람: {request.receive_user}({request.receive_role})\n"
        f"현재 질문: {request.question or '없음'}\n"
        f"대화내용: {request.trimmed_conversation()}\n"
        f"기존 질문: {existing}\n\n"
        "조건:\n"
        "- light, medium, deep 각각 3개씩 총 9개\n"
        "- 질문은 한 문장, 45자 이내 권장\n"
        "- 기존 질문과 중복 금지\n"
        "- 너무 무거운 질문은 deep에만 배치\n"
        f"- 출력 형식: {get_langchain_format_instructions()}"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": FEW_SHOT_USER},
        {"role": "assistant", "content": FEW_SHOT_ASSISTANT},
        {"role": "user", "content": user_prompt},
    ]
