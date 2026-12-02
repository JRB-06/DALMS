from pathlib import Path

import pytest

from dalms.keys import load_keys


def write_json(directory: Path, name: str, content: str) -> None:
    (directory / name).write_text(content, encoding="utf-8")


def test_load_keys_reads_filled_values(tmp_path: Path) -> None:
    write_json(tmp_path, "LLM.json", '{"key": "test-llm-value"}')
    write_json(tmp_path, "creds.json", '{"username": "test-user", "password": "test-pass"}')

    keys = load_keys(tmp_path)

    assert keys.llm_key == "test-llm-value"
    assert keys.username == "test-user"
    assert keys.password == "test-pass"


def test_load_keys_rejects_missing_file(tmp_path: Path) -> None:
    write_json(tmp_path, "LLM.json", '{"key": "test-llm-value"}')

    with pytest.raises(FileNotFoundError):
        load_keys(tmp_path)


def test_load_keys_rejects_empty_or_missing_field(tmp_path: Path) -> None:
    write_json(tmp_path, "LLM.json", '{"key": ""}')
    write_json(tmp_path, "creds.json", '{"username": "test-user"}')

    with pytest.raises(ValueError):
        load_keys(tmp_path)
