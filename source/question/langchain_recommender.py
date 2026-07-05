from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.openrouter_client import OpenRouterConfig, load_ai_env
from source.question.output_parser import QuestionRecommendationOutput
from source.question.prompt import SYSTEM_PROMPT, build_question_messages
from source.question.schema import QuestionRecommendationRequest


def recommend_questions_langchain(
    request: QuestionRecommendationRequest,
    *,
    model: str | None = None,
) -> dict[str, Any]:
    """Optional LangChain path for environments with langchain-openrouter installed."""
    load_ai_env()

    try:
        from langchain_core.output_parsers import PydanticOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_openrouter import ChatOpenRouter
    except ImportError as exc:
        raise RuntimeError(
            "LangChain question recommender requires langchain-openrouter and langchain-core."
        ) from exc

    config = OpenRouterConfig.from_env()
    selected_model = model or config.model
    parser = PydanticOutputParser(pydantic_object=QuestionRecommendationOutput)
    messages = build_question_messages(request)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            ("human", "{input}\n\n{format_instructions}"),
        ]
    )
    model_client = ChatOpenRouter(
        model=selected_model,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )
    chain = prompt | model_client | parser
    parsed = chain.invoke(
        {
            "input": messages[-1]["content"],
            "format_instructions": parser.get_format_instructions(),
        }
    )
    return {
        "questions": [question.model_dump() for question in parsed.questions],
        "interviewContext": context_from_object(request),
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "model": selected_model,
            "temperature": config.temperature,
            "usedFallback": False,
            "parser": "langchain_pydantic",
        },
    }
