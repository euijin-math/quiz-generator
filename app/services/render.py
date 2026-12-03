"""Render a validated Quiz as a LaTeX document (week 3, Tue).

Our code owns the format: Claude only fills in the content (stem, parts, ...),
and app/templates/quiz.tex.j2 decides how it looks.
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.schemas.quiz import CHOICE_LETTERS, Quiz

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

# LaTeX uses { } everywhere, so Jinja's default {{ }} / {% %} would be confusing.
# These delimiters are a common choice for LaTeX templates.
_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    block_start_string="<%",
    block_end_string="%>",
    variable_start_string="<<",
    variable_end_string=">>",
    comment_start_string="<#",
    comment_end_string="#>",
    trim_blocks=True,  # drop the newline after a <% ... %> line
    lstrip_blocks=True,  # drop spaces before a <% ... %> on its own line
    keep_trailing_newline=True,
    autoescape=False,  # our text fields are LaTeX fragments: do not escape them
    undefined=StrictUndefined,  # a typo like << quiz.titel >> raises an error
)


def render_quiz(quiz: Quiz, *, with_answers: bool = False) -> str:
    """Return the LaTeX source of quiz; include solutions if with_answers is True."""
    template = _env.get_template("quiz.tex.j2")
    return template.render(
        quiz=quiz, with_answers=with_answers, choice_letters=CHOICE_LETTERS
    )


# Check it without any API call (uses the test helpers to build a Quiz):
#   uv run python -c "
#   from app.schemas.quiz import Quiz
#   from app.services.render import render_quiz
#   from tests.test_schemas import make_question, make_part
#   quiz = Quiz(title='Demo', questions=[
#       make_question(),
#       make_question(type='short_answer', parts=[make_part(type='short_answer')] * 2),
#       make_question(type='free_response')])
#   print(render_quiz(quiz, with_answers=True))
#   "
#
#   Then paste the output into Overleaf and check that it compiles.
