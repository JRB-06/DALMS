import os
import re
import time
from pathlib import Path

from dalms.database import DB_PATH, lookup_answer
from dalms.llm import LLMAPIError, LLMConfig, LLMError, LLMNetworkError, ask
from dalms.questions import Question
from dalms.reliability import NETWORK_TIMEOUT, RecoveryTimeout, wait_until


def split_answer(text: str, question: Question) -> list[str]:
    if not question.multi_value:
        return [text.strip()]
    values = [part.strip() for part in re.split(r"[,\n]+", text) if part.strip()]
    return values[: question.slots]


def _lettered_choices(question: Question) -> str:
    if question.type != "multichoice" or not question.options:
        return ""
    lines = [
        f"{chr(65 + index)}. {option}"
        for index, option in enumerate(question.options[:26])
    ]
    return "Choices:\n" + "\n".join(lines) + "\nReply with the letter of the correct choice."


def _choice_answer(answer: str, question: Question) -> str:
    if question.type != "multichoice" or not question.options:
        return answer
    text = answer.strip()
    for option in question.options:
        if text.lower() == option.strip().lower():
            return option
    text = re.sub(r"^(?:answer|option|choice)\s*[:.\-]?\s*", "", text, flags=re.IGNORECASE)
    match = re.match(r"^\(?([A-Za-z])(?![A-Za-z])\)?[.:)\-]?\s*(.*)$", text)
    if not match:
        return answer
    index = ord(match.group(1).upper()) - 65
    if not 0 <= index < len(question.options):
        return ""
    option = question.options[index]
    rest = match.group(2).strip()
    if rest and rest.lower() != option.strip().lower():
        return ""
    return option


def _debug_error(error: Exception) -> None:
    if os.environ.get("DALMS_DEBUG"):
        print(f"[llm:error] {type(error).__name__}: {error}")


def _retryable_api(error: LLMAPIError) -> bool:
    return error.status == 429 or 500 <= error.status < 600


def ask_with_retry(
    stem: str,
    config: LLMConfig,
    images: list[str],
    context: str = "",
    retries: int = 3,
    sleep=time.sleep,
    wait=None,
) -> str:
    wait = wait or wait_until
    for attempt in range(retries):
        try:
            return ask(stem, config, images=images, context=context)
        except LLMNetworkError as error:
            _debug_error(error)
            answer = ""

            def recover() -> bool:
                nonlocal answer
                try:
                    answer = ask(stem, config, images=images, context=context)
                    return True
                except LLMNetworkError as retry_error:
                    _debug_error(retry_error)
                    return False
                except LLMAPIError as api_error:
                    _debug_error(api_error)
                    if _retryable_api(api_error):
                        return False
                    answer = ""
                    return True
                except LLMError as other_error:
                    _debug_error(other_error)
                    answer = ""
                    return True

            wait(recover, NETWORK_TIMEOUT, sleep=sleep)
            return answer
        except LLMAPIError as error:
            _debug_error(error)
            if _retryable_api(error) and attempt < retries - 1:
                sleep(1)
                continue
            return ""
        except LLMError as error:
            _debug_error(error)
            return ""
    return ""


def _log_tier(tier: str, question: Question, answer: object) -> None:
    if os.environ.get("DALMS_DEBUG"):
        print(f"[tier:{tier}] {question.type} - {question.stem[:70]!r} -> {answer}")


def _ask_configs(
    prompt: str,
    configs: list[LLMConfig],
    pictures: list[str],
    context: str = "",
    mapper=None,
) -> str:
    for config in configs:
        try:
            answer = ask_with_retry(prompt, config, pictures, context)
        except RecoveryTimeout as error:
            _debug_error(error)
            continue
        mapped = mapper(answer) if mapper else answer
        if mapped.strip():
            return mapped
    return ""


def resolve(
    question: Question,
    module_text: str,
    config: LLMConfig | list[LLMConfig],
    db_path: Path = DB_PATH,
    images: list[str] | None = None,
    configs: list[LLMConfig] | None = None,
) -> list[str] | None:
    if configs is None:
        configs = [config] if isinstance(config, LLMConfig) else list(config)
    picture_urls = images if images is not None else question.images
    prompt = question.stem
    if question.multi_value:
        prompt += "\nReturn the answers as a comma-separated list in slot or row order."
    if picture_urls:
        prompt += "\nUse the provided image or images."

    if module_text:
        answer = _ask_configs(prompt, configs, picture_urls, module_text)
        if answer.strip():
            result = split_answer(answer, question)
            _log_tier("1", question, result)
            return result

    from_database = lookup_answer(question.stem, db_path)
    if from_database:
        _log_tier("2", question, from_database)
        return from_database

    tier3_prompt = prompt
    choices = _lettered_choices(question)
    if choices:
        tier3_prompt += "\n" + choices
    choice = _ask_configs(
        tier3_prompt,
        configs,
        picture_urls,
        mapper=lambda text: _choice_answer(text, question),
    )
    if choice.strip():
        result = split_answer(choice, question)
        _log_tier("3", question, result)
        return result
    _log_tier("none", question, None)
    return None
