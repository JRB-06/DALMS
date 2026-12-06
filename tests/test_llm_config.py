import json
from pathlib import Path

import pytest

from dalms import cli
from dalms.llm_config import configure_llm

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


def test_configure_llm_exit_cancels_without_saving(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "exit")
    path = tmp_path / "LLM.json"

    assert configure_llm(path) == 0
    assert not path.exists()
    assert "cancelled" in capsys.readouterr().out.lower()


def test_cli_llm_mode_skips_login(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "KEY_DIR", tmp_path)
    monkeypatch.setattr("builtins.input", lambda _: "exit")

    assert cli.main(["--llm"]) == 0
