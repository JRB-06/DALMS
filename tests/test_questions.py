from collections import Counter
from pathlib import Path

from dalms.questions import fill_answer, read_questions
from dalms.session import start_session

ROOT = Path(__file__).resolve().parent.parent
TRAINING = ROOT / "docs/DALMS Training"
MIDTERM = TRAINING / "Midterm Exam_ Attempt review _ SEMESTRALEXAM 2612.html"
PREFINAL = TRAINING / "Prefinal Exam_ Attempt review _ SEMESTRALEXAM 2612.html"


def test_read_questions_from_midterm_review() -> None:
    session = start_session()
    try:
        session.page.goto(MIDTERM.resolve().as_uri(), wait_until="domcontentloaded")
        questions = read_questions(session.page)
    finally:
        session.close()

    assert len(questions) == 50
    assert Counter(question.type for question in questions) == Counter(
        {
            "multichoice": 17,
            "truefalse": 11,
            "match": 7,
            "gapselect": 6,
            "ddwtos": 5,
            "shortanswer": 4,
        }
    )
    assert questions[0].stem
    assert sum(bool(question.images) for question in questions) == 3


def test_read_questions_from_prefinal_review() -> None:
    session = start_session()
    try:
        session.page.goto(PREFINAL.resolve().as_uri(), wait_until="domcontentloaded")
        questions = read_questions(session.page)
    finally:
        session.close()

    assert len(questions) == 30
    assert "ddimageortext" in {question.type for question in questions}


def test_fill_answer_handles_scalar_and_select_types() -> None:
    page_path = Path(__file__).parent / "fixtures/attempt_form.html"
    session = start_session()
    try:
        session.page.goto(page_path.resolve().as_uri(), wait_until="domcontentloaded")
        questions = read_questions(session.page)
        fill_answer(questions[0], ["Paris"])
        fill_answer(questions[1], ["4"])
        fill_answer(questions[2], ["dog"])
        fill_answer(questions[3], ["1", "2"])
        checked = session.page.locator('input[type="radio"]:checked').count()
        text = session.page.locator('input[type="text"]').first.input_value()
        selected = session.page.locator("select").evaluate_all(
            "(nodes) => nodes.map(node => node.value)"
        )
    finally:
        session.close()

    assert checked == 1
    assert text == "4"
    assert selected == ["dog", "1", "2"]


def test_fill_answer_ignores_unmatched_options() -> None:
    page_path = Path(__file__).parent / "fixtures/attempt_form.html"
    session = start_session()
    try:
        session.page.goto(page_path.resolve().as_uri(), wait_until="domcontentloaded")
        question = read_questions(session.page)[3]
        filled = fill_answer(question, ["not an option", "2"])
        selected = session.page.locator("select").evaluate_all(
            "(nodes) => nodes.map(node => node.value)"
        )
    finally:
        session.close()

    assert filled is True
    assert selected[-1] == "2"


def test_paged_pages_expose_next_and_finish_controls() -> None:
    paged = ROOT / "docs/DALMS Training/PAGED training"
    session = start_session()
    try:
        session.page.goto(
            (paged / "Prelim Quiz 1 (page 1 of 10).html").resolve().as_uri(),
            wait_until="domcontentloaded",
        )
        first = read_questions(session.page)
        has_next = session.page.locator('input[type="submit"][value="Next page"]').count()
        session.page.goto(
            (paged / "Prelim Quiz 1 (page 10 of 10).html").resolve().as_uri(),
            wait_until="domcontentloaded",
        )
        finish = session.page.locator('input[type="submit"][value*="Finish attempt"]').count()
    finally:
        session.close()

    assert len(first) == 1
    assert first[0].type == "multichoice"
    assert has_next == 1
    assert finish == 1
    mock = Path(__file__).parent / "fixtures/mock_attempt.html"
    session = start_session()
    try:
        session.page.goto(mock.resolve().as_uri(), wait_until="domcontentloaded")
        questions = read_questions(session.page)
    finally:
        session.close()

    assert len(questions) == 10
    assert sum(bool(question.images) for question in questions) == 2
    match = next(question for question in questions if question.type == "match")
    assert "Binary Search" in match.stem


def test_fill_answer_matches_radio_labels_case_insensitively() -> None:
    page_path = Path(__file__).parent / "fixtures/attempt_form.html"
    session = start_session()
    try:
        session.page.goto(page_path.resolve().as_uri(), wait_until="domcontentloaded")
        question = read_questions(session.page)[0]
        filled = fill_answer(question, ["pArIs"])
    finally:
        session.close()

    assert filled is True


def test_multi_value_types_declare_slots() -> None:
    session = start_session()
    try:
        session.page.goto(MIDTERM.resolve().as_uri(), wait_until="domcontentloaded")
        questions = read_questions(session.page)
    finally:
        session.close()

    for question in questions:
        if question.type in ("gapselect", "ddwtos", "match"):
            assert question.slots >= 1
