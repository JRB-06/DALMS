import json
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError

from dalms import cli
from dalms.attempts import QuizResult, SubmissionState
from dalms.quizzes import Quiz
from dalms.reliability import RecoveryTimeout

FIXTURES = Path(__file__).parent / "fixtures"


def write_keys(tmp_path: Path, username: str, password: str) -> None:
    (tmp_path / "LLM.json").write_text(
        json.dumps(
            {
                "key": "test-key",
                "provider": "groq",
                "model": "qwen/qwen3.8-27b",
                "base_url": "https://api.groq.com/openai/v1",
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "creds.json").write_text(
        f'{{"username": "{username}", "password": "{password}"}}', encoding="utf-8"
    )


def test_cli_logs_in_selects_a_course_and_all_quizzes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "2", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "Full Test Course 1" in output
    assert "1. Quiz One" in output
    assert "remaining: 1" in output


def test_cli_stops_on_an_invalid_course_number(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: "9")

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 1
    assert "invalid input" in capsys.readouterr().err


def test_cli_stops_on_bad_credentials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "wrong")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 1
    assert "invalid credentials" in capsys.readouterr().err


def test_cli_accepts_run_parameter_flags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "2", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(
        ["--url", (FIXTURES / "login.html").as_uri(), "--attempt", "1", "--auto"]
    )

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "Attempts: 1" in output
    assert "Auto-submit: on" in output


def test_cli_stops_when_attempt_count_exceeds_remaining(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "2", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(
        ["--url", (FIXTURES / "login.html").as_uri(), "--attempt", "5"]
    )

    assert exit_code == 1
    assert "remaining attempts" in capsys.readouterr().err


def test_cli_stops_on_an_invalid_quiz_number(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "9", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 1
    assert "invalid input" in capsys.readouterr().err


def test_cli_cancel_terminates_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "2", "n"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "Program terminated." in output
    assert output.count("My courses") == 1
    assert "Run confirmed" not in output


def test_cli_prints_overview_after_an_auto_submitted_quiz(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "2", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri(), "--auto"])

    assert exit_code == 0
    assert "Quiz Two - Overview" in capsys.readouterr().out


def test_cli_skips_overview_when_auto_submit_is_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "2", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 0
    assert "Overview" not in capsys.readouterr().out


def test_cli_continues_after_a_quiz_hits_a_recovery_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "all", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(
        cli,
        "list_quizzes",
        lambda page: [Quiz("First", "first.html", 1), Quiz("Second", "second.html", 1)],
    )
    runs = []

    def fake_run_quiz(page, quiz, config, module_text, **kwargs) -> QuizResult:
        runs.append(quiz.name)
        if len(runs) == 1:
            raise RecoveryTimeout("network unavailable for 5 min")
        return QuizResult(answered=1, skipped=0, state=SubmissionState.SUBMITTED, score=100.0)

    monkeypatch.setattr(cli, "run_quiz", fake_run_quiz)

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri(), "--auto"])

    assert exit_code == 0
    assert len(runs) == 2
    output = capsys.readouterr().out
    assert "(skipped: error)" in output


def test_cli_reports_skip_even_if_the_overview_page_is_broken(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "all", "y"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(
        cli,
        "list_quizzes",
        lambda page: [Quiz("Only", "only.html", 1)],
    )

    def fake_run_quiz(*args, **kwargs):
        raise RecoveryTimeout("LMS unreachable")

    def broken_overview(*args, **kwargs):
        raise PlaywrightError("body unavailable")

    monkeypatch.setattr(cli, "run_quiz", fake_run_quiz)
    monkeypatch.setattr(cli, "read_overview", broken_overview)

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri(), "--auto"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "State: (skipped: error)" in output
    assert "Marks: ?" in output


def test_cli_requires_the_url_flag(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli.main([])

    assert exit_code == 2
    assert "--url" in capsys.readouterr().err
