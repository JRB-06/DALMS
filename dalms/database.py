import csv
import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path("data/questions.db")

_QP_ESCAPE = re.compile(rb"=([0-9A-Fa-f]{2})")
_TRUNCATED_QP = re.compile(rb"(?<![0-9A-Fa-f=])((?:C2|C3|E2|F0)(?:=[0-9A-Fa-f]{2}){2,3})")


@dataclass
class BuildResult:
    inserted: int
    duplicates: int
    conflicts: int


def _decode_quoted_printable(text: str) -> str:
    data = _TRUNCATED_QP.sub(lambda match: b"=" + match.group(1), text.encode("utf-8"))

    def replace(match: re.Match[bytes]) -> bytes:
        byte = int(match.group(1), 16)
        return match.group(0) if byte < 0x80 else bytes([byte])

    decoded_bytes = _QP_ESCAPE.sub(replace, data)
    try:
        decoded = decoded_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return text
    if any(ord(char) < 32 and char not in "\r\n\t" for char in decoded):
        return text
    return decoded


def clean_text(value: str) -> str:
    text = _decode_quoted_printable(value.strip())
    for codec in ("cp1252", "latin-1"):
        try:
            repaired = text.encode(codec).decode("utf-8")
            if repaired != text:
                text = repaired
            break
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return re.sub(r"\s+", " ", text).strip()


def normalize_key(stem: str) -> str:
    text = unicodedata.normalize("NFKC", stem).lower()
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s*([^\w\s])\s*", r"\1", text)
    return text.strip(".,!?;:'\"()[]{}")


def build_database(csv_path: Path, db_path: Path) -> BuildResult:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    result = BuildResult(inserted=0, duplicates=0, conflicts=0)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS answers ("
            "stem_key TEXT PRIMARY KEY, stem TEXT NOT NULL, answer_json TEXT NOT NULL)"
        )
        with Path(csv_path).open(newline="", encoding="utf-8") as source:
            for row in csv.reader(source):
                if len(row) < 2:
                    continue
                answer = clean_text(row[0])
                stem = clean_text(row[1])
                if not answer or not stem:
                    continue
                if answer.lower() == "answer" and stem.lower().startswith("question"):
                    continue
                key = normalize_key(stem)
                if not key:
                    continue
                answer_json = json.dumps([answer], ensure_ascii=False)
                existing = connection.execute(
                    "SELECT answer_json FROM answers WHERE stem_key = ?", (key,)
                ).fetchone()
                if existing is not None:
                    result.duplicates += 1
                    if existing[0] != answer_json:
                        result.conflicts += 1
                    continue
                connection.execute(
                    "INSERT INTO answers (stem_key, stem, answer_json) VALUES (?, ?, ?)",
                    (key, stem, answer_json),
                )
                result.inserted += 1
    return result


def lookup_answer(stem: str, db_path: Path = DB_PATH) -> list[str] | None:
    db_path = Path(db_path)
    if not db_path.is_file():
        return None
    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            "SELECT answer_json FROM answers WHERE stem_key = ?",
            (normalize_key(stem),),
        ).fetchone()
    return json.loads(row[0]) if row else None


if __name__ == "__main__":
    result = build_database(Path("data/answers.csv"), DB_PATH)
    print(
        f"inserted {result.inserted} answers; "
        f"{result.duplicates} duplicate stems ({result.conflicts} conflicting)"
    )
