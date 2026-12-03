import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from dalms.auth import LoginError, _logged_in, authenticate, check_connectivity
from dalms.keys import Keys
from dalms.session import start_session

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_url(name: str) -> str:
    return (FIXTURES / name).as_uri()


def test_logged_in_detects_moodle_home_page() -> None:
    session = start_session()
    try:
        session.page.set_content(
            "<title>Home</title><nav><a>Dashboard</a><a>My courses</a></nav>"
            "<h1>Home</h1><p>Hi, Test User! 👋</p>"
        )
        assert _logged_in(session.page) is True
    finally:
        session.close()


def test_authenticate_returns_a_logged_in_session() -> None:
    keys = Keys(llm_key="key", username="test-user", password="test-pass")

    session = authenticate(fixture_url("login.html"), keys)
    try:
        assert session.page.title() == "My courses"
    finally:
        session.close()


def test_authenticate_rejects_invalid_credentials() -> None:
    keys = Keys(llm_key="key", username="test-user", password="wrong")

    with pytest.raises(LoginError, match="invalid credentials"):
        authenticate(fixture_url("login.html"), keys)


def test_authenticate_rejects_a_link_without_a_login_form() -> None:
    keys = Keys(llm_key="key", username="test-user", password="test-pass")

    with pytest.raises(LoginError, match="invalid link"):
        authenticate(fixture_url("welcome.html"), keys)


def test_authenticate_recognizes_moodle_error_without_waiting_for_timeout() -> None:
    keys = Keys(llm_key="key", username="test-user", password="wrong")

    started = time.monotonic()
    with pytest.raises(LoginError, match="invalid credentials"):
        authenticate(fixture_url("moodle_login.html"), keys)
    assert time.monotonic() - started < 4.5


def test_authenticate_allows_a_slow_but_valid_login() -> None:
    keys = Keys(llm_key="key", username="test-user", password="test-pass")

    session = authenticate(fixture_url("slow_login.html"), keys)
    try:
        assert session.page.title() == "Dashboard"
    finally:
        session.close()


def test_check_connectivity_treats_http_403_as_reachable() -> None:
    class Forbidden(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(403)
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Forbidden)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        check_connectivity(f"http://127.0.0.1:{server.server_port}/")
    finally:
        server.shutdown()
        thread.join()


def test_session_close_is_idempotent() -> None:
    session = start_session()
    session.close()
    session.close()


def test_authenticate_checks_connectivity_before_logging_in() -> None:
    keys = Keys(llm_key="key", username="test-user", password="test-pass")

    with pytest.raises(ConnectionError):
        authenticate(fixture_url("does-not-exist.html"), keys)
