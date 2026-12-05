from pathlib import Path

import pytest

from dalms.quizzes import Quiz, QuizSelectionError, list_quizzes, quiz_entries, select_quizzes
from dalms.session import start_session

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
COURSE_PAGE = ROOT / "docs/DALMS Training/Course_ UGRD-CS6204 Computer Architecture and Organization _ SEMESTRALEXAM 2612.html"


def test_quiz_entries_reads_the_real_course_page() -> None:
    session = start_session()
    try:
        session.page.goto(COURSE_PAGE.resolve().as_uri())
        entries = quiz_entries(session.page)
    finally:
        session.close()

    assert [name for name, _ in entries] == [
        "Prelim Exam",
        "Prelim Lab Exam",
        "Midterm Exam",
        "Midterm Lab Exam",
        "Prefinal Exam",
        "Prefinal Lab Exam",
        "Final Exam",
        "Final Lab Exam",
    ]


def test_quiz_entries_reads_the_grid_course_layout() -> None:
    session = start_session()
    try:
        session.page.goto((FIXTURES / "course_grid.html").resolve().as_uri())
        entries = quiz_entries(session.page)
    finally:
        session.close()

    assert [name for name, _ in entries] == ["Prelim Exam", "Midterm Exam"]


def test_list_quizzes_skips_locked_and_reads_attempts() -> None:
    session = start_session()
    try:
        session.page.goto((FIXTURES / "course.html").resolve().as_uri())
        quizzes = list_quizzes(session.page)
    finally:
        session.close()

    assert [quiz.name for quiz in quizzes] == ["Quiz One", "Quiz Two"]
    assert [quiz.remaining for quiz in quizzes] == [0, 1]


def test_select_quizzes_accepts_numbers_and_all() -> None:
    quizzes = [Quiz("A", "a", 1), Quiz("B", "b", 2)]

    assert select_quizzes(quizzes, "2,1") == [quizzes[1], quizzes[0]]
    assert select_quizzes(quizzes, "(1,2)") == quizzes
    assert select_quizzes(quizzes, "all") == quizzes


@pytest.mark.parametrize("answer", ["0", "3", "abc", "1,9", ""])
def test_select_quizzes_rejects_invalid_input(answer: str) -> None:
    quizzes = [Quiz("A", "a", 1), Quiz("B", "b", 2)]

    with pytest.raises(QuizSelectionError, match="invalid input"):
        select_quizzes(quizzes, answer)
