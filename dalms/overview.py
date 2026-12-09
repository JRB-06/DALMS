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


def _grade(marks: str) -> str:
    match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", marks)
    if not match:
        return "?"
    score, total = float(match.group(1)), float(match.group(2))
    if total == 0:
        return "?"
    return f"{score / total * 100:.2f}/100.00"


def read_overview(page: Page, quiz: str, submitted: bool = True) -> Overview:
    text = page.locator("body").inner_text()
    marks = _value(text, FIELDS["marks"])
    state = _value(text, FIELDS["state"])
    if not submitted:
        state = "failed"
    elif state != "?":
        state = state.lower()
    return Overview(
        quiz=quiz,
        started=_value(text, FIELDS["started"]),
        state=state,
        completed=_value(text, FIELDS["completed"]),
        time_taken=_value(text, FIELDS["time_taken"]),
        marks=marks,
        grade=_grade(marks),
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
