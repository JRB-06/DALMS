from pathlib import Path

from dalms.attempts import finish_quiz
from dalms.session import start_session

FIXTURE = Path(__file__).parent / "fixtures/attempt_page.html"


def test_finish_quiz_submits_when_auto_submit_is_on() -> None:
    session = start_session()
    try:
        session.page.goto(FIXTURE.resolve().as_uri())
        submitted = finish_quiz(session.page, auto_submit=True)
    finally:
        session.close()

    assert submitted is True


def test_finish_quiz_leaves_the_attempt_when_auto_submit_is_off() -> None:
    session = start_session()
    try:
        session.page.goto(FIXTURE.resolve().as_uri())
        submitted = finish_quiz(session.page, auto_submit=False)
        title = session.page.title()
    finally:
        session.close()

    assert submitted is False
    assert title == "Quiz attempt"
