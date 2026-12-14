"""Unit tests for app/services/pipeline.py (make_quiz and its retry loop).

make_quiz calls Claude (paid) and tectonic (slow). Here both are replaced by
fakes, so we can script exactly what "Claude" answers on each attempt and
check how the loop reacts. Free, fast, no API key, no tectonic.

Run with:  uv run pytest tests/test_pipeline.py -v
"""

import copy
import json

import pytest
from anthropic.types.beta import BetaMessageParam

from app.services import pipeline
from app.services.generator import Reply, StoppedEarlyError
from app.services.pdf import LatexCompileError
from app.services.pipeline import (
    AttemptsExhaustedError,
    QuizResult,
    describe_latex_errors,
    make_quiz,
)
from tests.factories import make_question

PDF = b"%PDF-1.4 fake"  # make_quiz only base64-encodes it; never opened


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
#
# Why patch `pipeline.request_quiz` and not `generator.request_quiz`?
# pipeline.py does `from app.services.generator import request_quiz`, which
# copies the name into pipeline's own namespace. make_quiz looks the name up
# THERE, so that is the one to replace. Rule: patch where it is looked up.


def quiz_text(n: int) -> str:
    """Return valid quiz JSON with n questions (what a good Claude answer looks like)."""
    return json.dumps(
        {"title": "Demo", "questions": [make_question() for _ in range(n)]}
    )


def reply(
    text: str,
    *,
    stop_reason: str | None = "end_turn",
    input_tokens: int = 100,
    output_tokens: int = 10,
) -> Reply:
    """Build one fake Claude reply."""
    return Reply(
        text=text,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        stop_reason=stop_reason,
    )


class FakeClaude:
    """Stands in for request_quiz: returns the scripted replies in order.

    calls[i] is a snapshot of the messages sent on attempt i+1.
    It must be a deep copy: make_quiz keeps appending to the SAME list, so
    without the copy every entry would show the final conversation.
    """

    def __init__(self, replies: list[Reply]) -> None:
        self.replies = list(replies)
        self.calls: list[list[BetaMessageParam]] = []

    def __call__(self, messages: list[BetaMessageParam]) -> Reply:
        self.calls.append(copy.deepcopy(messages))
        if not self.replies:
            raise AssertionError("make_quiz called Claude more times than scripted")
        return self.replies.pop(0)


class FakeCompiler:
    """Stands in for compile_pdf.

    outcomes: one entry per call. None = success, a list of strings =
    raise LatexCompileError with those error lines. When the list runs out,
    every further call succeeds.
    """

    def __init__(self, outcomes: list[list[str] | None] | None = None) -> None:
        self.outcomes = list(outcomes or [])
        self.calls = 0

    def __call__(self, tex: str) -> bytes:
        self.calls += 1
        if self.outcomes:
            errors = self.outcomes.pop(0)
            if errors is not None:
                raise LatexCompileError(errors)
        return b"%PDF fake output"


def install(
    monkeypatch: pytest.MonkeyPatch,
    replies: list[Reply],
    compile_outcomes: list[list[str] | None] | None = None,
) -> tuple[FakeClaude, FakeCompiler]:
    """Replace Claude and tectonic inside pipeline.py; return the fakes to inspect."""
    claude = FakeClaude(replies)
    compiler = FakeCompiler(compile_outcomes)
    monkeypatch.setattr(pipeline, "request_quiz", claude)
    monkeypatch.setattr(pipeline, "compile_pdf", compiler)
    return claude, compiler


def test_first_attempt_succeeds(monkeypatch):
    claude, _ = install(monkeypatch, [reply(quiz_text(3))])

    result = make_quiz(PDF, n=3)

    assert result.attempts == 1
    assert len(claude.calls) == 1
    assert result.fixes == []


# ---------------------------------------------------------------------------
# describe_latex_errors (pure function, no fakes needed)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("k", [1, 4, 6])
def test_describe_latex_errors_adds_the_line_it_points_to(k):
    tex = "line_1\nline_2\nline_3\nline_4\nline_5\nline_6"
    line = f"error: quiz.tex:{k}: Missing $ inserted"
    error_msg = describe_latex_errors([line], tex)
    lines = error_msg.splitlines()
    assert len(lines) == 2
    assert lines[0] == line
    assert lines[1].endswith(f"line_{k}")


def test_describe_latex_errors_keeps_error_msg_for_invalid_line_number():
    tex = "line_1\nline_2\nline_3\nline_4\nline_5\nline_6"
    line = "error: quiz.tex:99: Missing $ inserted"
    assert describe_latex_errors([line], tex) == line


def test_describe_latex_errors_without_line_number_keeps_lines_without_a_number():
    tex = "demo tex"
    line = "error: something bad happened inside XeTeX; its output follows:"
    assert describe_latex_errors([line], tex) == line


# ---------------------------------------------------------------------------
# make_quiz: the retry loop
# ---------------------------------------------------------------------------


def assert_retried_once(claude: FakeClaude, result: QuizResult, bad_text: str) -> None:
    """Check that make_quiz failed once, sent the error back, and then succeeded."""

    assert result.attempts == 2
    assert len(claude.calls) == 2
    assert len(result.fixes) == 1
    assert len(claude.calls[0]) == 1
    assert len(claude.calls[1]) == 3
    content = claude.calls[1][2]["content"]
    assert claude.calls[1][1]["role"] == "assistant"
    assert claude.calls[1][2]["role"] == "user"
    assert claude.calls[1][1]["content"] == bad_text
    assert isinstance(content, str)
    assert result.fixes[0] in content


def test_invalid_json_is_sent_back_and_fixed(monkeypatch):
    invalid_json = quiz_text(3)[:-10]
    claude, _ = install(
        monkeypatch,
        [reply(text=invalid_json), reply(quiz_text(3))],
    )
    result = make_quiz(PDF, n=3)
    bad_text = invalid_json
    assert_retried_once(claude, result, bad_text=bad_text)
    assert result.fixes[0].startswith("Invalid JSON")


def test_wrong_question_count_is_sent_back_and_fixed(monkeypatch):
    bad_text = quiz_text(4)
    claude, _ = install(
        monkeypatch,
        [reply(bad_text), reply(quiz_text(3))],
    )
    result = make_quiz(PDF, n=3)
    assert_retried_once(claude, result, bad_text=bad_text)
    assert "Expected 3 questions" in result.fixes[0]


def test_latex_error_is_sent_back_and_fixed(monkeypatch):
    three_quiz_text = quiz_text(3)
    claude, compiler = install(
        monkeypatch,
        [reply(three_quiz_text), reply(three_quiz_text)],
        [["error: quiz.tex:1: Missing $ inserted"], None],
    )
    result = make_quiz(PDF, n=3)
    bad_text = three_quiz_text
    assert_retried_once(claude, result, bad_text=bad_text)
    assert "error: quiz.tex:1: Missing $ inserted" in result.fixes[0]
    assert compiler.calls == 2


@pytest.mark.parametrize("max_attempts", [1, 2, 3])
def test_all_attempts_failing_raises_attempts_exhausted_error(
    monkeypatch, max_attempts
):
    bad_texts = [quiz_text(4 + i) for i in range(max_attempts)]
    claude, _ = install(monkeypatch, [reply(t) for t in bad_texts])
    with pytest.raises(AttemptsExhaustedError) as exc_info:
        make_quiz(PDF, n=3, max_attempts=max_attempts)
    error = exc_info.value
    assert error.attempts == max_attempts
    assert len(claude.calls) == max_attempts
    assert error.last_text == bad_texts[-1]


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_max_token_or_refusal_raises_stopped_early_error(monkeypatch, stop_reason):
    claude, _ = install(monkeypatch, [reply(quiz_text(3), stop_reason=stop_reason)])
    with pytest.raises(StoppedEarlyError) as exc_info:
        make_quiz(PDF, n=3, max_attempts=4)
    assert len(claude.calls) == 1
    assert exc_info.value.stop_reason == stop_reason


def test_tokens_are_summed_over_all_attempts(monkeypatch):
    """Check if make_quiz records all input and output tokens correctly."""
    install(
        monkeypatch,
        [
            reply(quiz_text(4), input_tokens=100, output_tokens=7),
            reply(quiz_text(3), input_tokens=150, output_tokens=371),
        ],
    )
    result = make_quiz(PDF, n=3)
    assert result.input_tokens == 250
    assert result.output_tokens == 378


def test_consecutive_calls_do_not_share_fixes(monkeypatch):
    install(monkeypatch, [reply(quiz_text(1)), reply(quiz_text(3))])
    first = make_quiz(PDF, n=3)
    assert len(first.fixes) == 1
    install(monkeypatch, [reply(quiz_text(3))])
    result = make_quiz(PDF, n=3)
    assert result.fixes == []
    assert len(first.fixes) == 1


def test_zero_max_attempts_raises_value_error_and_claude_is_never_called(monkeypatch):
    claude, _ = install(monkeypatch, [reply(quiz_text(3))])
    with pytest.raises(ValueError, match="max_attempts"):
        make_quiz(PDF, n=3, max_attempts=0)
    assert len(claude.calls) == 0
