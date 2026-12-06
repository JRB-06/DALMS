import getpass
import json
from pathlib import Path

PROVIDER_DEFAULTS = {
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
}


class _Cancelled(Exception):
    pass


def _ask(prompt: str, hidden: bool = False) -> str:
    value = getpass.getpass(prompt) if hidden else input(prompt)
    if value.strip().lower() in ("exit", "quit"):
        raise _Cancelled
    return value.strip()


def configure_llm(path: Path) -> int:
    print("LLM setup. Type exit or quit at any prompt to cancel.")
    try:
        provider = _ask("Provider: ")
        model = _ask("Model: ")
        key = _ask("API key: ", hidden=True)
        default = PROVIDER_DEFAULTS.get(provider.lower(), "")
        prompt = f"Base URL [{default or 'required'}]: " if default else "Base URL: "
        base_url = _ask(prompt) or default
        if not provider or not model or not key:
            print("Provider, model and API key are required.")
            return 1
        if not base_url:
            print("Base URL is required for unknown providers.")
            return 1
        Path(path).write_text(
            json.dumps(
                {
                    "key": key,
                    "provider": provider,
                    "model": model,
                    "base_url": base_url,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print("LLM configuration saved.")
        return 0
    except (_Cancelled, EOFError, KeyboardInterrupt):
        print("LLM configuration cancelled.")
        return 0
