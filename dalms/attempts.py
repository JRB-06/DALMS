from playwright.sync_api import Page


def finish_quiz(page: Page, auto_submit: bool) -> bool:
    if not auto_submit:
        return False
    button = page.get_by_role("button", name="Finish attempt...")
    if button.count() == 0:
        return False
    button.first.click()
    page.wait_for_load_state("domcontentloaded")
    return True
