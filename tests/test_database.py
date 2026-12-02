import sqlite3
from pathlib import Path

from dalms.database import build_database, lookup_answer


def write_csv(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "answers.csv"
    path.write_text(content, encoding="utf-8")
    return path


def stored_stems(db_path: Path) -> list[str]:
    return [row[0] for row in sqlite3.connect(db_path).execute("SELECT stem FROM answers")]


def test_build_database_imports_cleaned_rows_and_skips_section_rows(tmp_path: Path) -> None:
    csv_path = write_csv(
        tmp_path,
        'Market Attractiveness,"In the Directional Policy Matrix, the vertical axis is defined as."\n'
        "Answer,Question / Item\n"
        ",Short Quiz 16\n"
        'TRUE,"X is a subset of Y âŠ†"\n',
    )
    db_path = tmp_path / "questions.db"

    result = build_database(csv_path, db_path)

    assert result.inserted == 2
    assert lookup_answer("In the Directional Policy Matrix, the vertical axis is defined as.", db_path) == [
        "Market Attractiveness"
    ]
    assert lookup_answer("X is a subset of Y ⊆", db_path) == ["TRUE"]
    assert lookup_answer("Short Quiz 16", db_path) is None


def test_build_database_preserves_literal_equals_digits(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, '2,"Find R if V=10 and I=2."\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert stored_stems(db_path) == ["Find R if V=10 and I=2."]
    assert lookup_answer("Find R if V=10 and I=2.", db_path) == ["2"]


def test_build_database_decodes_utf8_escapes_but_not_ascii_equals(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'sí,"ba=C3=B1o and 60=C2=B0 but V=10"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert stored_stems(db_path) == ["baño and 60° but V=10"]


def test_build_database_repairs_cp1252_mojibake(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'FALSE,"The Cartesian product A Ã— B"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert stored_stems(db_path) == ["The Cartesian product A × B"]


def test_build_database_repairs_truncated_quoted_printable(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'symbol,"E2=88=8F designates the square root"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert stored_stems(db_path) == ["∏ designates the square root"]


def test_build_database_repairs_quoted_printable_next_to_unicode(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, 'TRUE,"Identity Laws state that A∪=E2=88=85=A"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert stored_stems(db_path) == ["Identity Laws state that A∪∅=A"]


def test_normalized_stem_keeps_distinct_operators(tmp_path: Path) -> None:
    csv_path = write_csv(
        tmp_path,
        '7x-5,"Evaluate (f+g)(x)"\n'
        '7x+5,"Evaluate (f-g)(x)"\n',
    )
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert lookup_answer("Evaluate (f+g)(x)", db_path) == ["7x-5"]
    assert lookup_answer("Evaluate (f-g)(x)", db_path) == ["7x+5"]


def test_build_database_reports_conflicting_duplicate_answers(tmp_path: Path) -> None:
    csv_path = write_csv(
        tmp_path,
        'first,"Which statement is true?"\n'
        'second,"Which statement is true?"\n',
    )
    db_path = tmp_path / "questions.db"

    result = build_database(csv_path, db_path)

    assert (result.inserted, result.duplicates, result.conflicts) == (1, 1, 1)
    assert lookup_answer("Which statement is true?", db_path) == ["first"]


def test_lookup_answer_matches_normalized_stem(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, '4,"What is 2+2?"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert lookup_answer("what is 2 + 2", db_path) == ["4"]


def test_lookup_answer_returns_none_for_unknown_stem(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, '4,"What is 2+2?"\n')
    db_path = tmp_path / "questions.db"
    build_database(csv_path, db_path)

    assert lookup_answer("something never seen", db_path) is None
