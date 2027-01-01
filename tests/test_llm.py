import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from dalms.llm import LLMAPIError, LLMError, LLMNetworkError, ask, load_llm_config, load_llm_configs


def write_config(tmp_path: Path, base_url: str = "") -> Path:
    path = tmp_path / "LLM.json"
    path.write_text(
        json.dumps(
            {
                "key": "test-key",
                "provider": "groq",
                "model": "qwen/qwen3.8-27b",
                "base_url": base_url,
            }
        ),
        encoding="utf-8",
    )
    return path


def test_load_llm_config_reads_saved_fields(tmp_path: Path) -> None:
    path = write_config(tmp_path, "https://api.example.com/v1")
    config = load_llm_config(path)

    assert config.key == "test-key"
    assert config.model == "qwen/qwen3.8-27b"
    assert config.base_url == "https://api.example.com/v1"


def test_load_llm_config_rejects_missing_model(tmp_path: Path) -> None:
    path = tmp_path / "LLM.json"
    path.write_text('{"key": "test-key", "provider": "groq"}', encoding="utf-8")

    with pytest.raises(LLMError, match="model"):
        load_llm_config(path)


def test_ask_sends_prompt_and_returns_the_answer(tmp_path: Path) -> None:
    captured: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            captured.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"choices": [{"message": {"content": "Paris"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = load_llm_config(write_config(tmp_path, f"http://127.0.0.1:{server.server_port}/v1"))
        assert ask("What is the capital of France?", config) == "Paris"
    finally:
        server.shutdown()
        thread.join()

    assert captured["model"] == "qwen/qwen3.8-27b"
    assert "What is the capital of France?" in json.dumps(captured["messages"])


def test_ask_includes_images_as_base64_data_urls(tmp_path: Path) -> None:
    captured: dict = {}
    image = tmp_path / "diagram.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + base64.b64decode("aGVsbG8="))

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            captured.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"choices": [{"message": {"content": "answer"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = load_llm_config(write_config(tmp_path, f"http://127.0.0.1:{server.server_port}/v1"))
        ask("Read this diagram", config, images=[image])
    finally:
        server.shutdown()
        thread.join()

    assert "data:image/png;base64," in json.dumps(captured["messages"])


def test_load_llm_configs_reads_primary_and_fallbacks(tmp_path: Path) -> None:
    path = write_config(tmp_path, "https://primary.test/v1")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["configs"] = [
        {
            "key": "fallback-key",
            "provider": "openai",
            "model": "gpt-4o-mini",
            "base_url": "https://api.openai.com/v1",
        }
    ]
    path.write_text(json.dumps(data), encoding="utf-8")

    configs = load_llm_configs(path)

    assert [config.key for config in configs] == ["test-key", "fallback-key"]
    assert [config.model for config in configs] == ["qwen/qwen3.8-27b", "gpt-4o-mini"]


def test_load_llm_configs_accepts_legacy_single_config(tmp_path: Path) -> None:
    configs = load_llm_configs(write_config(tmp_path, "https://api.example.com/v1"))

    assert len(configs) == 1
    assert configs[0].key == "test-key"


def test_load_llm_configs_rejects_invalid_fallback_entry(tmp_path: Path) -> None:
    path = write_config(tmp_path, "https://api.example.com/v1")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["configs"] = [{"key": ""}]
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(LLMError, match="key"):
        load_llm_configs(path)


def test_load_llm_configs_rejects_non_list_configs(tmp_path: Path) -> None:
    path = write_config(tmp_path, "https://api.example.com/v1")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["configs"] = "oops"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(LLMError, match="configs"):
        load_llm_configs(path)


def test_ask_maps_transport_failure_to_llm_network_error(tmp_path: Path) -> None:
    config = load_llm_config(write_config(tmp_path, "http://127.0.0.1:1/v1"))

    with pytest.raises(LLMNetworkError):
        ask("question", config)


def test_ask_maps_server_error_to_api_error_with_status(tmp_path: Path) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.send_response(503)
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = load_llm_config(write_config(tmp_path, f"http://127.0.0.1:{server.server_port}/v1"))
        with pytest.raises(LLMAPIError) as caught:
            ask("question", config)
    finally:
        server.shutdown()
        thread.join()

    assert caught.value.status == 503
    assert isinstance(caught.value, LLMError)


def test_ask_maps_http_errors_to_llm_error(tmp_path: Path) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.send_response(401)
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = load_llm_config(write_config(tmp_path, f"http://127.0.0.1:{server.server_port}/v1"))
        with pytest.raises(LLMError, match="401"):
            ask("question", config)
    finally:
        server.shutdown()
        thread.join()
