import time
from collections.abc import Callable

from playwright.sync_api import Page

NETWORK_TIMEOUT = 5 * 60
LMS_TIMEOUT = 10 * 60

READINESS = {
    "login": ('input[name="username"]', 'input[name="password"]'),
    "course": ("a.coursename",),
    "quiz": ('a.courseindex-link[href*="mod/quiz/view.php"]',),
    "attempt": ("div.que",),
    "paged": ("input#mod_quiz-next-nav",),
}


class RecoveryTimeout(Exception):
    """An error stayed unresolved past its wait ceiling."""


def page_ready(page: Page, kind: str) -> bool:
    """Whether every marker for the expected page type is present."""
    return all(page.locator(selector).count() > 0 for selector in READINESS[kind])


def wait_until(
    predicate: Callable[[], bool],
    seconds: int,
    interval: int = 5,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Poll until predicate succeeds or the deadline passes."""
    deadline = clock() + seconds
    while True:
        if predicate():
            return
        remaining = deadline - clock()
        if remaining <= 0:
            raise RecoveryTimeout(f"not recovered within {seconds}s")
        sleep(min(interval, remaining))


def wait_for_page(page: Page, kind: str, seconds: int = LMS_TIMEOUT) -> None:
    """Wait until the expected page type is fully present."""
    def pause(seconds: float) -> None:
        page.wait_for_timeout(int(seconds * 1000))

    wait_until(lambda: page_ready(page, kind), seconds, interval=1, sleep=pause)
