import pytest

from dalms.reliability import RecoveryTimeout, page_ready, wait_until
from dalms.session import start_session


def test_wait_until_returns_immediately_when_already_recovered() -> None:
    sleeps = []

    wait_until(lambda: True, 10, sleep=sleeps.append)

    assert sleeps == []


def test_wait_until_polls_until_the_network_recovers() -> None:
    now = [0.0]
    sleeps = []
    checks = []

    def predicate() -> bool:
        checks.append(now[0])
        return now[0] >= 10

    wait_until(
        predicate,
        30,
        interval=5,
        sleep=lambda seconds: (sleeps.append(seconds), now.__setitem__(0, now[0] + seconds)),
        clock=lambda: now[0],
    )

    assert checks == [0.0, 5.0, 10.0]
    assert sleeps == [5, 5]


def test_wait_until_raises_recovery_timeout_at_the_deadline() -> None:
    now = [0.0]
    sleeps = []

    with pytest.raises(RecoveryTimeout, match="15"):
        wait_until(
            lambda: False,
            15,
            interval=5,
            sleep=lambda seconds: (sleeps.append(seconds), now.__setitem__(0, now[0] + seconds)),
            clock=lambda: now[0],
        )

    assert sleeps == [5, 5, 5]


def test_page_ready_detects_the_attempt_and_login_markers() -> None:
    session = start_session()
    try:
        session.page.set_content('<div class="que multichoice"></div>')
        attempt_ready = page_ready(session.page, "attempt")
        session.page.set_content('<input name="username"><input name="password">')
        login_ready = page_ready(session.page, "login")
        missing = page_ready(session.page, "attempt")
    finally:
        session.close()

    assert attempt_ready is True
    assert login_ready is True
    assert missing is False
