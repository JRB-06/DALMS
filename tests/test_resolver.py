from pathlib import Path

import pytest

from dalms import resolver
from dalms.database import normalize_key
from dalms.llm import LLMAPIError, LLMConfig, LLMNetworkError
from dalms.questions import Question
from dalms.reliability import NETWORK_TIMEOUT, RecoveryTimeout

CONFIG = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")


def question(qtype: str = "shortanswer", stem: str = "What is 2+2?") -> Question:
    return Question(
        type=qtype,
        stem=stem,
        options=[],
        slots=1,
        images=[],
        locator=None,  # type: ignore[arg-type]
    )


def choice_question() -> Question:
    return Question(
        type="multichoice",
        stem="What is 2+2?",
        options=["1", "2", "3"],
        slots=1,
        images=[],
        locator=None,  # type: ignore[arg-type]
    )


def test_tier_one_uses_modules_when_present(monkeypatch) -> None:
    calls = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        calls.append((text, context))
        return "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)

    assert resolver.resolve(question(), "module text", CONFIG) == ["4"]
    assert calls[0][1] == "module text"
    assert "What is 2+2?" in calls[0][0]


def test_tier_two_uses_database_when_module_tier_has_no_answer(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    db = tmp_path / "answers.db"
    import sqlite3

    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
        connection.execute(
            "INSERT INTO answers VALUES (?, ?, ?)", (normalize_key("What is 2+2?"), "What is 2+2?", '["4"]')
        )

    assert resolver.resolve(question(), "module text", CONFIG, db_path=db) == ["4"]


def test_tier_three_uses_llm_alone_when_database_misses(monkeypatch, tmp_path: Path) -> None:
    calls = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        calls.append(context)
        return "" if context else "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    db = tmp_path / "answers.db"
    import sqlite3

    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )

    assert resolver.resolve(question(), "module text", CONFIG, db_path=db) == ["4"]
    assert calls == ["module text", ""]


def test_debug_log_reports_which_tier_answered(monkeypatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "4")
    monkeypatch.setenv("DALMS_DEBUG", "1")

    resolver.resolve(question(), "module text", CONFIG, db_path=tmp_path / "none.db")

    assert "[tier:1]" in capsys.readouterr().out


def test_multi_value_prompt_asks_for_a_comma_separated_list(monkeypatch, tmp_path: Path) -> None:
    captured = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        captured.append(text)
        return "1,2"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    multi = Question(
        type="match", stem="Match them", options=[], slots=2, images=[], locator=None  # type: ignore[arg-type]
    )

    assert resolver.resolve(multi, "", CONFIG, db_path=tmp_path / "none.db") == ["1", "2"]
    assert "comma" in captured[0].lower()


def test_failed_llm_step_is_retried(monkeypatch, tmp_path: Path) -> None:
    attempts = []

    def flaky_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        attempts.append(context)
        if len(attempts) < 3:
            raise LLMAPIError(429, "temporary rate limit")
        return "4"

    monkeypatch.setattr(resolver, "ask", flaky_ask)
    db = tmp_path / "answers.db"
    import sqlite3

    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )

    assert resolver.resolve(question(), "", CONFIG, db_path=db) == ["4"]
    assert len(attempts) == 3


def test_tier_three_prompt_lists_choices_with_letters(monkeypatch, tmp_path: Path) -> None:
    prompts = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        prompts.append((text, context))
        return "" if context else "B"

    monkeypatch.setattr(resolver, "ask", fake_ask)

    assert resolver.resolve(choice_question(), "module text", CONFIG, db_path=tmp_path / "none.db") == ["2"]
    assert len(prompts) == 2
    assert "A. 1" not in prompts[0][0]
    assert "A. 1" in prompts[1][0]
    assert "B. 2" in prompts[1][0]
    assert prompts[1][1] == ""


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("B", ["2"]),
        ("b", ["2"]),
        ("B.", ["2"]),
        ("B. 2", ["2"]),
        ("(b)", ["2"]),
        ("Answer: B", ["2"]),
        ("2", ["2"]),
        ("four", ["four"]),
        ("D", None),
        ("A good answer is B", None),
        ("A: B", None),
        ("I think B", None),
        ("It's B", ["It's B"]),
        ("The answer is B", ["The answer is B"]),
    ],
)
def test_tier_three_maps_letter_and_text_answers_to_a_choice(
    monkeypatch, tmp_path: Path, reply: str, expected: list[str] | None
) -> None:
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: reply)

    assert resolver.resolve(choice_question(), "", CONFIG, db_path=tmp_path / "none.db") == expected


@pytest.mark.parametrize(
    "reply, expected",
    [("B", ["Los Angeles"]), ("b", ["Los Angeles"]), ("los angeles", ["Los Angeles"]), ("B. Los Angeles", ["Los Angeles"])],
)
def test_multiword_choice_text_maps_back_to_the_option(
    monkeypatch, tmp_path: Path, reply: str, expected: list[str]
) -> None:
    question = Question(
        type="multichoice",
        stem="Which city?",
        options=["New York", "Los Angeles", "San Francisco"],
        slots=1,
        images=[],
        locator=None,  # type: ignore[arg-type]
    )
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: reply)

    assert resolver.resolve(question, "", CONFIG, db_path=tmp_path / "none.db") == expected


def test_non_choice_prompts_stay_letter_free(monkeypatch, tmp_path: Path) -> None:
    prompts = []
    monkeypatch.setattr(
        resolver,
        "ask",
        lambda text, config, images=None, context="": (prompts.append(text) or "4"),
    )
    multi = Question(
        type="match", stem="Match them", options=[], slots=2, images=[], locator=None  # type: ignore[arg-type]
    )

    resolver.resolve(question("truefalse"), "", CONFIG, db_path=tmp_path / "none.db")
    resolver.resolve(multi, "", CONFIG, db_path=tmp_path / "none.db")

    assert len(prompts) == 2
    assert all("A. " not in prompt for prompt in prompts)


def test_network_error_retries_the_same_tier_until_it_recovers(monkeypatch) -> None:
    calls = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        calls.append(context)
        if len(calls) < 3:
            raise LLMNetworkError("connection reset")
        return "4"

    def fake_wait(predicate, seconds, **kwargs) -> None:
        assert seconds == NETWORK_TIMEOUT
        for _ in range(5):
            if predicate():
                return
        raise AssertionError("network never recovered")

    monkeypatch.setattr(resolver, "ask", fake_ask)

    answer = resolver.ask_with_retry("What is 2+2?", CONFIG, [], wait=fake_wait, sleep=lambda _: None)

    assert answer == "4"
    assert len(calls) == 3


def test_network_deadline_raises_recovery_timeout(monkeypatch) -> None:
    def fake_ask(*args, **kwargs) -> str:
        raise LLMNetworkError("offline")

    def fake_wait(predicate, seconds, **kwargs) -> None:
        raise RecoveryTimeout(f"not recovered within {seconds}s")

    monkeypatch.setattr(resolver, "ask", fake_ask)

    with pytest.raises(RecoveryTimeout, match=str(NETWORK_TIMEOUT)):
        resolver.ask_with_retry("question", CONFIG, [], wait=fake_wait, sleep=lambda _: None)


def test_rate_limit_error_is_retried(monkeypatch) -> None:
    calls = []

    def fake_ask(*args, **kwargs) -> str:
        calls.append(1)
        if len(calls) == 1:
            raise LLMAPIError(429, "rate limited")
        return "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)

    assert resolver.ask_with_retry("question", CONFIG, [], sleep=lambda _: None) == "4"
    assert len(calls) == 2


def test_auth_error_is_not_retried(monkeypatch) -> None:
    calls = []

    def fake_ask(*args, **kwargs) -> str:
        calls.append(1)
        raise LLMAPIError(401, "bad key")

    monkeypatch.setattr(resolver, "ask", fake_ask)

    assert resolver.ask_with_retry("question", CONFIG, []) == ""
    assert len(calls) == 1


def test_api_error_during_network_recovery_does_not_escape(monkeypatch) -> None:
    calls = []

    def fake_ask(*args, **kwargs) -> str:
        calls.append(1)
        if len(calls) == 1:
            raise LLMNetworkError("offline")
        if len(calls) == 2:
            raise LLMAPIError(429, "rate limited")
        return "4"

    def fake_wait(predicate, seconds, **kwargs) -> None:
        assert predicate() is False
        assert predicate() is True

    monkeypatch.setattr(resolver, "ask", fake_ask)

    assert resolver.ask_with_retry("question", CONFIG, [], wait=fake_wait, sleep=lambda _: None) == "4"


def test_debug_names_the_llm_error_class(monkeypatch, capsys) -> None:
    monkeypatch.setenv("DALMS_DEBUG", "1")
    attempts = []

    def fake_ask(*args, **kwargs) -> str:
        attempts.append(1)
        if len(attempts) == 1:
            raise LLMNetworkError("offline")
        return "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)

    resolver.ask_with_retry("question", CONFIG, [], wait=lambda p, s, **k: p(), sleep=lambda _: None)

    assert "LLMNetworkError" in capsys.readouterr().out


def test_primary_failure_falls_back_to_the_second_config(monkeypatch, tmp_path: Path) -> None:
    used = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        used.append(config.key)
        if config.key == "primary":
            raise LLMAPIError(401, "bad key")
        return "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    configs = [
        LLMConfig(key="primary", provider="groq", model="m", base_url="http://a/v1"),
        LLMConfig(key="fallback", provider="openai", model="m", base_url="http://b/v1"),
    ]

    assert resolver.resolve(question(), "", configs[0], db_path=tmp_path / "none.db", configs=configs) == ["4"]
    assert used == ["primary", "fallback"]


def test_network_timeout_falls_back_to_next_config(monkeypatch, tmp_path: Path) -> None:
    from dalms.reliability import RecoveryTimeout

    used = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        used.append(config.key)
        if config.key == "primary":
            raise LLMNetworkError("offline")
        return "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)

    def fake_wait(predicate, seconds, **kwargs) -> None:
        raise RecoveryTimeout("offline for 5 min")

    monkeypatch.setattr(resolver, "wait_until", fake_wait)
    configs = [
        LLMConfig(key="primary", provider="groq", model="m", base_url="http://a/v1"),
        LLMConfig(key="fallback", provider="openai", model="m", base_url="http://b/v1"),
    ]

    assert resolver.resolve(question(), "", configs[0], db_path=tmp_path / "none.db", configs=configs) == ["4"]
    assert used == ["primary", "fallback"]


def test_empty_primary_answer_falls_back_to_next_config(monkeypatch, tmp_path: Path) -> None:
    used = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        used.append(config.key)
        return "4" if config.key == "fallback" else ""

    monkeypatch.setattr(resolver, "ask", fake_ask)
    configs = [
        LLMConfig(key="primary", provider="groq", model="m", base_url="http://a/v1"),
        LLMConfig(key="fallback", provider="openai", model="m", base_url="http://b/v1"),
    ]

    assert resolver.resolve(question(), "", configs[0], db_path=tmp_path / "none.db", configs=configs) == ["4"]
    assert used == ["primary", "fallback"]


def test_tier_one_also_uses_fallbacks(monkeypatch, tmp_path: Path) -> None:
    used = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        used.append((config.key, context))
        if config.key == "primary":
            raise LLMAPIError(401, "bad key")
        return "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    configs = [
        LLMConfig(key="primary", provider="groq", model="m", base_url="http://a/v1"),
        LLMConfig(key="fallback", provider="openai", model="m", base_url="http://b/v1"),
    ]

    assert resolver.resolve(question(), "module text", configs[0], db_path=tmp_path / "none.db", configs=configs) == ["4"]
    assert used == [("primary", "module text"), ("fallback", "module text")]


def test_unmapped_letter_falls_back_to_next_config(monkeypatch, tmp_path: Path) -> None:
    used = []

    def fake_ask(text: str, config: LLMConfig, images=None, context: str = "") -> str:
        used.append(config.key)
        return "D" if config.key == "primary" else "B"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    configs = [
        LLMConfig(key="primary", provider="groq", model="m", base_url="http://a/v1"),
        LLMConfig(key="fallback", provider="openai", model="m", base_url="http://b/v1"),
    ]

    assert resolver.resolve(choice_question(), "", configs[0], db_path=tmp_path / "none.db", configs=configs) == ["2"]
    assert used == ["primary", "fallback"]


def test_skip_not_guess_when_all_configs_fail(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    configs = [
        LLMConfig(key="primary", provider="groq", model="m", base_url="http://a/v1"),
        LLMConfig(key="fallback", provider="openai", model="m", base_url="http://b/v1"),
    ]

    assert resolver.resolve(question(), "", configs[0], db_path=tmp_path / "none.db", configs=configs) is None


def test_skip_not_guess_when_all_tiers_fail(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    db = tmp_path / "answers.db"
    import sqlite3

    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )

    assert resolver.resolve(question(), "module text", CONFIG, db_path=db) is None
