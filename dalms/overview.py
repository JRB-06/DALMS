import os
import re
from dataclasses import dataclass

from playwright.sync_api import Page

FIELDS = {
    "started": "Started on",
    "state": "State",
    "completed": "Completed on",
    "time_taken": "Time taken",
    "marks": "Marks",
    "grade": "Grade",
}


@dataclass(frozen=True)
class Overview:
    quiz: str
    started: str
    state: str
    completed: str
    time_taken: str
    marks: str
    grade: str


def _value(text: str, label: str) -> str:
    match = re.search(rf"^{re.escape(label)}\s*\t?\s*(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else "?"


def marks_ratio(text: str) -> str | None:
    """Find the earned/total marks in either Moodle review layout."""
    marks = _value(text, FIELDS["marks"])
    slash = re.search(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", marks)
    if slash:
        return f"{slash.group(1)}/{slash.group(2)}"
    grade = _value(text, FIELDS["grade"])
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:/|out of)\s*(\d+(?:\.\d+)?)", grade, re.IGNORECASE
    )
    if match:
        return f"{match.group(1)}/{match.group(2)}"
    return None


def _grade(marks: str) -> str:
    match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", marks)
    if not match:
        return "?"
    score, total = float(match.group(1)), float(match.group(2))
    if total == 0:
        return "?"
    return f"{score / total * 100:.2f}/100.00"


def read_overview(
    page: Page, quiz: str, submitted: bool = True, state: str = ""
) -> Overview:
    debug = bool(os.environ.get("DALMS_DEBUG"))
    text = page.locator("body").inner_text()
    values = {name: _value(text, label) for name, label in FIELDS.items() if name != "grade"}
    marks = marks_ratio(text) or "?"
    grade = _grade(marks)
    if state:
        state_value = state
    elif not submitted:
        state_value = "failed"
    elif values["state"] != "?":
        state_value = values["state"].lower()
    else:
        state_value = "?"
    if debug:
        lines = [line for line in text.splitlines() if any(label in line for label in FIELDS.values())]
        print(f"[overview:page] quiz={quiz!r} url={page.url!r} title={page.title()!r} body_len={len(text)}")
        print(f"[overview:lines] {ascii(lines[:20])}")
        print(f"[overview:raw] {ascii(values)}")
        print(f"[overview:final] submitted={submitted} state={state_value!r} marks={marks!r} grade={grade!r}")
    return Overview(
        quiz=quiz,
        started=values["started"],
        state=state_value,
        completed=values["completed"],
        time_taken=values["time_taken"],
        marks=marks,
        grade=grade,
    )


def format_overview(overview: Overview) -> str:
    return (
        f"=========================\n"
        f"== {overview.quiz} - Overview ==\n"
        f"Started on: {overview.started}\n"
        f"State: {overview.state}\n"
        f"Completed on: {overview.completed}\n"
        f"Time taken: {overview.time_taken}\n"
        f"Marks: {overview.marks}\n"
        f"Grade: {overview.grade}"
    )
