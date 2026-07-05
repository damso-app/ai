from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class RecommendedQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    depth: Literal["light", "medium", "deep"]
    text: str = Field(min_length=4, max_length=80)


class QuestionRecommendationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[RecommendedQuestion] = Field(min_length=9, max_length=9)


QUESTION_RECOMMENDATION_JSON_SCHEMA = {
    "name": "question_recommendation",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "minItems": 9,
                "maxItems": 9,
                "items": {
                    "type": "object",
                    "properties": {
                        "depth": {
                            "type": "string",
                            "enum": ["light", "medium", "deep"],
                            "description": "Question depth. Exactly 3 items per depth are expected.",
                        },
                        "text": {
                            "type": "string",
                            "minLength": 4,
                            "maxLength": 80,
                            "description": "A single Korean interview question.",
                        },
                    },
                    "required": ["depth", "text"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["questions"],
        "additionalProperties": False,
    },
}


def validate_question_output(data: dict) -> QuestionRecommendationOutput:
    try:
        return QuestionRecommendationOutput.model_validate(data)
    except AttributeError:
        return QuestionRecommendationOutput.parse_obj(data)


def get_langchain_format_instructions() -> str:
    """Return LangChain parser instructions when the optional dependency exists."""
    try:
        from langchain_core.output_parsers import PydanticOutputParser
    except ImportError:
        return (
            'Return only JSON: {"questions":[{"depth":"light|medium|deep","text":"..."}]}. '
            "Exactly 9 questions, 3 per depth."
        )

    parser = PydanticOutputParser(pydantic_object=QuestionRecommendationOutput)
    return parser.get_format_instructions()


def is_schema_validation_error(error: Exception) -> bool:
    return isinstance(error, ValidationError)
