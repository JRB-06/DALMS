import json
from pathlib import Path

import pytest

from dalms import cli
from dalms.llm_config import configure_llm, configure_llm_add

PROVIDER_DEFAULTS = {"groq": "https://api.groq.com/openai/v1"}


def test_configure_llm_writes_provider_model_key_and_base_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    answers = iter(["groq", "qwen/qwen3.8-27b", "https://api.groq.com/openai/v1"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr("getpass.getpass", lambda _: "test-secret")
    path = tmp_path / "LLM.json"

    assert configure_llm(path) == 0
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved == {
        "key": "test-secret",
        "provider": "groq",
        "model": "qwen/qwen3.8-27b",
        "base_url": "https://api.groq.com/openai/v1",
    }
    assert "test-secret" not in capsys.readouterr().out


def test_configure_llm_overwrites_blank_template_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "LLM.json"
    path.write_text('{"key": ""}', encoding="utf-8")
    answers = iter(["Gemini", "gemini-3.5-flash-lite", "https://generativelanguage.googleapis.com/v1beta/openai/"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr("getpass.getpass", lambda _: "test-secret")

    assert configure_llm(path) == 0
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["key"] == "test-secret"
    assert saved["provider"] == "Gemini"


def test_configure_llm_overwrites_corrupt_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "LLM.json"
    path.write_text("{bad json", encoding="utf-8")
    answers = iter(["Gemini", "gemini-3.5-flash-lite", "https://generativelanguage.googleapis.com/v1beta/openai/"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr("getpass.getpass", lambda _: "test-secret")

    assert configure_llm(path) == 0
    assert json.loads(path.read_text(encoding="utf-8"))["key"] == "test-secret"


def test_configure_llm_exit_cancels_without_saving(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "exit")
    path = tmp_path / "LLM.json"

    assert configure_llm(path) == 0
    assert not path.exists()
    assert "cancelled" in capsys.readouterr().out.lower()


def test_configure_llm_add_appends_a_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "LLM.json"
    path.write_text(
        json.dumps(
            {
                "key": "primary-key",
                "provider": "groq",
                "model": "primary-model",
                "base_url": "https://api.groq.com/openai/v1",
            }
        ),
        encoding="utf-8",
    )
    answers = iter(["openai", "gpt-4o-mini", "https://api.openai.com/v1"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr("getpass.getpass", lambda _: "fallback-secret")

    assert configure_llm_add(path) == 0

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["key"] == "primary-key"
    assert saved["configs"] == [
        {
            "key": "fallback-secret",
            "provider": "openai",
            "model": "gpt-4o-mini",
            "base_url": "https://api.openai.com/v1",
        }
    ]
    assert "fallback-secret" not in capsys.readouterr().out


@pytest.mark.parametrize("content", ["", "{bad json", "[]", "null", '{"key": "k", "configs": "oops"}'])
def test_configure_llm_add_rejects_corrupt_base_config(tmp_path: Path, content: str) -> None:
    path = tmp_path / "LLM.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(Exception):
        configure_llm_add(path)


def test_configure_llm_preserves_existing_fallbacks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "LLM.json"
    path.write_text(
        json.dumps(
            {
                "key": "old-key",
                "provider": "groq",
                "model": "old-model",
                "base_url": "https://api.groq.com/openai/v1",
                "configs": [{"key": "fb", "provider": "openai", "model": "m", "base_url": "https://api.openai.com/v1"}],
            }
        ),
        encoding="utf-8",
    )
    answers = iter(["groq", "new-model", "https://api.groq.com/openai/v1"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr("getpass.getpass", lambda _: "new-key")

    assert configure_llm(path) == 0

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["key"] == "new-key"
    assert saved["model"] == "new-model"
    assert saved["configs"][0]["key"] == "fb"


def test_configure_llm_add_requires_a_base_config(tmp_path: Path) -> None:
    with pytest.raises(Exception, match="base"):
        configure_llm_add(tmp_path / "LLM.json")


def test_cli_llm_add_mode_skips_login(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "LLM.json").write_text(
        json.dumps({"key": "k", "provider": "groq", "model": "m", "base_url": "http://x/v1"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: "exit")

    assert cli.main(["--llm", "add"]) == 0


def test_cli_llm_add_without_base_prints_a_clean_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)

    assert cli.main(["--llm", "add"]) == 1
    assert "base" in capsys.readouterr().err.lower()


def test_cli_llm_mode_skips_login(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: "exit")

    assert cli.main(["--llm"]) == 0
