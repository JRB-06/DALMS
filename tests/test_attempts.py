import json
import sqlite3
import threading

import pytest
from playwright.sync_api import Error as PlaywrightError
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from dalms import attempts, resolver
from dalms.attempts import SubmissionState, finish_quiz, run_quiz
from dalms.llm import LLMConfig
from dalms.reliability import LMS_TIMEOUT, RecoveryTimeout
from dalms.quizzes import Quiz
from dalms.session import start_session

FIXTURES = Path(__file__).parent / "fixtures"

FIXTURE = Path(__file__).parent / "fixtures/attempt_page.html"


def test_run_quiz_starts_an_attempt_from_the_overview_page(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Overview", (FIXTURES / "quiz_overview.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert result.skipped == 4


def test_run_quiz_answers_every_page_before_submitting(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")

    def fake_ask(text: str, *args, **kwargs) -> str:
        return "Paris" if "Capital" in text else "4"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    quiz = Quiz("Paged", (FIXTURES / "paged_page1.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert result.answered == 2
    assert result.skipped == 0
    assert result.state is SubmissionState.SUBMITTED


def test_run_quiz_starts_from_an_input_style_attempt_button(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Overview", (FIXTURES / "quiz_overview_input.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert result.skipped == 4


def test_run_quiz_falls_back_to_direct_form_submit(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Overview", (FIXTURES / "quiz_overview_swallowed.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert result.skipped == 4


def test_transient_navigation_error_is_retried(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    calls = []
    original_goto = session.page.goto

    def flaky_goto(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            raise PlaywrightError("navigation timed out")
        return original_goto(url, **kwargs)

    def fake_wait(predicate, seconds, **kwargs):
        assert seconds == LMS_TIMEOUT
        for _ in range(5):
            if predicate():
                return
        raise AssertionError("page never recovered")

    monkeypatch.setattr(session.page, "goto", flaky_goto)
    monkeypatch.setattr(attempts, "wait_until", fake_wait)
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert len(calls) == 2
    assert result.state is SubmissionState.SUBMITTED


def test_unresolved_navigation_error_raises_recovery_timeout(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    monkeypatch.setattr(session.page, "goto", lambda *args, **kwargs: (_ for _ in ()).throw(PlaywrightError("offline")))

    def fake_wait(predicate, seconds, **kwargs):
        raise RecoveryTimeout(f"not recovered within {seconds}s")

    monkeypatch.setattr(attempts, "wait_until", fake_wait)
    try:
        with pytest.raises(RecoveryTimeout):
            run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()


def test_question_error_does_not_crash_the_quiz(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    calls = []
    original_read = attempts.read_questions

    def flaky_read(page):
        calls.append(1)
        if len(calls) == 1:
            raise PlaywrightError("stale element")
        return original_read(page)

    monkeypatch.setattr(attempts, "read_questions", flaky_read)
    monkeypatch.setattr(attempts, "wait_until", lambda predicate, seconds, **k: predicate())
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert result.state is SubmissionState.SUBMITTED
    assert len(calls) >= 2


def test_quiz_without_an_attempt_button_does_not_wait_for_questions(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    quiz = Quiz("Quiz One", (FIXTURES / "quiz1.html").resolve().as_uri(), 1)
    session = start_session()
    waits = []

    def fake_wait(predicate, seconds, **kwargs):
        waits.append(seconds)
        assert predicate() is True

    monkeypatch.setattr(attempts, "wait_until", fake_wait)
    try:
        run_quiz(session.page, quiz, config, "", auto_submit=False, db_path=db)
    finally:
        session.close()

    assert len(waits) == 1


def test_persistent_question_error_raises_recovery_timeout(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    monkeypatch.setattr(
        attempts,
        "read_questions",
        lambda page: (_ for _ in ()).throw(PlaywrightError("stale element")),
    )
    monkeypatch.setattr(attempts, "wait_until", lambda predicate, seconds, **k: predicate())
    try:
        with pytest.raises(RecoveryTimeout):
            run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()


def test_navigation_wait_requires_the_nav_or_finish_control(monkeypatch) -> None:
    session = start_session()
    observed = []
    monkeypatch.setattr(
        attempts,
        "wait_until",
        lambda predicate, seconds, **k: observed.append((seconds, predicate())),
    )
    try:
        session.page.set_content('<div class="que"></div>')
        attempts._require_navigation(session.page)
        session.page.set_content('<div class="que"></div><input id="mod_quiz-next-nav">')
        attempts._require_navigation(session.page)
    finally:
        session.close()

    assert [seconds for seconds, _ in observed] == [LMS_TIMEOUT, LMS_TIMEOUT]
    assert [ready for _, ready in observed] == [False, True]


def test_remote_images_are_downloaded_for_the_llm() -> None:
    image_bytes = b"\x89PNG\r\n\x1a\nremote"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Length", str(len(image_bytes)))
            self.end_headers()
            self.wfile.write(image_bytes)

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        session = start_session()
        try:
            paths = attempts._image_paths(
                session.page, [f"http://127.0.0.1:{server.server_port}/diagram.png"]
            )
        finally:
            session.close()
    finally:
        server.shutdown()
        thread.join()

    assert len(paths) == 1
    assert paths[0].read_bytes() == image_bytes


def test_unreadable_image_is_ignored() -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(403)
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        session = start_session()
        try:
            paths = attempts._image_paths(
                session.page, [f"http://127.0.0.1:{server.server_port}/blocked.png"]
            )
        finally:
            session.close()
    finally:
        server.shutdown()
        thread.join()

    assert paths == []


def test_finish_quiz_submits_when_auto_submit_is_on() -> None:
    session = start_session()
    try:
        session.page.goto(FIXTURE.resolve().as_uri())
        submitted = finish_quiz(session.page, auto_submit=True)
        title = session.page.title()
    finally:
        session.close()

    assert submitted is True
    assert title == "Submitted"


def test_finish_quiz_submits_all_and_finish_on_summary() -> None:
    session = start_session()
    try:
        session.page.goto((FIXTURES / "attempt_form.html").resolve().as_uri(), wait_until="domcontentloaded")
        submitted = finish_quiz(session.page, auto_submit=True)
        title = session.page.title()
    finally:
        session.close()

    assert submitted is True
    assert title == "Submitted"


def test_finish_quiz_falls_back_to_direct_summary_submit() -> None:
    session = start_session()
    try:
        session.page.goto(
            (FIXTURES / "attempt_summary_swallowed.html").resolve().as_uri(),
            wait_until="domcontentloaded",
        )
        submitted = finish_quiz(session.page, auto_submit=True)
        title = session.page.title()
    finally:
        session.close()

    assert submitted is True
    assert title == "Submitted"


def test_finish_quiz_accepts_the_confirm_dialog() -> None:
    session = start_session()
    try:
        session.page.goto(
            (FIXTURES / "attempt_summary_confirm.html").resolve().as_uri(),
            wait_until="domcontentloaded",
        )
        submitted = finish_quiz(session.page, auto_submit=True)
        title = session.page.title()
    finally:
        session.close()

    assert submitted is True
    assert title == "Submitted"


def test_read_score_handles_grade_out_of_markup() -> None:
    session = start_session()
    try:
        session.page.set_content("<pre>Grade\t17.00 out of 20.00 (85%)</pre>")
        score = attempts.read_score(session.page)
    finally:
        session.close()

    assert score == 17.0


def test_remaining_seconds_uses_the_quiz_timer() -> None:
    session = start_session()
    try:
        session.page.set_content('<span id="quiz-time-left">0:45:00</span>')
        long_time = attempts.remaining_seconds(session.page)
        session.page.set_content('<span id="quiz-time-left">0:00:30</span>')
        short_time = attempts.remaining_seconds(session.page)
    finally:
        session.close()

    assert long_time == 2700
    assert short_time == 30
    assert attempts.question_delay(long_time) == 4
    assert attempts.question_delay(short_time) == 0


def test_run_quiz_fills_questions_and_reports_the_score(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    def fake_ask(text: str, *args, **kwargs) -> str:
        if "Capital" in text:
            return "Paris"
        if "2+2" in text:
            return "4"
        if "barks" in text:
            return "dog"
        return "1"

    monkeypatch.setattr(resolver, "ask", fake_ask)
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "module text", db_path=db)
        checked = session.page.locator('input[type="radio"]:checked').count()
    finally:
        session.close()

    assert result.answered == 4
    assert result.skipped == 0
    assert result.state is SubmissionState.SUBMITTED
    assert result.score == 100.0
    assert checked == 0  # the page moved on after submission


def test_run_quiz_skips_unanswered_items(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "", db_path=db)
    finally:
        session.close()

    assert result.answered == 0
    assert result.skipped == 4


def test_run_quiz_reports_skip_auto_off_when_auto_submit_is_off(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "answers.db"
    monkeypatch.setattr(attempts, "question_delay", lambda _: 0)
    with sqlite3.connect(db) as connection:
        connection.execute(
            "CREATE TABLE answers (stem_key TEXT PRIMARY KEY, stem TEXT, answer_json TEXT)"
        )
    config = LLMConfig(key="k", provider="groq", model="m", base_url="http://example.test/v1")
    monkeypatch.setattr(resolver, "ask", lambda *args, **kwargs: "")
    quiz = Quiz("Attempt", (FIXTURES / "attempt_form.html").resolve().as_uri(), 1)
    session = start_session()
    try:
        result = run_quiz(session.page, quiz, config, "", auto_submit=False, db_path=db)
    finally:
        session.close()

    assert result.state is SubmissionState.SKIPPED_AUTO_OFF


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
