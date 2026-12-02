import csv
import json
import quopri
import re
import sqlite3
from pathlib import Path

DB_PATH = Path("data/questions.db")

_QUOTED_PRINTABLE = re.compile(r"=[0-9A-Fa-f]{2}")
_TRUNCATED_QP = re.compile(r"(?<![0-9A-Fa-f=])([0-9A-Fa-f]{2}(?:=[0-9A-Fa-f]{2}){2})")


def clean_text(value: str) -> str:
    text = value.strip()
    text = _TRUNCATED_QP.sub(r"=\1", text)
    if _QUOTED_PRINTABLE.search(text):
        try:
            text = quopri.decodestring(text.encode("utf-8")).decode("utf-8")
        except (UnicodeError, ValueError):
            pass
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
    return re.sub(r"[^a-z0-9]+", " ", stem.lower()).strip()


def build_database(csv_path: Path, db_path: Path) -> int:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    inserted = 0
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
                cursor = connection.execute(
                    "INSERT OR IGNORE INTO answers (stem_key, stem, answer_json) VALUES (?, ?, ?)",
                    (key, stem, answer_json),
                )
                inserted += max(cursor.rowcount, 0)
    return inserted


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
    source = Path("data/answers.csv")
    print(f"inserted {build_database(source, DB_PATH)} answers")
