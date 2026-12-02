from playwright.sync_api import sync_playwright


def open_page(url: str) -> str:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(url)
            return page.title()
        finally:
            browser.close()
