from pathlib import Path

from pypdf import PdfReader


class ModuleError(Exception):
    """A context module could not be read."""


def load_module_text(paths: list[Path]) -> str:
    texts = []
    for path in paths:
        path = Path(path)
        if not path.is_file():
            raise ModuleError(f"module not found: {path}")
        texts.append("\n".join(page.extract_text() or "" for page in PdfReader(path).pages))
    return "\n\n".join(text for text in texts if text.strip())
