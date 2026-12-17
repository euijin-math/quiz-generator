"""Tests for app/services/verify.py.

Run with: uv run pytest tests/test_verify.py -v
"""

import os
from tokenize import TokenError

import pytest
from sympy import (
    Float,
    Integer,
    Rational,
    pi,
    sin,
    sqrt,
)
from sympy.parsing.sympy_parser import parse_expr

from app.services.verify import (
    GLOBAL_DICT,
    LOCAL_DICT,
    TRANSFORMATIONS,
    AnswerParseError,
    parse_value,
    values_match,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("9/2", Rational(9, 2), id="fraction"),
        pytest.param("2^3", Integer(8), id="caret-is-power"),
        pytest.param("sqrt(2)/2", sqrt(2) / 2, id="square-root"),  # pyright: ignore[reportOperatorIssue] - SymPy's `/` lacks type hints
        pytest.param("0.5", Float("0.5"), id="decimal"),
        pytest.param("pi*2", pi * Integer(2), id="pi"),
        pytest.param("log(8, 2)", Integer(3), id="logarithm"),
        pytest.param("sin(1/2)", sin(Rational(1, 2)), id="trigonometry"),
        pytest.param("1" * 200, Integer("1" * 200), id="max-length"),
    ],
)
def test_parse_value_returns_number(text, expected):
    expr = parse_value(text)
    assert expr == expected


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        pytest.param("", "is empty", id="no-string"),
        pytest.param("  ", "is empty", id="white-space-only"),
        pytest.param("1" * 201, "characters long", id="over-max-length"),
        pytest.param("5*x^2-2", "has variables", id="has-variable"),
        pytest.param("sin(1", "not a valid expression", id="syntax-error"),
        pytest.param("eval(1)", "not a valid expression", id="not-allowed-function"),
        pytest.param("1/0", "not a finite real", id="not-finite"),
        pytest.param("log(-1)", "not a finite real", id="imaginary"),
        pytest.param("acos(2)", "not a finite real", id="not-real"),
    ],
)
def test_parse_value_rejects(text, reason):
    with pytest.raises(AnswerParseError, match=reason):
        parse_value(text)


@pytest.mark.parametrize(
    ("text", "reason", "cause"),
    [
        pytest.param("sin(1", "not a valid expression", TokenError, id="syntax-error"),
        pytest.param(
            "eval(1)", "not a valid expression", NameError, id="not-allowed-function"
        ),
    ],
)
def test_parse_value_rejects_and_records_cause(text, reason, cause):
    with pytest.raises(AnswerParseError, match=reason) as exc_info:
        parse_value(text)
    assert isinstance(exc_info.value.__cause__, cause)


@pytest.mark.parametrize(
    "char",
    ["_", "'", '"', "[", "]", "{", "}", ";", "=", ":", "\\", "@", "#", "!", "\t", "\n"],
)
def test_parse_value_rejects_not_allowed_characters(char):
    with pytest.raises(AnswerParseError, match="not allowed"):
        parse_value(f"1{char}2")


@pytest.mark.parametrize("attack", ["__import__('os').getcwd()", "os.getcwd()"])
def test_parse_value_does_not_run_attack_code(monkeypatch, attack):
    calls = []

    def fake_getcwd():
        calls.append("getcwd")
        return "/fake"

    monkeypatch.setattr(os, "getcwd", fake_getcwd)
    with pytest.raises(AnswerParseError):
        parse_value(attack)
    assert calls == []


@pytest.mark.parametrize(
    ("attack", "error"),
    [
        pytest.param("__import__('os').getcwd()", NameError, id="dunder-import"),
        pytest.param("os.getcwd()", AttributeError, id="attribute-access"),
    ],
)
def test_parse_expr_does_not_run_attack_code(monkeypatch, attack, error):
    calls = []

    def fake_getcwd():
        calls.append("getcwd")
        return "/fake"

    monkeypatch.setattr(os, "getcwd", fake_getcwd)
    with pytest.raises(error):
        parse_expr(
            attack,
            local_dict=LOCAL_DICT,
            global_dict=GLOBAL_DICT,
            transformations=TRANSFORMATIONS,
        )
    assert calls == []


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        pytest.param("sqrt(2)/2", "1/sqrt(2)", True, id="different-shape"),
        pytest.param("(1+sqrt(2))^2", "3+2*sqrt(2)", True, id="expansion"),
        pytest.param("333/1000", "1/3", False, id="rounding-is-not-allowed"),
        pytest.param(
            "exp(pi*sqrt(163))", "640320^3+744", False, id="float-would-be-fooled"
        ),
        pytest.param("0.496", "11*exp(-2)/3", True, id="float-and-exact-values"),
        pytest.param("3.14", "pi", True, id="pi-is-three-point-one-four"),
        pytest.param("0.333", "1/3", True, id="within-rel-tol"),
        pytest.param("0.22", "0.224", False, id="out-of-rel-tol"),
        pytest.param("0.100", "0.10049", False, id="known-cost-3-sig-fig"),
        pytest.param("2", "2.0", True, id="integer-vs-decimal"),
        pytest.param("0", "0.0000000009", True, id="within-abs-tol"),
        pytest.param("0", "0.0000000011", False, id="out-of-abs-tol"),
        pytest.param("0.001", "0.0009", False, id="abs-tol-is-only-a-floor"),
        pytest.param("1.0*10^400", "2*10^400", False, id="float-overflows-to-inf"),
        pytest.param("10^400", "10^400", True, id="big-exact-value"),
    ],
)
def test_values_match(a, b, expected):
    result = values_match(a, b)
    assert result == expected
    assert values_match(b, a) == result


@pytest.mark.parametrize(
    ("a", "b"),
    [
        pytest.param("sin(1", "0.75", id="invalid-a"),
        pytest.param("4*exp(3)", "arctan(pi)", id="invalid-b"),
    ],
)
def test_values_match_invalid_input_raises_answer_parse_error(a, b):
    with pytest.raises(AnswerParseError):
        values_match(a, b)
