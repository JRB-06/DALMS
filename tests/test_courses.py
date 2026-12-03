from pathlib import Path

import pytest

from dalms.courses import Course, CourseSelectionError, list_courses, open_course_list, select_course
from dalms.session import start_session

ROOT = Path(__file__).resolve().parent.parent
COURSES_PAGE = ROOT / "docs/DALMS Training/My courses _ SEMESTRALEXAM 2612.html"


def test_open_course_list_navigates_from_the_home_page() -> None:
    home = Path(__file__).parent / "fixtures/home.html"
    session = start_session()
    try:
        session.page.goto(home.resolve().as_uri())
        open_course_list(session.page)
        courses = list_courses(session.page)
    finally:
        session.close()

    assert [course.name for course in courses] == ["Full Test Course 1", "Full Test Course 2"]


def test_list_courses_reads_names_and_urls_from_the_training_page() -> None:
    session = start_session()
    try:
        session.page.goto(COURSES_PAGE.resolve().as_uri())
        courses = list_courses(session.page)
    finally:
        session.close()

    assert [course.name for course in courses] == [
        "UGRD-CS6204 Computer Architecture and Organization",
        "UGRD-CS6205 Automata Theory and Formal Language",
        "UGRD-CS6207 Programming Languages with Compiler",
        "UGRD-CS6209 Software Engineering 1",
        "UGRD-IT6205A Information Assurance and Security 1",
        "UGRD-IT6324A Mobile Programming 2",
        "UGRD-PHYED6201 Physical Activities Toward Health and Fitness 4",
    ]
    assert courses[0].url.endswith("course/view.php?id=532")
    assert all(course.url.startswith("https://semestralexam.amaes.com/") for course in courses)


def test_list_courses_waits_for_links_that_appear_after_loading() -> None:
    session = start_session()
    try:
        session.page.set_content(
            "<h1>My courses</h1><script>setTimeout(function () {"
            "  var a = document.createElement('a');"
            "  a.className = 'coursename'; a.href = 'late.html';"
            "  a.innerHTML = '<span class=\"multiline\" title=\"Late Course\">"
            "    <span aria-hidden=\"true\">Late Co...</span></span>';"
            "  document.body.appendChild(a);"
            "}, 300);</script>"
        )
        courses = list_courses(session.page)
    finally:
        session.close()

    assert [course.name for course in courses] == ["Late Course"]


def test_list_courses_rejects_an_empty_course_list() -> None:
    session = start_session()
    try:
        session.page.set_content("<h1>My courses</h1>")
        with pytest.raises(CourseSelectionError, match="no courses"):
            list_courses(session.page)
    finally:
        session.close()


def test_select_course_returns_the_chosen_course() -> None:
    courses = [Course("A", "a"), Course("B", "b")]

    assert select_course(courses, "2") == courses[1]


@pytest.mark.parametrize("answer", ["0", "3", "abc", ""])
def test_select_course_rejects_a_wrong_number(answer: str) -> None:
    courses = [Course("A", "a"), Course("B", "b")]

    with pytest.raises(CourseSelectionError, match="invalid input"):
        select_course(courses, answer)
