from dataclasses import dataclass, field

from playwright.sync_api import Browser, Page, Playwright, sync_playwright


@dataclass
class Session:
    playwright: Playwright
    browser: Browser
    page: Page
    _closed: bool = field(default=False, repr=False)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.browser.close()
        finally:
            self.playwright.stop()

    def __enter__(self) -> "Session":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def start_session() -> Session:
    playwright = sync_playwright().start()
    try:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
    except Exception:
        playwright.stop()
        raise
    return Session(playwright=playwright, browser=browser, page=page)
