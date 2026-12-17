"""Check numeric answers with SymPy (week 4, Mon).

A short_answer part has an `answer_value`: a SymPy-readable expression such as
"9/2", "sqrt(2)/2" or "11*exp(-2)/3". This module turns such text into a number
and decides whether two answers are the same value. Tuesday's second Claude call
(re-solving the question) and Thursday's eval use it.

SECURITY: answer_value comes from Claude, and Claude read a PDF and a prompt
written by our users. Treat it as untrusted input. sympy.sympify() and
parse_expr() run Python's eval() on the text, so
    sympify("__import__('os').getcwd()")
really calls os.getcwd(). Never pass answer_value to them without the checks
below.

SymPy docs:
    parse_expr:  https://docs.sympy.org/latest/modules/parsing.html
    (read the warning box about eval)
"""

import math
import re

from sympy import (
    E,
    Expr,
    Float,
    Integer,
    Rational,
    Symbol,
    acos,
    asin,
    atan,
    cos,
    exp,
    factorial,
    log,
    pi,
    simplify,
    sin,
    sqrt,
    tan,
)
from sympy.parsing.sympy_parser import convert_xor, parse_expr, standard_transformations

# Policy constants.
MAX_VALUE_LENGTH = 200
REL_TOL = 1e-3  # relative tolerance for decimals, see values_match
ABS_TOL = 1e-9  # floor for values near 0, see values_match
ALLOWED_CHARS = re.compile(r"[0-9a-zA-Z+*/^()., -]+")
LOCAL_DICT = {
    "sqrt": sqrt,
    "exp": exp,
    "log": log,
    "factorial": factorial,
    "pi": pi,
    "E": E,
    "sin": sin,
    "cos": cos,
    "tan": tan,
    "asin": asin,
    "acos": acos,
    "atan": atan,
}
# Names parse_expr writes into the code it evals. No "Function": unknown
# function names like sin2(1) or eval(1) then fail here with NameError.
GLOBAL_DICT = {
    "Integer": Integer,
    "Float": Float,
    "Symbol": Symbol,
    "Rational": Rational,
    "__builtins__": {},
}
TRANSFORMATIONS = standard_transformations + (convert_xor,)


class AnswerParseError(ValueError):
    """Raised when an answer_value is not a safe, plain number expression."""


def parse_value(text: str) -> Expr:
    """Turn an answer_value into a SymPy expression that is a single number.

    Raises AnswerParseError if the text is empty or too long, has a character
    that is not allowed, cannot be parsed with the allowed names, has variables,
    or is not a finite real number.
    """
    text_len = len(text)
    if text_len > MAX_VALUE_LENGTH:
        raise AnswerParseError(
            f"answer_value is {text_len} characters long; the limit is {MAX_VALUE_LENGTH}."
        )
    if not text.strip():
        raise AnswerParseError("answer_value is empty.")

    if ALLOWED_CHARS.fullmatch(text) is None:
        raise AnswerParseError(
            f"answer_value {text!r} has a character that is not allowed."
        )

    try:
        expr = parse_expr(
            text,
            local_dict=LOCAL_DICT,
            global_dict=GLOBAL_DICT,
            transformations=TRANSFORMATIONS,
        )
    # Catch everything: parse_expr can raise many types (SyntaxError, TokenError,
    # NameError, TypeError, ...), and any of them means "not a valid value".
    except Exception as e:
        raise AnswerParseError(
            f"answer_value {text!r} is not a valid expression: {e}"
        ) from e

    if expr.free_symbols:
        names = ", ".join(sorted(str(s) for s in expr.free_symbols))
        raise AnswerParseError(
            f"answer_value {text!r} has variables ({names}); it must be a number."
        )
    if expr.is_finite is not True or expr.is_real is not True:
        raise AnswerParseError(
            f"answer_value {text!r} is not a finite real number (got {expr})."
        )

    return expr


def values_match(a: str, b: str) -> bool:
    """Return True if the answer_values a and b are the same number.

    Exact values (no decimal point in either) must be equal exactly:
    simplify(a - b) == 0, so "sqrt(2)/2" matches "1/sqrt(2)" but no
    rounding is allowed.

    If either value has a decimal (a SymPy Float), both are turned into
    Python floats and compared with math.isclose. They match if EITHER
    tolerance is met:
        |a - b| <= max(REL_TOL * max(|a|, |b|), ABS_TOL)
    - REL_TOL = 1e-3 (0.1%) accepts a decimal rounded to 4 significant
      figures: "0.496" matches "11*exp(-2)/3)" (0.4963...), "3.14" matches
      "pi". It rejects a real mistake: "0.22" vs "0.224" (1.8%) is False.
      Known cost: 3 significant figures can be off by up to 0.5%, so
      "0.100" vs "0.10049" is False. A false negative only sends the
      question to a person; a false positive would let a wrong answer
      through, so we prefer this side.
    - ABS_TOL = 1e-9 only rescues values near 0, where the relative
      difference is always 100% ("0" vs "1e-10"). It wins over REL_TOL only
      when max(|a|, |b|) < ABS_TOL / REL_TOL (=1e-6); keep it that small.
    - If a float is not finite (e.g. "1.0*10^400" overflows to inf),
    return False: isclose(inf, inf) is True, which would be a false positive.

    Raises AnswerParseError if a or b is not a valid answer_value
    (see parse_value).
    """
    expr_a = parse_value(a)
    expr_b = parse_value(b)

    if expr_a.has(Float) or expr_b.has(Float):
        x, y = float(expr_a), float(expr_b)
        if not (math.isfinite(x) and math.isfinite(y)):
            return False
        return math.isclose(x, y, rel_tol=REL_TOL, abs_tol=ABS_TOL)

    return simplify(expr_a - expr_b) == 0  # pyright: ignore[reportOperatorIssue] - SymPy's `-` lacks type hints
