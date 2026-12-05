from pathlib import Path

import pytest

from dalms import cli

FIXTURES = Path(__file__).parent / "fixtures"


def write_keys(tmp_path: Path, username: str, password: str) -> None:
    (tmp_path / "LLM.json").write_text('{"key": "test-key"}', encoding="utf-8")
    (tmp_path / "creds.json").write_text(
        f'{{"username": "{username}", "password": "{password}"}}', encoding="utf-8"
    )


def test_cli_logs_in_selects_a_course_and_all_quizzes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "all"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "Full Test Course 1" in output
    assert "1. Quiz One" in output
    assert "remaining: 0" in output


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


def test_cli_stops_on_an_invalid_quiz_number(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    write_keys(tmp_path, "test-user", "test-pass")
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    answers = iter(["1", "9"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    exit_code = cli.main(["--url", (FIXTURES / "login.html").as_uri()])

    assert exit_code == 1
    assert "invalid input" in capsys.readouterr().err


def test_cli_requires_the_url_flag(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli.main([])

    assert exit_code == 2
    assert "--url" in capsys.readouterr().err
