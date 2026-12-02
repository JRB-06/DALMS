import sqlite3
from pathlib import Path

from dalms.database import build_database, lookup_answer


def write_csv(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "answers.csv"
    path.write_text(content, encoding="utf-8")
    return path


def test_build_database_imports_cleaned_rows_and_skips_section_rows(tmp_path: Path) -> None:
    csv_path = write_csv(
        tmp_path,
        'Market Attractiveness,"In the Directional Policy Matrix, the vertical axis is defined as."\n'
        "Answer,Question / Item\n"
        ",Short Quiz 16\n"
        'TRUE,"X is a subset of Y âŠ†"\n',
    )
    db_path = tmp_path / "questions.db"

    inserted = build_database(csv_path, db_path)

    assert inserted == 2
    assert lookup_answer("In the Directional Policy Matrix, the vertical axis is defined as.", db_path) == [
        "Market Attractiveness"
    ]
    assert lookup_answer("X is a subset of Y ⊆", db_path) == ["TRUE"]
    assert lookup_answer("Short Quiz 16", db_path) is None


def test_lookup_answer_matches_normalized_stem(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, '4,"What is 2+2?"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert lookup_answer("what is 2 + 2", db_path) == ["4"]


def test_build_database_repairs_cp1252_mojibake(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'FALSE,"The Cartesian product A Ã— B"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    stored = sqlite3.connect(db_path).execute("SELECT stem FROM answers").fetchone()[0]
    assert stored == "The Cartesian product A × B"


def test_build_database_repairs_truncated_quoted_printable(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'symbol,"E2=88=8F designates the square root"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    stored = sqlite3.connect(db_path).execute("SELECT stem FROM answers").fetchone()[0]
    assert stored == "∏ designates the square root"


def test_build_database_repairs_quoted_printable_next_to_unicode(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'TRUE,"Identity Laws state that A∪=E2=88=85=A"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    stored = sqlite3.connect(db_path).execute("SELECT stem FROM answers").fetchone()[0]
    assert stored == "Identity Laws state that A∪∅=A"


def test_lookup_answer_returns_none_for_unknown_stem(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, '4,"What is 2+2?"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert lookup_answer("something never seen", db_path) is None
