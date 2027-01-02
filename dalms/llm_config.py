import getpass
import json
from pathlib import Path

PROVIDER_DEFAULTS = {
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
}


class LLMError(Exception):
    """The LLM is misconfigured or the request failed."""


class _Cancelled(Exception):
    pass


def _ask(prompt: str, hidden: bool = False) -> str:
    value = getpass.getpass(prompt) if hidden else input(prompt)
    if value.strip().lower() in ("exit", "quit"):
        raise _Cancelled
    return value.strip()


def _collect_config() -> dict[str, str] | None:
    provider = _ask("Provider: ")
    model = _ask("Model: ")
    key = _ask("API key: ", hidden=True)
    fallback = PROVIDER_DEFAULTS.get(provider.lower(), "")
    prompt = f"Base URL [{fallback or 'required'}]: " if fallback else "Base URL: "
    base_url = _ask(prompt) or fallback
    if not provider or not model or not key:
        print("Provider, model and API key are required.")
        return None
    if not base_url:
        print("Base URL is required for unknown providers.")
        return None
    return {"key": key, "provider": provider, "model": model, "base_url": base_url}


def _read_config_file(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise LLMError("--llm add requires a valid base LLM configuration (run --llm first)") from error
    if not isinstance(data, dict) or not str(data.get("key", "")).strip():
        raise LLMError("--llm add requires a valid base LLM configuration (run --llm first)")
    fallbacks = data.get("configs", [])
    if not isinstance(fallbacks, list):
        raise LLMError("--llm add requires a valid base LLM configuration (run --llm first)")
    return data


def configure_llm(path: Path) -> int:
    print("LLM setup. Type exit or quit at any prompt to cancel.")
    try:
        config = _collect_config()
        if config is None:
            return 1
        data = {}
        if path.is_file():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(existing, dict) and isinstance(existing.get("configs", []), list):
                    data = existing
            except (OSError, ValueError):
                pass
        data.update(config)
        Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print("LLM configuration saved.")
        return 0
    except (_Cancelled, EOFError, KeyboardInterrupt):
        print("LLM configuration cancelled.")
        return 0


def configure_llm_add(path: Path) -> int:
    """Append a fallback configuration; requires an existing primary config."""
    if not path.is_file():
        raise LLMError("--llm add requires a base LLM configuration (run --llm first)")
    data = _read_config_file(path)
    print("LLM fallback setup. Type exit or quit at any prompt to cancel.")
    try:
        config = _collect_config()
        if config is None:
            return 1
        data.setdefault("configs", []).append(config)
        Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print("LLM fallback configuration saved.")
        return 0
    except (_Cancelled, EOFError, KeyboardInterrupt):
        print("LLM configuration cancelled.")
        return 0
