"""Re-solve check: a second Claude call solves each question again (week 4, Tue).

The first call writes a question and its answer. A second, separate call gets
the question WITHOUT the answer and solves it. If the two answers differ, at
least one of them is wrong.

Design decisions (2026-12-17):
- Checked types: multiple_choice (compare letters) and short_answer (compare
  answer_values with values_match). free_response has no checkable answer.
- The solver gets the question only: no answer, no solution (so it is not
  pulled toward "yes, that is right") and no PDF (a question must be
  self-contained; a question that cannot be solved without the PDF is itself
  a problem worth flagging). The figure is sent if there is one.
- One solver call per question: questions stay independent, and a failure
  affects one question only.
- Three results per part, because "we could not check" is not evidence that
  the answer is wrong:
    match         both answers read and equal
    mismatch      both answers read and different: one of them is wrong
    unverifiable  an answer could not be read (AnswerParseError)
- On mismatch or unverifiable: send that one question with BOTH answers
  (neutral labels, original not identified) and ask which is right; take the
  fixed question back, put it in place of the old one, and check it again.
  At most MAX_FIX_ATTEMPTS fix requests per question; after that, keep the
  last result and report it to the user instead of failing the whole quiz.
"""

from typing import Literal

from app.schemas.quiz import CHOICE_LETTERS, QuestionType
from app.services.verify import AnswerParseError, values_match

CheckStatus = Literal["match", "mismatch", "unverifiable"]


def compare_part(
    question_type: QuestionType, original: str, solved: str
) -> CheckStatus:
    """Compare if the two answers match: the original answer and the solver's answer.

    Return
      - "match" if the two answers match
      - "mismatch" if the two answers disagree
      - "unverifiable" if one of the answer is invalid.
        (e.g. When AnswerParseError is raised for short_answer question.
              When the answer_key is not one of the letter in CHOICE_LETTERS for multiple_choice question.)

    Raises
      - ValueError if the question type is "free_response".
    """
    if question_type == "short_answer":
        try:
            match = values_match(original, solved)
        except AnswerParseError:
            return "unverifiable"
        return "match" if match else "mismatch"

    if question_type == "multiple_choice":
        if original not in list(CHOICE_LETTERS) or solved not in list(CHOICE_LETTERS):
            return "unverifiable"
        return "match" if original == solved else "mismatch"

    raise ValueError(
        f"Question type should be either 'multiple_choice' or 'short_answer'; received {question_type!r}."
    )


def question_status(statuses: list[CheckStatus]) -> CheckStatus:
    """Return status of a question.

    If list of status of each part of question includes:
      - "mismatch", then return "mismatch"
      - "unverifiable", but not "mismatch", then return "unverifiable"
      - "match" only, then return "match"

    If a part has "mismatch" status, the original answer and the solver's answer
    contradicts. This question cannot be sent to the user and needs to be
    addressed with the top priority.

    If a part has "unverifiable" status, it is not verified that the two
    answers match.
    """
    if not statuses:
        raise ValueError("the statuses list is empty")
    if "mismatch" in statuses:
        return "mismatch"
    if "unverifiable" in statuses:
        return "unverifiable"
    return "match"
