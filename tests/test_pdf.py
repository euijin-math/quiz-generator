"""Tests for app/services/pdf.py (week 3, Wed).

Most of these run the real tectonic program, so they are integration tests:
slower than unit tests, and skipped on machines without tectonic.

Run with:  uv run pytest tests/test_pdf.py -v
"""

import shutil
import subprocess

import pytest

from app.schemas.quiz import MAX_PARTS, Quiz
from app.services.pdf import LatexCompileError, compile_pdf
from app.services.render import render_quiz
from tests.factories import make_part, make_question

# Put @needs_tectonic on every test that runs the real tectonic.
needs_tectonic = pytest.mark.skipif(
    shutil.which("tectonic") is None, reason="tectonic is not installed"
)

VALID_TEX = r"\documentclass{exam}\begin{document}Hi $x^2$\end{document}"
BROKEN_TEX = r"\documentclass{exam}\begin{document}Hi $x^2\end{document}"


@needs_tectonic
def test_valid_latex_compiles_to_pdf():
    pdf = compile_pdf(VALID_TEX)
    assert pdf.startswith(b"%PDF-")


@needs_tectonic
def test_broken_latex_raises_compile_error():
    with pytest.raises(LatexCompileError) as exc_info:
        compile_pdf(BROKEN_TEX)
    errors = exc_info.value.errors
    assert errors
    assert all(error.startswith("error:") for error in errors)
    assert any("Missing $" in error for error in errors)


@needs_tectonic
@pytest.mark.parametrize("with_answers", [True, False])
@pytest.mark.parametrize("type", ["multiple_choice", "short_answer", "free_response"])
def test_render_quiz_compiles(type, with_answers):
    quiz = Quiz.model_validate(
        {
            "title": "Demo",
            "questions": [
                make_question(
                    type=type, parts=[make_part(type=type) for _ in range(MAX_PARTS)]
                ),
            ],
        }
    )
    latex = render_quiz(quiz, with_answers=with_answers)
    pdf = compile_pdf(latex)
    assert pdf.startswith(b"%PDF-")


def test_missing_tectonic_raises_error(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="brew install tectonic"):
        compile_pdf(VALID_TEX)


def fake_run(*args, **kwargs):
    raise subprocess.TimeoutExpired(cmd="tectonic", timeout=60)


def test_timeout_raises_compile_error(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/local/bin/tectonic")
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(LatexCompileError, match="tectonic timed out") as exc_info:
        compile_pdf(VALID_TEX)
    assert isinstance(exc_info.value.__cause__, subprocess.TimeoutExpired)
