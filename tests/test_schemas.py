"""Unit tests for app/schemas/quiz.py (week 3, Mon).

Run with:  uv run pytest tests/test_schemas.py -v
"""

import pytest
from pydantic import ValidationError

from app.schemas.quiz import (
    CHOICE_LETTERS,
    MAX_PARTS,
    NUM_CHOICES,
    Part,
    Question,
    Quiz,
)


def make_part(type="multiple_choice", **overrides) -> dict:
    """Return a valid Part dict. Pass keyword arguments to change fields."""
    if type == "multiple_choice":
        part = {
            "prompt": "Which of the following computes the probability of tossing 3 heads if you toss a fair coin 5 times?",
            "choices": [f"choice {letter}" for letter in CHOICE_LETTERS],
            "answer": CHOICE_LETTERS[0],
            "answer_value": None,
            "solution": "There is no solution",
        }

    elif type == "short_answer":
        part = {
            "prompt": "Find the probability of tossing 3 heads if you toss a fair coin 5 times.",
            "choices": None,
            "answer": "$_5C_3 0.5^3 0.5^2$",
            "answer_value": "0.3125",
            "solution": "In the binomial formula $_nC_r p^r (1-p)^{(n-r)}$, $p = 0.5$, n = 5, r = 3",
        }

    elif type == "free_response":
        part = {
            "prompt": "Derive the binomial distribution formula",
            "choices": None,
            "answer": "$_nC_r p^r (1-p)^{(n-r)}$",
            "answer_value": None,
            "solution": "Consider a binomial experiment whose outcomes are S and F. If you run this experiment for n times and you are interested in getting exactly r number of S and (n-r) number of F...",
        }

    else:
        raise ValueError(f"unknown question type: {type!r}")

    return {**part, **overrides}


def make_question(
    type="multiple_choice",
    **overrides,
) -> dict:
    """Make a valid question"""
    question = {
        "type": type,
        "difficulty": "easy",
        "topic": "binomial distribution",
        "stem": "stem",
        "figure": None,
    }
    if "parts" not in overrides:
        question["parts"] = [make_part(type=type)]
    return {**question, **overrides}


@pytest.mark.parametrize(
    "type",
    [
        pytest.param(
            "multiple_choice",
            id="multiple-choice",
        ),
        pytest.param(
            "short_answer",
            id="short-answer",
        ),
        pytest.param(
            "free_response",
            id="free-response",
        ),
    ],
)
def test_correct_question(type):
    q = Question.model_validate(make_question(type=type))
    assert q.type == type


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        pytest.param(
            {"type": "essay", "parts": [make_part()]}, "short_answer", id="wrong-type"
        ),
        pytest.param({"difficulty": "expert"}, "difficulty", id="unknown-difficulty"),
        pytest.param({"parts": []}, "parts", id="zero-parts"),
        pytest.param(
            {"parts": [make_part() for _ in range(MAX_PARTS + 1)]},
            "parts",
            id="too-many-parts",
        ),
        pytest.param({"stem": ""}, "stem", id="empty-stem"),
    ],
)
def test_invalid_question_is_rejected(overrides, expected):
    with pytest.raises(ValidationError, match=expected):
        Question.model_validate(make_question(**overrides))


def test_zero_question_quiz():
    with pytest.raises(ValidationError, match="at least"):
        Quiz(title="Binomial Distribution", questions=[])


@pytest.mark.parametrize(
    ("choices", "expected"),
    [
        pytest.param(
            [f"choice {letter}" for letter in CHOICE_LETTERS[: NUM_CHOICES - 1]],
            f"at least {NUM_CHOICES} items",
            id="too-few-choices",
        ),
        pytest.param(
            [f"choice {letter}" for letter in CHOICE_LETTERS + "Z"],
            f"at most {NUM_CHOICES} items",
            id="too-many-choices",
        ),
    ],
)
def test_number_of_choices(choices, expected):
    with pytest.raises(ValidationError, match=expected):
        Part.model_validate(make_part(choices=choices))


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        pytest.param(
            {"type": "multiple_choice", "parts": [make_part(choices=None)]},
            "must be choices",
            id="no-choice-multiple-choice",
        ),
        pytest.param(
            {
                "type": "short_answer",
                "parts": [
                    make_part(
                        type="short_answer",
                        choices=[f"choice {letter}" for letter in CHOICE_LETTERS],
                    )
                ],
            },
            "non multiple",
            id="choices-in-non-multiple-choice",
        ),
        pytest.param(
            {
                "type": "short_answer",
                "parts": [make_part(type="short_answer", answer_value=None)],
            },
            "must have the answer value",
            id="no-answer-value-short-answer",
        ),
        pytest.param(
            {"type": "multiple_choice", "parts": [make_part(answer_value="0.0123")]},
            "should not be",
            id="answer-value-in-multiple-choice",
        ),
        pytest.param(
            {
                "type": "free_response",
                "parts": [make_part(type="free_response", answer_value="0.0123")],
            },
            "should not be",
            id="answer-value-in-free-response",
        ),
    ],
)
def test_question_validator_rules(overrides, expected):
    with pytest.raises(ValidationError, match=expected):
        Question.model_validate(make_question(**overrides))


def test_error_message_names_the_wrong_part():
    with pytest.raises(ValidationError, match="Part 2"):
        Question.model_validate(
            make_question(
                type="multiple_choice",
                parts=[make_part(), make_part(type="short_answer")],
            )
        )


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param("Q", id="not-in-answer-choice"),
        pytest.param("a", id="lower-case"),
        pytest.param("AB", id="two-letters"),
    ],
)
def test_invalid_answer_in_multiple_choice(answer):
    with pytest.raises(ValidationError, match="one letter from"):
        Question.model_validate(make_question(parts=[make_part(answer=answer)]))
