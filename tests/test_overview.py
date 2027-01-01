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


def test_error_skip_state_is_reported_in_the_overview() -> None:
    session = start_session()
    try:
        session.page.set_content("<h1>Attempt summary</h1>")
        overview = read_overview(session.page, "Quiz", state="(skipped: error)")
    finally:
        session.close()

    assert overview.state == "(skipped: error)"
    assert "State: (skipped: error)" in format_overview(overview)


def test_reads_marks_and_grade_from_the_grade_out_of_line() -> None:
    session = start_session()
    try:
        session.page.set_content(
            "<pre>Started on\tSaturday, 2 January 2027, 2:55 AM\n"
            "State\tFinished\n"
            "Completed on\tSaturday, 2 January 2027, 2:58 AM\n"
            "Time taken\t2 mins 25 secs\n"
            "Grade\t17.00 out of 20.00 (85%)</pre>"
        )
        overview = read_overview(session.page, "Prelim Quiz 2")
    finally:
        session.close()

    assert overview.marks == "17.00/20.00"
    assert overview.grade == "85.00/100.00"
    assert overview.state == "finished"


def test_debug_output_reports_every_overview_field(monkeypatch, capsys) -> None:
    monkeypatch.setenv("DALMS_DEBUG", "1")
    session = start_session()
    try:
        session.page.set_content(
            "<pre>Started on\tMonday\nState\tfinished\nCompleted on\tTuesday\n"
            "Time taken\t1 min\nMarks\t5.00/10.00\nGrade\t50.00/100.00</pre>"
        )
        overview = read_overview(session.page, "Quiz", submitted=True)
    finally:
        session.close()
    output = capsys.readouterr().out
    for label in ("[overview:page]", "[overview:lines]", "[overview:raw]", "[overview:final]"):
        assert label in output
    for field in ("started", "completed", "time_taken", "marks", "state"):
        assert field in output
    assert overview.grade == "50.00/100.00"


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
