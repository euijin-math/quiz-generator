"""Make a quiz that compiles, asking Claude to fix its answer when it doesn't.

One attempt = request_quiz → parse_quiz → render_quiz → compile_pdf.
If a step fails with an error Claude can fix, the error goes back to Claude
in the same conversation and we try again, up to max_attempts in total.
"""

import re
from dataclasses import dataclass

from anthropic.types.beta import BetaMessageParam
from pydantic import ValidationError

from app.schemas.quiz import QuestionType, Quiz
from app.services.generator import (
    GenerationError,
    StoppedEarlyError,
    WrongQuestionCountError,
    build_fix_message,
    build_user_content,
    parse_quiz,
    request_quiz,
)
from app.services.pdf import LatexCompileError, compile_pdf
from app.services.render import render_quiz

# Total number of API calls for one quiz: the first try + 1 retry.
MAX_ATTEMPTS = 2


@dataclass(frozen=True)
class QuizResult:
    quiz: Quiz
    original_text: str  # Claude's JSON from the attempt that worked
    attempts: int  # how many API calls it took
    input_tokens: int  # summed over ALL attempts (failed ones cost money too)
    output_tokens: int
    fixes: list[str]  # the error details sent back to Claude, one per retry


class AttemptsExhaustedError(GenerationError):
    """Raised when every attempt failed with an error Claude could have fixed.

    last_text: Claude's JSON from the last attempt (for the failure log).
    details:   why the last attempt was rejected.
    """

    def __init__(self, attempts: int, last_text: str, details: str) -> None:
        self.attempts = attempts
        self.last_text = last_text
        self.details = details
        super().__init__(
            f"No valid quiz after {attempts} attempts. Last error:\n{details}"
        )


def describe_latex_errors(errors: list[str], tex: str) -> str:
    """Add the .tex line each tectonic error points to."""
    tex_lines = tex.splitlines()
    lines = []
    for error in errors:
        lines.append(error)
        match = re.search(r"quiz\.tex:(\d+):", error)
        if match is not None:
            line_no = int(match.group(1))
            if 1 <= line_no <= len(tex_lines):
                tex_line = tex_lines[line_no - 1]
                lines.append(f"\tline {line_no}: {tex_line}")
    return "\n".join(lines)


def make_quiz(
    pdf_bytes: bytes,
    n: int,
    user_prompt: str = "",
    *,
    max_attempts: int = MAX_ATTEMPTS,
    type_counts: dict[QuestionType, int] | None = None,
) -> QuizResult:
    """Ask Claude for a quiz and retry with error feedback until it compiles.

    The returned quiz is known to compile (with answers);
    rendering and compiling the final PDF is up to the caller.
    Raises:
        StoppedEarlyError: Claude stopped before finishing (not retried).
        AttemptsExhaustedError: every attempt had a fixable error.
    """
    if max_attempts < 1:
        raise ValueError(f"max_attempts must be at least 1, got {max_attempts}.")
    messages: list[BetaMessageParam] = [
        {
            "role": "user",
            "content": build_user_content(
                pdf_bytes=pdf_bytes,
                n=n,
                user_prompt=user_prompt,
                type_counts=type_counts,
            ),
        }
    ]
    input_tokens = 0
    output_tokens = 0
    fixes: list[str] = []

    for attempt in range(1, max_attempts + 1):
        reply = request_quiz(messages)
        input_tokens += reply.input_tokens
        output_tokens += reply.output_tokens

        if reply.stop_reason != "end_turn":
            raise StoppedEarlyError(reply.stop_reason)

        try:
            quiz = parse_quiz(reply.text, n)
            tex = render_quiz(quiz, with_answers=True)
            compile_pdf(tex)  # only checks if it compiles
        except ValidationError as e:
            error_list = []
            for error in e.errors():
                if not error["loc"]:
                    error_list.append(error["msg"])
                else:
                    loc = ".".join(str(part) for part in error["loc"])
                    error_list.append(f"{loc}: {error['msg']}")
            details = "\n".join(error_list)
        except WrongQuestionCountError as e:
            details = str(e)
        except LatexCompileError as e:
            details = describe_latex_errors(e.errors, tex)
        else:
            return QuizResult(
                quiz=quiz,
                original_text=reply.text,
                attempts=attempt,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                fixes=fixes,
            )
        fixes.append(details)
        messages.append({"role": "assistant", "content": reply.text})
        messages.append(build_fix_message(details))
    raise AttemptsExhaustedError(max_attempts, reply.text, details)
