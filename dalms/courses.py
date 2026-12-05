import os
import pathlib
from dataclasses import dataclass

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

COURSE_LINK = "a.coursename"
COURSE_NAME = "span.multiline"


class CourseSelectionError(Exception):
    """The course list is empty, failed to load, or the number is invalid."""


@dataclass(frozen=True)
class Course:
    name: str
    url: str


def _course_name(link: object) -> str:
    multiline = link.locator(COURSE_NAME)
    if multiline.count() == 0:
        return link.inner_text().strip()
    title = multiline.first.get_attribute("title")
    if title and title.strip():
        return title.strip()
    for selector in ("span.sr-only", "span[aria-hidden='true']"):
        candidate = multiline.first.locator(selector)
        if candidate.count() and candidate.first.inner_text().strip():
            return candidate.first.inner_text().strip()
    return link.inner_text().strip()


def open_course_list(page: Page) -> None:
    link = page.locator("a:visible").filter(has_text="My courses")
    if link.count() == 0:
        raise CourseSelectionError("course list failed to load")
    link.first.click()
    page.wait_for_load_state("domcontentloaded")


def list_courses(page: Page, timeout: int = 5000) -> list[Course]:
    try:
        page.wait_for_selector(COURSE_LINK, timeout=timeout)
    except PlaywrightTimeoutError as error:
        if os.environ.get("DALMS_DEBUG"):
            pathlib.Path("courses-timeout.html").write_text(
                page.content(), encoding="utf-8"
            )
            print(f"[courses:timeout] url={page.url!r} title={page.title()!r}")
        if page.locator("h1:has-text('My courses'), .dashboard-card-deck").count():
            raise CourseSelectionError("no courses found") from error
        raise CourseSelectionError("course list failed to load") from error

    links = page.locator(COURSE_LINK)
    courses = []
    for index in range(links.count()):
        link = links.nth(index)
        name = _course_name(link)
        url = link.get_attribute("href") or ""
        if name and url:
            courses.append(Course(name=name, url=url))
    if not courses:
        raise CourseSelectionError("no courses found")
    return courses


def select_course(courses: list[Course], answer: str) -> Course:
    try:
        index = int(answer.strip()) - 1
    except ValueError as error:
        raise CourseSelectionError("invalid input") from error
    if index < 0 or index >= len(courses):
        raise CourseSelectionError("invalid input")
    return courses[index]
