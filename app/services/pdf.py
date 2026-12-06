"""Compile LaTeX source into a PDF with tectonic (week 3, Wed).

tectonic is a self-contained LaTeX engine: it downloads the packages it needs
on first use and reruns TeX as often as needed. Install: `brew install tectonic`.

What we learned by running it by hand:
- exit code 0 → the PDF was written; non-zero → it failed and no PDF exists.
- Errors go to stderr. The useful summary lines look like
      error: quiz.tex:4: Missing $ inserted
  followed by a long raw TeX log.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path


class LatexCompileError(Exception):
    """Raised when tectonic fails.

    errors: the "error: ..." lines from tectonic's stderr,
            e.g. ["error: quiz.tex:4: Missing $ inserted"].
    """

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def compile_pdf(tex: str, *, timeout: float = 60) -> bytes:
    """Compile LaTeX source with tectonic and return the PDF file's bytes."""

    if shutil.which("tectonic") is None:
        raise RuntimeError("tectonic is not installed. Run: brew install tectonic")

    with tempfile.TemporaryDirectory() as tmp:
        tex_path = Path(tmp) / "quiz.tex"
        pdf_path = Path(tmp) / "quiz.pdf"  # tectonic writes the PDF next to the .tex
        tex_path.write_text(tex, encoding="utf-8")

        try:
            result = subprocess.run(
                ["tectonic", str(tex_path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as e:
            raise LatexCompileError([f"tectonic timed out after {timeout} s"]) from e

        if result.returncode != 0:
            errors = [
                line for line in result.stderr.splitlines() if line.startswith("error:")
            ]
            if not errors:
                errors = result.stderr.splitlines()[-5:]
            raise LatexCompileError(errors)

        return pdf_path.read_bytes()


# Check it (no API call):
#   uv run python - <<'EOF'
#   from app.services.pdf import compile_pdf, LatexCompileError
#   pdf = compile_pdf(r"\documentclass{exam}\begin{document}Hi $x^2$\end{document}")
#   print(len(pdf), pdf[:5])
#   try:
#       compile_pdf(r"\documentclass{exam}\begin{document}Hi $x^2\end{document}")
#   except LatexCompileError as e:
#       print("caught:", e)
#   EOF
#
#   (the first should print a size and b'%PDF-'; the second should be caught)
