"""Tests for app/services/check.py

Run with: uv run pytest tests/test_check.py -v
"""

import pytest

from app.services.check import compare_part, question_status


def test_compare_part_raises_value_error_for_wrong_question_type():
    with pytest.raises(ValueError, match="Question type"):
        compare_part(
            question_type="free_response",
            original="original answer",
            solved="solver answer",
        )


@pytest.mark.parametrize(
    ("question_type", "original", "solved", "expected"),
    [
        pytest.param("short_answer", "sin(1)", "0.8414709848", "match"),
        pytest.param("short_answer", "1/2", "1/3", "mismatch"),
        pytest.param("short_answer", "sin(1", "0.8414709848", "unverifiable"),
        pytest.param("multiple_choice", "A", "A", "match"),
        pytest.param("multiple_choice", "A", "C", "mismatch"),
        pytest.param("multiple_choice", "A", "a", "unverifiable"),
        pytest.param("multiple_choice", "a", "A", "unverifiable"),
        pytest.param("multiple_choice", "B", "AB", "unverifiable"),
        pytest.param("multiple_choice", "A", "Z", "unverifiable"),
        pytest.param("multiple_choice", "Z", "A", "unverifiable"),
    ],
)
def test_compare_part(question_type, original, solved, expected):
    result = compare_part(question_type=question_type, original=original, solved=solved)
    assert result == expected


@pytest.mark.parametrize(
    ("status_list", "expected"),
    [
        pytest.param(
            ["match", "mismatch", "unverifiable"],
            "mismatch",
            id="mismatch-has-top-priority",
        ),
        pytest.param(
            ["unverifiable", "match", "mismatch"],
            "mismatch",
            id="mismatch-has-top-priority-regardless-of-order",
        ),
        pytest.param(
            ["match", "match", "mismatch"], "mismatch", id="mismatch-overrides-match"
        ),
        pytest.param(
            ["match", "unverifiable", "match"],
            "unverifiable",
            id="unverifiable-overrides-match",
        ),
        pytest.param(
            ["match", "match", "match"], "match", id="all-match-returns-match"
        ),
    ],
)
def test_question_status(status_list, expected):
    result = question_status(statuses=status_list)
    assert result == expected


def test_question_status_raises_value_error_for_empty_list():
    with pytest.raises(ValueError, match="empty"):
        question_status(statuses=[])
