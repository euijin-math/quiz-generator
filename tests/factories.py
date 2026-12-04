from app.schemas.quiz import CHOICE_LETTERS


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
