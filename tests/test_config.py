from pathlib import Path

import pytest

from dalms.config import ConfigError, RunConfig, build_config
from dalms.modules import ModuleError, load_module_text
from dalms.quizzes import Quiz


def write_pdf(path: Path, text: str) -> None:
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        pdf += f"{offset:010d} 00000 n \n".encode()
    pdf += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    path.write_bytes(pdf)


def test_load_module_text_extracts_pdf_text(tmp_path: Path) -> None:
    pdf = tmp_path / "module.pdf"
    write_pdf(pdf, "Context module text")

    assert "Context module text" in load_module_text([pdf])


def test_load_module_text_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ModuleError, match="module not found"):
        load_module_text([tmp_path / "missing.pdf"])


def test_build_config_uses_flags_and_validates_attempts(tmp_path: Path) -> None:
    pdf = tmp_path / "module.pdf"
    write_pdf(pdf, "Context module text")
    quizzes = [Quiz("A", "a", 2), Quiz("B", "b", 1)]

    config = build_config(attempts=1, module_paths=[pdf], auto_submit=True, quizzes=quizzes)

    assert config.attempts == 1
    assert config.auto_submit is True
    assert "Context module text" in config.module_text
    assert isinstance(config, RunConfig)

    with pytest.raises(ConfigError, match="remaining attempts"):
        build_config(attempts=2, module_paths=[], auto_submit=False, quizzes=quizzes)
    with pytest.raises(ConfigError, match="attempt count"):
        build_config(attempts=0, module_paths=[], auto_submit=False, quizzes=quizzes)
