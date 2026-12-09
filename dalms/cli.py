import argparse
import sys
from pathlib import Path
from urllib.parse import urljoin

from dalms.attempts import run_quiz
from dalms.auth import ConnectivityError, LoginError, authenticate
from dalms.config import ConfigError, build_config
from dalms.modules import ModuleError
from dalms.overview import format_overview, read_overview
from dalms.courses import CourseSelectionError, list_courses, open_course_list, select_course
from dalms.keys import load_keys
from dalms.llm import LLMError, load_llm_config
from dalms.llm_config import configure_llm
from dalms.quizzes import QuizSelectionError, list_quizzes, select_quizzes

KEY_DIR = Path(__file__).resolve().parent.parent / "key"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dalms", description="DALMS command line interface")
    parser.add_argument("--llm", action="store_true", help="configure the LLM provider")
    parser.add_argument("--url", default="", help="LMS login URL")
    parser.add_argument("--module", action="append", default=[], help="PDF context module")
    parser.add_argument("--attempt", type=int, default=1, help="attempts per quiz")
    parser.add_argument("--auto", action="store_true", help="submit each attempt")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.llm:
        return configure_llm(KEY_DIR / "LLM.json")
    if not args.url:
        print("--url is required", file=sys.stderr)
        return 2
    try:
        keys = load_keys(KEY_DIR)
        with authenticate(args.url, keys) as session:
            print(session.page.title())
            open_course_list(session.page)
            courses = list_courses(session.page)
            for number, course in enumerate(courses, 1):
                print(f"{number}. {course.name}\n=========================")
            selected = select_course(courses, input("Select course: "))
            print(f"Selected: {selected.name}")
            session.page.goto(urljoin(session.page.url, selected.url))
            quizzes = list_quizzes(session.page)
            for number, quiz in enumerate(quizzes, 1):
                label = quiz.remaining if quiz.remaining is not None else "?"
                print(f"{number}. {quiz.name} - remaining: {label}")
            chosen = select_quizzes(quizzes, input("=========================\n Select quizzes (numbers or all): "))
            print("Selected quizzes: " + ", ".join(quiz.name for quiz in chosen))
            config = build_config(args.attempt, args.module, args.auto, chosen)
            print(f"Attempts: {config.attempts}")
            print(f"Auto-submit: {'on' if config.auto_submit else 'off'}")
            if config.module_text:
                print(f"Context modules: {len(config.module_text)} characters loaded")
            answer = input("Confirm run? [y/N]: ").strip().lower()
            if answer not in ("y", "yes"):
                print("Program terminated.")
                return 0
            print("Run confirmed; Executing.")
            llm_config = load_llm_config(KEY_DIR / "LLM.json")
            for quiz in chosen:
                result = run_quiz(
                    session.page,
                    quiz,
                    llm_config,
                    config.module_text,
                    attempts=config.attempts,
                    auto_submit=config.auto_submit,
                )
                if config.auto_submit:
                    overview = read_overview(
                        session.page, quiz.name, submitted=result.submitted
                    )
                    print(format_overview(overview))
                print(
                    f"+++++++++++++++++++++++++++++++++++++++++++++\n"
                    f"{quiz.name}: answered {result.answered}, skipped {result.skipped}, "
                    f"submitted {result.submitted}, score {result.score}"
                )
            return 0
        return 0
    except (
        ConnectivityError,
        LoginError,
        CourseSelectionError,
        ConfigError,
        LLMError,
        ModuleError,
        QuizSelectionError,
        FileNotFoundError,
        ValueError,
    ) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
