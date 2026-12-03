import os

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from dalms.keys import Keys
from dalms.session import Session, start_session

_LOGIN_ERROR = "#login-error-message, .alert.alert-danger, #error"
_DASHBOARD = (
    'h1:has-text("Dashboard"), h1:has-text("My courses"), '
    '.dashboard, [data-region="course-list"]'
)


class ConnectivityError(ConnectionError):
    """The LMS could not be reached before login was attempted."""


class LoginError(Exception):
    """The link is unusable or the credentials were rejected."""


def check_connectivity(url: str, timeout: int = 5) -> None:
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; DALMS/1.0)"})
    try:
        with urlopen(request, timeout=timeout):
            pass
    except HTTPError:
        return
    except (URLError, OSError, ValueError) as error:
        raise ConnectivityError(f"cannot reach {url}: {error}") from error


def _visible(page: Page, selector: str) -> bool:
    locator = page.locator(selector)
    return locator.count() > 0 and locator.first.is_visible()


def _body_text(page: Page) -> str:
    return page.locator("body").inner_text().lower()


def _rejected(page: Page) -> bool:
    return _visible(page, _LOGIN_ERROR) or any(
        phrase in _body_text(page) for phrase in ("invalid login", "please try again")
    )


def _debug(page: Page, label: str) -> None:
    if not os.environ.get("DALMS_DEBUG"):
        return
    print(
        f"[auth:{label}] url={page.url!r} title={page.title()!r}\n"
        f"  password_field={page.locator('input[name=\"password\"]').count()} "
        f"dashboard={page.locator(_DASHBOARD).count()} "
        f"error={page.locator(_LOGIN_ERROR).count()}\n"
        f"  body={page.locator('body').inner_text()[:400]!r}"
    )


def _logged_in(page: Page) -> bool:
    return _visible(page, _DASHBOARD) and "login" not in page.url.lower()


def authenticate(url: str, keys: Keys) -> Session:
    if os.environ.get("DALMS_DEBUG"):
        print(f"[auth:keys] username={keys.username[:2]!r} strip_differs={keys.username != keys.username.strip()}")
    check_connectivity(url)
    session = start_session()
    try:
        page = session.page
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if (
                page.locator('input[name="username"]').count() == 0
                or page.locator('input[name="password"]').count() == 0
            ):
                raise LoginError("invalid link: no login form")
            page.fill('input[name="username"]', keys.username)
            page.fill('input[name="password"]', keys.password)
            _debug(page, "after-click")
            page.click('button[type="submit"]')
            _debug(page, "after-submit")
            for _ in range(120):
                if _rejected(page) or _logged_in(page):
                    break
                page.wait_for_timeout(250)
            else:
                _debug(page, "timeout")
                raise PlaywrightTimeoutError("login result never appeared")
        except PlaywrightTimeoutError as error:
            raise LoginError("login timed out") from error

        if _rejected(page) or not _logged_in(page):
            raise LoginError("invalid credentials")
        return session
    except Exception:
        session.close()
        raise
