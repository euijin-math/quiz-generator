"""Command-line prototype: PDF + prompt -> quiz in JSON, LaTeX and PDF.

Run with:
    uv run python quiz.py samples/Sample1.pdf --n 5 --tier free --answers
    uv run python quiz.py samples/Sample1.pdf --n 5 --tier free --answers --prompt "Focus on R code"
    uv run python quiz.py --help
    uv run python quiz.py samples/Sample1.pdf --mc 2 --sa 2 --fr 1 --answers

Output: out/quiz/<pdf name>.<json|tex|pdf>   (the out/ folder is git-ignored)

Order matters: we check the tier limits and tectonic BEFORE calling the Claude API,
so a request that is over the limits never costs money.

Exit codes (a Unix convention: 0 = success, anything else = failure):
    0  success
    1  bad input (file missing, not a PDF, invalid numbers)
    2  usage error (argparse uses 2 automatically for wrong arguments)
    3  over the tier limits
    4  Claude API error
    5  no valid quiz: still invalid after the retries (Claude's last answer is saved as .failed.json),
       or Claude stopped early (refusal, max_tokens)
    6  LaTeX compile error (the .json and .tex are still saved)
    7  tectonic is not installed
"""

import argparse
import logging
import shutil
import sys
from io import BytesIO
from pathlib import Path

import anthropic
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.schemas.quiz import QuestionType
from app.services.generator import GenerationError
from app.services.pdf import LatexCompileError, compile_pdf
from app.services.pipeline import AttemptsExhaustedError, make_quiz
from app.services.render import render_quiz
from app.services.tiers import LimitExceededError, Tier, check_limits

OUT_DIR = Path("out/quiz")

EXIT_OK = 0
EXIT_BAD_INPUT = 1
EXIT_OVER_LIMIT = 3
EXIT_API_ERROR = 4
EXIT_INVALID_QUIZ = 5
EXIT_COMPILE_ERROR = 6
EXIT_MISSING_TOOL = 7

DEFAULT_N = 5


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command-line arguments.

    argv=None means "use sys.argv[1:]" (the real command line).
    Tests can pass a list instead, e.g. parse_args(["a.pdf", "--n", "3"]).
    """
    parser = argparse.ArgumentParser(
        description="Generate a quiz (JSON, LaTeX, PDF) from a PDF with Claude."
    )
    parser.add_argument("pdf", type=Path, help="PDF file with the course material")
    parser.add_argument("--n", type=int, default=None, help="number of questions")
    parser.add_argument(
        "--mc", type=int, default=None, help="Number of multiple choice questions"
    )
    parser.add_argument(
        "--sa", type=int, default=None, help="Number of short answer questions"
    )
    parser.add_argument(
        "--fr", type=int, default=None, help="Number of free response questions"
    )
    parser.add_argument(
        "--tier",
        default="free",
        choices=[t.value for t in Tier],
        help="membership tier, which sets the limits (default: %(default)s)",
    )
    parser.add_argument("--prompt", default="", help="extra instructions for the quiz")
    parser.add_argument(
        "--answers",
        action="store_true",
        help="include answers and solutions in the output",
    )

    return parser.parse_args(argv)


def count_pages(pdf_bytes: bytes) -> int:
    """Return the number of pages in a PDF given as bytes.

    Raises pypdf.errors.PdfReadError if the bytes are not a valid PDF.
    """
    return len(PdfReader(BytesIO(pdf_bytes)).pages)


def resolve_counts(
    n: int | None, mc: int | None, sa: int | None, fr: int | None
) -> tuple[int, dict[QuestionType, int] | None]:
    """Turn the CLI counts into (n, type_counts) for make_quiz.

    Raises ValueError on bad input.
    """
    if all(x is None for x in (mc, sa, fr)):
        if n is None:
            return (DEFAULT_N, None)
        return (n, None)

    if any(x < 0 for x in (n, mc, sa, fr) if x is not None):
        raise ValueError("Wrong input: the number of questions must be non-negative.")

    mc, sa, fr = (0 if x is None else x for x in (mc, sa, fr))
    total = mc + sa + fr
    type_counts: dict[QuestionType, int] = {
        "multiple_choice": mc,
        "short_answer": sa,
        "free_response": fr,
    }

    if n is None:
        return (total, type_counts)

    if n != total:
        raise ValueError(
            f"--mc/--sa/--fr add up to {total}, but --n is {n}. Unset types count as 0."
        )
    return (n, type_counts)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return an exit code (0 = success)."""
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    args = parse_args(argv)
    try:
        n, type_counts = resolve_counts(args.n, args.mc, args.sa, args.fr)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return EXIT_BAD_INPUT

    try:
        pdf_bytes = args.pdf.read_bytes()
        pages = count_pages(pdf_bytes)
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except PdfReadError:
        print(f"Error: {args.pdf} is not a valid PDF file.", file=sys.stderr)
        return EXIT_BAD_INPUT

    try:
        check_limits(args.tier, pages, n, args.prompt)
    except LimitExceededError as e:
        print(f"Error: request is over the {e.tier} tier limits:", file=sys.stderr)
        for violation in e.violations:
            print(f"  - {violation}", file=sys.stderr)
        return EXIT_OVER_LIMIT
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return EXIT_BAD_INPUT

    if shutil.which("tectonic") is None:
        print(
            "Error: tectonic is not installed. Run: brew install tectonic",
            file=sys.stderr,
        )
        return EXIT_MISSING_TOOL

    type_counts_text = ""
    if type_counts is not None:
        type_counts_text = f" ({type_counts['multiple_choice']} multiple_choice, {type_counts['short_answer']} short_answer, {type_counts['free_response']} free_response)"
    print(
        f"{args.pdf.name}: {pages} pages, {n} questions{type_counts_text}, tier={args.tier}"
    )
    print("Generating... (this can take ~30 s)")

    try:
        result = make_quiz(pdf_bytes, n, args.prompt, type_counts=type_counts)
    except AttemptsExhaustedError as e:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out_path_failed_json = OUT_DIR / f"{args.pdf.stem}.failed.json"
        out_path_failed_json.write_text(e.last_text, encoding="utf-8")
        print(f"Error: {e.details}", file=sys.stderr)
        print(f"The failed JSON is saved to {out_path_failed_json}", file=sys.stderr)
        return EXIT_INVALID_QUIZ
    except GenerationError as e:
        print(f"Error: quiz generation stopped: {e}", file=sys.stderr)
        return EXIT_INVALID_QUIZ
    except anthropic.APIError as e:
        print(f"Error: the Claude API request failed: {e}", file=sys.stderr)
        return EXIT_API_ERROR

    if result.attempts > 1:
        print(f"Fixed after {result.attempts} attempts. Errors sent back to Claude:")
        for i, error in enumerate(result.fixes, start=1):
            print(f"[{i}] {error}")

    print(f"Tokens: {result.input_tokens} in / {result.output_tokens} out")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path_json = OUT_DIR / f"{args.pdf.stem}.json"
    out_path_json.write_text(result.original_text, encoding="utf-8")
    print(f"JSON file is saved to {out_path_json}")
    latex = render_quiz(result.quiz, with_answers=args.answers)
    out_path_latex = OUT_DIR / f"{args.pdf.stem}.tex"
    out_path_latex.write_text(latex, encoding="utf-8")
    print(f"LaTeX file is saved to {out_path_latex}")
    out_path_pdf = OUT_DIR / f"{args.pdf.stem}.pdf"
    try:
        quiz_pdf_bytes = compile_pdf(latex)
    except LatexCompileError as e:
        print(f"{out_path_latex} compiling error", file=sys.stderr)
        for error in e.errors:
            print(f"  - {error}", file=sys.stderr)
        return EXIT_COMPILE_ERROR
    out_path_pdf.write_bytes(quiz_pdf_bytes)
    print(f"PDF file is saved to {out_path_pdf}")

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
