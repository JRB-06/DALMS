from pathlib import Path

from dalms.overview import format_overview, read_overview
from dalms.session import start_session

ROOT = Path(__file__).resolve().parent.parent
REVIEW = ROOT / "docs/DALMS Training/Prefinal Quiz 1_ Attempt review.html"


def test_read_overview_from_saved_attempt_review() -> None:
    session = start_session()
    try:
        session.page.goto(REVIEW.resolve().as_uri(), wait_until="domcontentloaded")
        overview = read_overview(session.page, "Prelim Quiz 1")
    finally:
        session.close()

    assert overview.quiz == "Prelim Quiz 1"
    assert overview.started == "Wednesday, 9 December 2026, 3:41 PM"
    assert overview.state == "finished"
    assert overview.completed == "Wednesday, 9 December 2026, 3:47 PM"
    assert overview.time_taken == "5 mins 35 secs"
    assert overview.marks == "10.00/10.00"
    assert overview.grade == "100.00/100.00"


def test_missing_values_render_as_question_marks() -> None:
    session = start_session()
    try:
        session.page.set_content("<h1>Attempt summary</h1>")
        overview = read_overview(session.page, "Unknown Quiz")
    finally:
        session.close()

    rendered = format_overview(overview)
    assert overview.marks == "?"
    assert rendered.count("?") >= 4
    assert "Unknown Quiz" in rendered


def test_failed_submission_marks_state_failed() -> None:
    session = start_session()
    try:
        session.page.set_content("<h1>Attempt summary</h1>")
        overview = read_overview(session.page, "Quiz", submitted=False)
    finally:
        session.close()

    assert overview.state == "failed"


def test_format_overview_labels_every_field() -> None:
    session = start_session()
    try:
        session.page.goto(REVIEW.resolve().as_uri(), wait_until="domcontentloaded")
        overview = read_overview(session.page, "Quiz")
    finally:
        session.close()

    rendered = format_overview(overview)
    for label in ("Started on", "State", "Completed on", "Time taken", "Marks", "Grade"):
        assert label in rendered
