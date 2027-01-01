import os
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse, unquote
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from dalms.database import DB_PATH
from dalms.llm import LLMConfig
from dalms.overview import marks_ratio
from dalms.questions import fill_answer, read_questions
from dalms.quizzes import Quiz
from dalms.reliability import LMS_TIMEOUT, RecoveryTimeout, page_ready, wait_until
from dalms.resolver import resolve


def _pause(page: Page, seconds: float) -> None:
    page.wait_for_timeout(int(seconds * 1000))


def _goto(page: Page, url: str) -> None:
    def loaded() -> bool:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            return page.locator("body").count() > 0
        except PlaywrightError:
            return False

    wait_until(loaded, LMS_TIMEOUT, sleep=lambda seconds: _pause(page, seconds))


def _require_attempt_page(page: Page) -> None:
    wait_until(
        lambda: page_ready(page, "attempt"),
        LMS_TIMEOUT,
        sleep=lambda seconds: _pause(page, seconds),
    )


def _navigation_ready(page: Page) -> bool:
    if not page_ready(page, "attempt"):
        return False
    if page_ready(page, "paged"):
        return True
    return (
        page.locator(
            'input[type="submit"][value*="Finish attempt"], button:has-text("Finish attempt")'
        ).count()
        > 0
    )


def _require_navigation(page: Page) -> None:
    wait_until(
        lambda: _navigation_ready(page),
        LMS_TIMEOUT,
        sleep=lambda seconds: _pause(page, seconds),
    )


def remaining_seconds(page: Page) -> int | None:
    timer = page.locator("#quiz-time-left")
    if timer.count() == 0:
        return None
    parts = timer.first.inner_text().strip().split(":")
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return None
    if len(numbers) == 3:
        hours, minutes, seconds = numbers
        return hours * 3600 + minutes * 60 + seconds
    if len(numbers) == 2:
        minutes, seconds = numbers
        return minutes * 60 + seconds
    return None


def question_delay(remaining: int | None) -> int:
    if remaining is None or remaining > 300:
        return 4
    if remaining > 120:
        return 2
    if remaining > 60:
        return 1
    return 0


class SubmissionState(str, Enum):
    SUBMITTED = "submitted"
    SKIPPED_AUTO_OFF = "skipped-auto-off"
    SKIPPED_ERROR = "(skipped: error)"


@dataclass
class QuizResult:
    answered: int
    skipped: int
    state: SubmissionState
    score: float | None


def _image_paths(page: Page, urls: list[str]) -> list[Path]:
    images = []
    for url in urls:
        parsed = urlparse(url)
        if parsed.scheme == "file":
            images.append(Path(unquote(parsed.path)))
        elif parsed.scheme in ("http", "https"):
            try:
                response = page.request.get(url, timeout=10000)
                if not response.ok:
                    continue
                data = response.body()
            except PlaywrightError:
                continue
            suffix = Path(parsed.path).suffix or ".png"
            with NamedTemporaryFile(delete=False, suffix=suffix) as temporary:
                temporary.write(data)
                images.append(Path(temporary.name))
    return images


def read_score(page: Page) -> float | None:
    text = page.locator("body").inner_text()
    ratio = marks_ratio(text)
    if os.environ.get("DALMS_DEBUG"):
        print(f"[score] url={page.url!r} match={ascii(ratio)} body_head={ascii(text[:120])}")
    return float(ratio.split("/")[0]) if ratio else None


def run_quiz(
    page: Page,
    quiz: Quiz,
    config: LLMConfig | list[LLMConfig],
    module_text: str,
    attempts: int = 1,
    auto_submit: bool = True,
    db_path: Path = DB_PATH,
) -> QuizResult:
    total_answered = 0
    total_skipped = 0
    state = SubmissionState.SKIPPED_AUTO_OFF if not auto_submit else SubmissionState.SKIPPED_ERROR
    score = None
    for attempt in range(max(attempts, 1)):
        _goto(page, quiz.url)
        started = False
        if os.environ.get("DALMS_DEBUG"):
            print(
                f"[quiz:page] view url={page.url!r} title={page.title()!r} "
                f"que={page.locator('div.que').count()} "
                f"start={page.get_by_role('button', name='Attempt quiz').count()}"
            )
        if page.locator("div.que").count() == 0:
            button = page.get_by_role("button", name="Attempt quiz")
            if button.count():
                started = True
                if os.environ.get("DALMS_DEBUG"):
                    markup = button.first.evaluate("(el) => el.outerHTML")[:500]
                    form = button.first.evaluate(
                        "(el) => el.closest('form') ? el.closest('form').outerHTML : ''"
                    )[:1200]
                    print(f"[quiz:button] {ascii(markup)}")
                    print(f"[quiz:form] {ascii(form)}")
                button.first.click()
                page.wait_for_load_state("domcontentloaded")
                if page.locator("div.que").count() == 0:
                    form = page.locator('form:has(button:has-text("Attempt quiz"))')
                    if form.count():
                        try:
                            form.first.evaluate("(el) => el.submit()")
                            page.wait_for_selector("div.que", timeout=10000)
                        except PlaywrightError:
                            pass
                if os.environ.get("DALMS_DEBUG"):
                    page.on(
                        "response",
                        lambda response: print(
                            f"[quiz:response] {response.status} {ascii(response.url)}"
                        )
                        if "startattempt" in response.url
                        else None,
                    )
                    page.wait_for_timeout(2000)
                    print(f"[quiz:settled] {ascii(page.url)} que={page.locator('div.que').count()}")
                    print(f"[quiz:body] {ascii(page.locator('body').inner_text()[:300])}")
                if os.environ.get("DALMS_DEBUG"):
                    print(f"[quiz:tabs] {ascii([tab.url for tab in page.context.pages])}")
        if page.locator("div.que").count() == 0:
            start = page.get_by_role("button", name="Start attempt")
            if start.count():
                started = True
                start.first.click()
                try:
                    page.wait_for_selector("div.que", timeout=10000)
                except PlaywrightError:
                    pass
        if os.environ.get("DALMS_DEBUG"):
            controls = [
                (element.inner_text() or element.get_attribute("value") or "").strip()
                for element in page.locator('input[type="submit"], button').all()
            ]
            print(
                f"[quiz:page] attempt url={page.url!r} title={page.title()!r} "
                f"que={page.locator('div.que').count()} controls={ascii(controls[:12])}"
            )
        if started:
            _require_attempt_page(page)
            _require_navigation(page)
        answered = skipped = 0
        for page_number in range(50):
            delay = question_delay(remaining_seconds(page))
            try:
                questions = read_questions(page)
            except PlaywrightError:
                _require_attempt_page(page)
                try:
                    questions = read_questions(page)
                except PlaywrightError as error:
                    raise RecoveryTimeout("attempt page did not recover") from error
            for question in questions:
                if delay:
                    page.wait_for_timeout(delay * 1000)
                try:
                    answer = resolve(
                        question,
                        module_text,
                        config,
                        db_path,
                        images=_image_paths(page, question.images),
                    )
                    filled = bool(answer) and fill_answer(question, answer)
                except PlaywrightError:
                    _require_attempt_page(page)
                    answer, filled = None, False
                if filled:
                    answered += 1
                else:
                    if os.environ.get("DALMS_DEBUG"):
                        reason = "no answer" if not answer else "fill failed"
                        print(
                            f"[quiz:skip] page {page_number + 1} {reason}: {question.type} "
                            f"(images={len(question.images)}) - {question.stem[:80]!r} -> {answer}"
                        )
                    skipped += 1
            next_page = page.locator('input[type="submit"][value="Next page"]:visible')
            if next_page.count() == 0:
                break
            next_page.first.click()
            page.wait_for_load_state("domcontentloaded")
            _require_navigation(page)
        total_answered, total_skipped = answered, skipped
        if auto_submit:
            if finish_quiz(page, True):
                state = SubmissionState.SUBMITTED
            score = read_score(page)
        if score == 100.0:
            break
    return QuizResult(total_answered, total_skipped, state, score)


def finish_quiz(page: Page, auto_submit: bool) -> bool:
    if not auto_submit:
        return False
    def accept_dialog(dialog: object) -> None:
        if os.environ.get("DALMS_DEBUG"):
            print(f"[submit:dialog] {ascii(getattr(dialog, 'type', ''))} {ascii(getattr(dialog, 'message', ''))}")
        dialog.accept()  # type: ignore[attr-defined]

    page.on("dialog", accept_dialog)
    submit = False
    finish = page.locator(
        'input[type="submit"][value*="Finish attempt"], button:has-text("Finish attempt")'
    )
    if os.environ.get("DALMS_DEBUG"):
        print(f"[submit:controls] finish={finish.count()}")
    if finish.count():
        finish.first.click()
        page.wait_for_load_state("domcontentloaded")
        submit = True
    final = page.locator(
        'button:has-text("Submit all and finish"), '
        'input[type="submit"][value*="Submit all and finish"]'
    )
    if os.environ.get("DALMS_DEBUG"):
        print(f"[submit:controls] final={final.count()} url={ascii(page.url)} title={ascii(page.title())}")
    if final.count():
        final.first.click()
        page.wait_for_load_state("domcontentloaded")
        if "summary" in page.url.lower() or "attempt summary" in page.title().lower():
            form = page.locator('form:has(button:has-text("Submit all and finish"))')
            if form.count():
                try:
                    before = page.url
                    form.first.evaluate("(el) => el.submit()")
                    page.wait_for_function("(url) => location.href !== url", arg=before, timeout=10000)
                    page.wait_for_load_state("domcontentloaded")
                except PlaywrightError:
                    pass
        submit = True
    if os.environ.get("DALMS_DEBUG"):
        print(f"[submit:after] url={ascii(page.url)} title={ascii(page.title())}")
    return submit
