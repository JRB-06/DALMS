import os
import re
from pathlib import Path

from dalms.database import DB_PATH, lookup_answer
from dalms.llm import LLMConfig, LLMError, ask
from dalms.questions import Question


def split_answer(text: str, question: Question) -> list[str]:
    if not question.multi_value:
        return [text.strip()]
    values = [part.strip() for part in re.split(r"[,\n]+", text) if part.strip()]
    return values[: question.slots]


def ask_with_retry(
    stem: str, config: LLMConfig, images: list[str], context: str = "", retries: int = 3
) -> str:
    for attempt in range(retries):
        try:
            return ask(stem, config, images=images, context=context)
        except LLMError as error:
            if os.environ.get("DALMS_DEBUG"):
                print(f"[llm:error] {error}")
            if attempt == retries - 1:
                return ""
    return ""


def _log_tier(tier: str, question: Question, answer: object) -> None:
    if os.environ.get("DALMS_DEBUG"):
        print(f"[tier:{tier}] {question.type} - {question.stem[:70]!r} -> {answer}")


def resolve(
    question: Question,
    module_text: str,
    config: LLMConfig,
    db_path: Path = DB_PATH,
    images: list[str] | None = None,
) -> list[str] | None:
    picture_urls = images if images is not None else question.images
    prompt = question.stem
    if question.multi_value:
        prompt += "\nReturn the answers as a comma-separated list in slot or row order."
    if picture_urls:
        prompt += "\nUse the provided image or images."

    if module_text:
        answer = ask_with_retry(prompt, config, picture_urls, module_text)
        if answer.strip():
            result = split_answer(answer, question)
            _log_tier("1", question, result)
            return result

    from_database = lookup_answer(question.stem, db_path)
    if from_database:
        _log_tier("2", question, from_database)
        return from_database

    answer = ask_with_retry(prompt, config, picture_urls)
    if answer.strip():
        result = split_answer(answer, question)
        _log_tier("3", question, result)
        return result
    _log_tier("none", question, None)
    return None
