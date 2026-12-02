import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Keys:
    llm_key: str
    username: str
    password: str


def _read_field(path: Path, field: str) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path.name}: '{field}' must be a non-empty string")
    return value


def load_keys(directory: Path) -> Keys:
    llm_path = Path(directory) / "LLM.json"
    creds_path = Path(directory) / "creds.json"
    for path in (llm_path, creds_path):
        if not path.is_file():
            raise FileNotFoundError(f"missing key file: {path}")
    return Keys(
        llm_key=_read_field(llm_path, "key"),
        username=_read_field(creds_path, "username"),
        password=_read_field(creds_path, "password"),
    )
