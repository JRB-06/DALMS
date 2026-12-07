import base64
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dalms.llm_config import PROVIDER_DEFAULTS

LLM_CONFIG_PATH = Path(__file__).resolve().parent.parent / "key" / "LLM.json"


class LLMError(Exception):
    """The LLM is misconfigured or the request failed."""


@dataclass(frozen=True)
class LLMConfig:
    key: str
    provider: str
    model: str
    base_url: str


def load_llm_config(path: Path = LLM_CONFIG_PATH) -> LLMConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    key = str(data.get("key", "")).strip()
    if not key:
        raise LLMError("LLM key is empty")
    model = str(data.get("model", "")).strip()
    if not model:
        raise LLMError("LLM model is not configured")
    provider = str(data.get("provider", "")).strip()
    base_url = str(data.get("base_url", "")).strip() or PROVIDER_DEFAULTS.get(provider.lower(), "")
    if not base_url:
        raise LLMError("LLM base URL is not configured")
    return LLMConfig(key=key, provider=provider, model=model, base_url=base_url)


def _data_url(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    mime = "jpeg" if suffix in ("jpg", "jpeg") else "png"
    encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return f"data:image/{mime};base64,{encoded}"


def ask(question: str, config: LLMConfig, images: list[Path] | None = None, context: str = "") -> str:
    prompt = "Answer only, with no explanation.\n"
    if context:
        prompt += f"Context:\n{context}\n"
    prompt += f"Question:\n{question}"
    content: list[dict] = [{"type": "text", "text": prompt}]
    for image in images or []:
        content.append({"type": "image_url", "image_url": {"url": _data_url(image)}})
    payload = json.dumps(
        {"model": config.model, "messages": [{"role": "user", "content": content}], "temperature": 0}
    ).encode("utf-8")
    request = Request(
        config.base_url.rstrip("/") + "/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.key}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            body = json.loads(response.read())
    except HTTPError as error:
        details = error.read(400).decode("utf-8", errors="replace")
        raise LLMError(f"LLM request failed: {error.code}: {details}") from error
    except (URLError, OSError, json.JSONDecodeError) as error:
        raise LLMError(f"LLM request failed: {error}") from error
    try:
        return str(body["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as error:
        raise LLMError("LLM response had no answer") from error
