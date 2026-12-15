from pathlib import Path

import pytest
from pypdf import PdfWriter

import quiz
from quiz import DEFAULT_N, main, resolve_counts


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        pytest.param(
            (3, 1, 2, None),
            (3, {"multiple_choice": 1, "short_answer": 2, "free_response": 0}),
            id="n-matches-sum",
        ),
        pytest.param(
            (None, 1, 2, 3),
            (6, {"multiple_choice": 1, "short_answer": 2, "free_response": 3}),
            id="types-only",
        ),
        pytest.param(
            (4, 2, 2, None),
            (4, {"multiple_choice": 2, "short_answer": 2, "free_response": 0}),
            id="none-type-turn-0",
        ),
        pytest.param((None, None, None, None), (DEFAULT_N, None), id="nothing"),
        pytest.param((3, None, None, None), (3, None), id="n-only"),
        pytest.param(
            (None, 2, None, None),
            (2, {"multiple_choice": 2, "short_answer": 0, "free_response": 0}),
            id="auto-fill-n-and-0",
        ),
    ],
)
def test_resolve_counts(args, expected):
    assert resolve_counts(*args) == expected


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        pytest.param((3, 1, None, None), "add up to", id="sum-does-not-match"),
        pytest.param((3, 1, 4, -2), "must be non-negative", id="negative-input"),
    ],
)
def test_resolve_counts_raises_value_error_for_invalid_numbers(args, expected):
    with pytest.raises(ValueError, match=expected):
        resolve_counts(*args)


def fake_make_quiz(*args, **kwargs):
    pytest.fail("make_quiz must not be called")


@pytest.fixture
def one_page_pdf(tmp_path: Path) -> Path:
    """Write a blank 1-page PDF into tmp_path and return its path."""
    path = tmp_path / "one_page.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(path)
    return path


@pytest.mark.parametrize(
    ("args", "exit_code"),
    [
        pytest.param(["--n", "3", "--mc", "1"], quiz.EXIT_BAD_INPUT, id="invalid-sum"),
        pytest.param(["--mc", "-1"], quiz.EXIT_BAD_INPUT, id="negative-question"),
        pytest.param(["--mc", "99"], quiz.EXIT_OVER_LIMIT, id="over-tier-limit"),
    ],
)
def test_main_returns_error_code(monkeypatch, args, exit_code, one_page_pdf):
    monkeypatch.setattr(quiz, "make_quiz", fake_make_quiz)
    argv = [str(one_page_pdf)] + args
    assert main(argv) == exit_code
