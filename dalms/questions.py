import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page

SCALAR_TYPES = {"multichoice", "truefalse", "shortanswer", "dropdown"}
MULTI_TYPES = {"gapselect", "ddwtos", "match", "ddimageortext"}


class QuestionError(Exception):
    """A question could not be read or filled."""


@dataclass
class Question:
    type: str
    stem: str
    options: list[str]
    slots: int
    images: list[str]
    locator: Locator = field(repr=False, compare=False)

    @property
    def multi_value(self) -> bool:
        return self.type in MULTI_TYPES


def _clean(text: str) -> str:
    text = re.sub(r"\b(Answer|Blank)\s+Question\s+\d+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _stem(locator: Locator, qtype: str) -> str:
    qtext = locator.locator(".qtext")
    stem = _clean(qtext.first.inner_text()) if qtext.count() else _clean(locator.inner_text())
    if qtype == "match":
        rows = [row.inner_text() for row in locator.locator("table.answer tr").all()]
        stem += " Rows: " + "; ".join(_clean(row) for row in rows)
    return stem


def _options(locator: Locator, qtype: str) -> list[str]:
    if qtype in ("multichoice", "truefalse"):
        labels = locator.locator('.answer [data-region="answer-label"], .answer label')
        return [re.sub(r"^[a-z]\.\s*", "", _clean(label.inner_text())) for label in labels.all()]
    if qtype in ("gapselect", "dropdown"):
        selects = locator.locator(".qtext select, .answer select")
        if selects.count() == 0:
            return []
        return [_clean(option.inner_text()) for option in selects.first.locator("option").all()]
    if qtype == "match":
        selects = locator.locator(".answer table select")
        if selects.count() == 0:
            return []
        return [_clean(option.inner_text()) for option in selects.first.locator("option").all()]
    if qtype == "match":
        selects = locator.locator("table.answer select")
        if selects.count() == 0:
            return []
        return [_clean(option.inner_text()) for option in selects.first.locator("option").all()]
    return []


def _select(select: Locator, value: str) -> bool:
    options = select.locator("option")
    labels = [_clean(option.inner_text()) for option in options.all()]
    raw_values = [option.get_attribute("value") or "" for option in options.all()]
    wanted = value.strip().lower()
    target = next((i for i, label in enumerate(labels) if label.lower() == wanted), None)
    if target is None:
        target = next((i for i, raw in enumerate(raw_values) if raw.lower() == wanted), None)
    if target is None:
        target = next((i for i, label in enumerate(labels) if label and wanted in label.lower()), None)
    if target is None:
        return False
    try:
        select.select_option(index=target, timeout=2000)
        return True
    except PlaywrightError:
        return False


def fill_answer(question: Question, values: list[str]) -> bool:
    locator = question.locator
    qtype = question.type
    filled = False
    if qtype in ("multichoice", "truefalse"):
        radios = locator.locator('input[type="radio"]')
        for value in values:
            wanted = value.strip().lower()
            index = next(
                (i for i, option in enumerate(question.options) if option.strip().lower() == wanted),
                None,
            )
            if index is None:
                index = next(
                    (i for i, option in enumerate(question.options) if wanted in option.strip().lower()),
                    None,
                )
            if index is not None:
                radios.nth(index).check(timeout=2000)
                filled = True
    elif qtype == "shortanswer":
        field = locator.locator('input[type="text"]')
        if field.count():
            field.first.fill(values[0], timeout=2000)
            filled = True
    elif qtype in ("gapselect", "dropdown"):
        selects = locator.locator(".qtext select, .answer select")
        for index, value in enumerate(values):
            if index < selects.count() and _select(selects.nth(index), value):
                filled = True
    elif qtype == "match":
        selects = locator.locator("table.answer select")
        for index, value in enumerate(values):
            if index < selects.count() and _select(selects.nth(index), value):
                filled = True
    elif qtype in ("ddwtos", "ddimageortext"):
        target = locator.locator(".dropzone, span.drop")
        for value in values:
            source = locator.locator(".draghome").filter(has_text=value)
            if source.count() and target.count():
                source.first.drag_to(target.first, timeout=2000)
                filled = True
    else:
        raise QuestionError(f"no adapter for question type: {qtype}")
    return filled


def read_questions(page: Page) -> list[Question]:
    questions = []
    wrappers = page.locator("div.que")
    for index in range(wrappers.count()):
        wrapper = wrappers.nth(index)
        classes = (wrapper.get_attribute("class") or "").split()
        try:
            position = classes.index("que")
            qtype = classes[position + 1]
        except (ValueError, IndexError):
            continue
        images = [
            urljoin(page.url, image.get_attribute("src") or "")
            for image in wrapper.locator(".qtext img, .answer img").all()
        ]
        if qtype in ("ddwtos", "ddimageortext"):
            slots = wrapper.locator(".dropzone").count() or wrapper.locator("span.drop").count()
        elif qtype in ("gapselect", "dropdown"):
            slots = wrapper.locator("select").count() or 1
        elif qtype == "match":
            slots = wrapper.locator("table.answer tr").count() or 1
        else:
            slots = 1
        questions.append(
            Question(
                type=qtype,
                stem=_stem(wrapper, qtype),
                options=_options(wrapper, qtype),
                slots=slots,
                images=images,
                locator=wrapper,
            )
        )
    return questions
