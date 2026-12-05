from dataclasses import dataclass
from pathlib import Path

from dalms.modules import load_module_text
from dalms.quizzes import Quiz


class ConfigError(Exception):
    """The run parameters are invalid for the selected quizzes."""


@dataclass(frozen=True)
class RunConfig:
    attempts: int
    auto_submit: bool
    module_text: str


def build_config(
    attempts: int, module_paths: list[Path], auto_submit: bool, quizzes: list[Quiz]
) -> RunConfig:
    if attempts < 1:
        raise ConfigError("invalid attempt count")
    if not quizzes:
        raise ConfigError("no quizzes selected")
    if any(quiz.remaining is not None and quiz.remaining < attempts for quiz in quizzes):
        raise ConfigError("attempt count exceeds remaining attempts")
    return RunConfig(
        attempts=attempts,
        auto_submit=auto_submit,
        module_text=load_module_text(module_paths),
    )
