"""Unit tests for app/services/render.py (week 3, Tue).

Run with:  uv run pytest tests/test_render.py -v
"""

import pytest

from app.schemas.quiz import (
    CHOICE_LETTERS,
    MAX_PARTS,
    NUM_CHOICES,
    Quiz,
)
from app.services.render import render_quiz
from tests.factories import make_part, make_question


def render_one(question: dict | None = None, *, with_answers: bool = False) -> str:
    """Render a quiz that contains just this one question."""
    if question is None:
        question = make_question()
    latex = render_quiz(
        Quiz.model_validate({"title": "Demo", "questions": [question]}),
        with_answers=with_answers,
    )
    return latex


@pytest.mark.parametrize(
    ("with_answers", "expected"),
    [
        pytest.param(True, True, id="show-answer"),
        pytest.param(False, False, id="do-not-show-answer"),
    ],
)
def test_answer_key(with_answers, expected):
    question = make_question()
    latex = render_one(question, with_answers=with_answers)
    prompt = question["parts"][0]["prompt"]
    assert (r"\printanswers" in latex) == expected
    assert prompt in latex


@pytest.mark.parametrize(
    ("parts", "num_parts", "has_parts_env"),
    [
        pytest.param([make_part()], 0, False, id="one-part"),
        pytest.param(
            [make_part() for _ in range(MAX_PARTS)],
            MAX_PARTS,
            True,
            id="max-number-parts",
        ),
    ],
)
def test_parts(parts, num_parts, has_parts_env):
    question = make_question(parts=parts)
    latex = render_one(question)
    assert latex.count(r"\part ") == num_parts
    assert (r"\begin{parts}" in latex) == has_parts_env


@pytest.mark.parametrize(
    ("type", "num_choices", "num_correct"),
    [
        pytest.param(
            "multiple_choice", NUM_CHOICES - 1, 1, id="choices-exist-multiple-choice"
        ),
        pytest.param("short_answer", 0, 0, id="no-choices-in-short-answer"),
        pytest.param("free_response", 0, 0, id="no-choices-in-free-response"),
    ],
)
def test_choices_only_in_multiple_choice(type, num_choices, num_correct):
    question = make_question(type=type)
    latex = render_one(question)
    assert latex.count(r"\choice ") == num_choices
    assert latex.count(r"\CorrectChoice ") == num_correct


@pytest.mark.parametrize(
    "answer",
    [pytest.param(letter, id=f"choice-position-{letter}") for letter in CHOICE_LETTERS],
)
def test_correct_choice_position(answer):
    question = make_question(
        type="multiple_choice", parts=[make_part(type="multiple_choice", answer=answer)]
    )
    latex = render_one(question)
    assert rf"\CorrectChoice choice {answer}" in latex


def test_contents():
    stem = r"Let $X \sim \mathrm{Bin}(5, 0.5)$ ..."
    prompt = r"The population has mean of $\mu$ and standard deviation of $\sigma$,"
    answer = r"0.375 \pi"
    solution = r"Consider the formula of binomial distribution $_nC_x p^x \cdot (1-p)^{n-x}$..."
    question = make_question(
        type="short_answer",
        stem=stem,
        parts=[
            make_part(
                type="short_answer", prompt=prompt, answer=answer, solution=solution
            )
        ],
    )
    latex = render_one(question)
    assert stem in latex
    assert prompt in latex
    assert answer in latex
    assert solution in latex


def test_quiz_title():
    title = "Demo Title"
    question = make_question()
    latex = render_quiz(Quiz.model_validate({"title": title, "questions": [question]}))
    assert title in latex
