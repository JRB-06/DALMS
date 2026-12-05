import re
from dataclasses import dataclass
from urllib.parse import urljoin

from playwright.sync_api import Page

QUIZ_LINK = (
    'a.courseindex-link[href*="mod/quiz/view.php"], '
    'a.aalink[href*="mod/quiz/view.php"]'
)
LOCK_MARKER = ".courseindex-locked"


class QuizSelectionError(Exception):
    """The quiz list is empty or the selection is invalid."""


@dataclass(frozen=True)
class Quiz:
    name: str
    url: str
    remaining: int | None


def quiz_entries(page: Page) -> list[tuple[str, str]]:
    entries = []
    seen_urls = set()
    links = page.locator(QUIZ_LINK)
    for index in range(links.count()):
        link = links.nth(index)
        lock = link.locator(f"xpath=ancestor::li[1]").locator(LOCK_MARKER)
        if lock.count() and lock.first.is_visible():
            continue
        instance = link.locator("span.instancename")
        raw_name = instance.first.inner_text().strip() if instance.count() else link.inner_text().strip()
        name = re.sub(r"\s+Quiz$", "", raw_name).strip()
        url = link.get_attribute("href") or ""
        if name and url and url not in seen_urls:
            seen_urls.add(url)
            entries.append((name, url))
    if not entries:
        raise QuizSelectionError("no quizzes found")
    return entries


def list_quizzes(page: Page) -> list[Quiz]:
    quizzes = []
    for name, url in quiz_entries(page):
        absolute_url = urljoin(page.url, url)
        page.goto(absolute_url, wait_until="domcontentloaded")
        body = page.locator("body").inner_text()
        match = re.search(r"Attempts allowed:\s*(\d+)", body)
        used = page.locator('a[href*="mod/quiz/review.php?attempt="]').count()
        remaining = max(int(match.group(1)) - used, 0) if match else None
        page.go_back(wait_until="domcontentloaded")
        quizzes.append(Quiz(name=name, url=absolute_url, remaining=remaining))
    return quizzes


def select_quizzes(quizzes: list[Quiz], answer: str) -> list[Quiz]:
    text = answer.strip().strip("()").strip().lower()
    if text == "all":
        return list(quizzes)
    selected = []
    for part in text.split(","):
        try:
            index = int(part.strip()) - 1
        except ValueError as error:
            raise QuizSelectionError("invalid input") from error
        if index < 0 or index >= len(quizzes):
            raise QuizSelectionError("invalid input")
        selected.append(quizzes[index])
    if not selected:
        raise QuizSelectionError("invalid input")
    return selected
