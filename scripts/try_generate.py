"""Try the generator end to end: PDF → Claude (JSON) → Quiz → LaTeX → PDF.

Run with:  uv run python -m scripts.try_generate samples/Sample1.pdf 5
           uv run python -m scripts.try_generate samples/Sample1.pdf 5 "Focus on R code"
Output:    out/generate/<pdf name>.json   Claude's raw JSON
           out/generate/<pdf name>.tex    rendered with answers
           out/generate/<pdf name>.pdf    compiled by tectonic
           (the out/ folder is git-ignored)

This is a throwaway test script; the real command-line tool is quiz.py.
Every run is a paid API call.
"""

import sys
import time
from pathlib import Path

from app.services.generator import generate_questions
from app.services.pdf import compile_pdf
from app.services.render import render_quiz

# Prices in USD per 1M tokens (Claude Opus 5.5). Rough estimate only.
INPUT_PRICE_PER_MTOK = 4.00
OUTPUT_PRICE_PER_MTOK = 20.00

OUT_DIR = Path("out/generate")

if len(sys.argv) not in (3, 4):
    print(
        'Usage: uv run python -m scripts.try_generate <path/to/file.pdf> <n> ["prompt"]'
    )
    sys.exit(1)

pdf_path = Path(sys.argv[1])
n = int(sys.argv[2])
user_prompt = sys.argv[3] if len(sys.argv) == 4 else ""

start = time.perf_counter()
result = generate_questions(pdf_path.read_bytes(), n, user_prompt)
elapsed = time.perf_counter() - start

OUT_DIR.mkdir(parents=True, exist_ok=True)
json_path = OUT_DIR / f"{pdf_path.stem}.json"
json_path.write_text(result.original_text, encoding="utf-8")

cost = (
    result.input_tokens / 1_000_000 * INPUT_PRICE_PER_MTOK
    + result.output_tokens / 1_000_000 * OUTPUT_PRICE_PER_MTOK
)
print(f"Saved JSON:    {json_path}")
print(f"Time:          {elapsed:.1f} s")
print(f"Input tokens:  {result.input_tokens}")
print(f"Output tokens: {result.output_tokens}")
print(f"Cost:          ${cost:.4f}")
print(
    "Questions:     "
    + ", ".join(f"{q.type} ({len(q.parts)} parts)" for q in result.quiz.questions)
)

# The API call is done (and paid for) at this point; the rest is free.
tex_path = OUT_DIR / f"{pdf_path.stem}.tex"
tex_path.write_text(render_quiz(result.quiz, with_answers=True), encoding="utf-8")
print(f"Saved LaTeX:   {tex_path}")

pdf_out = OUT_DIR / f"{pdf_path.stem}.pdf"
pdf_out.write_bytes(compile_pdf(tex_path.read_text(encoding="utf-8")))
print(f"Saved PDF:     {pdf_out}")
