from pathlib import Path

from dalms import resolver
from dalms.database import normalize_key
from dalms.llm import LLMConfig
from dalms.questions import Question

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
            raise resolver.LLMError("temporary failure")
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


def test_skip_not_guess_when_all_tiers_fail(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    db = tmp_path / "answers.db"
    import sqlite3

    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )

    assert resolver.resolve(question(), "module text", CONFIG, db_path=db) is None
