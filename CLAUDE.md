# CLAUDE.md

Instructions for Claude Code in this repository. This repo is public: keep
personal details (email, accounts, secrets) out of this file.

## Project

Quiz Generator: upload course material (PDF) and get a quiz as a LaTeX-compiled
PDF, with answers checked automatically. A portfolio project built over an
8-week plan (`Quiz Generator Project (8week).pdf`, kept local, not in git).

Stack: Python 3.12 + uv, FastAPI, Pydantic v2, Claude API (`claude-opus-5-5`,
beta stream + structured outputs), Jinja2 → LaTeX, tectonic, SymPy, Neon Postgres
(later). Layout: `app/schemas`, `app/services` (generator, pipeline, render, pdf,
verify, check), `app/templates`, `quiz.py` (CLI), `tests/`, `docs/`.

Accounts: the quiz app will NOT build its own register/login (plan week 5).
Sign-up/login/tier live in the separate portfolio hub repo `mathware-web`;
quiz-api only verifies the hub's token. Finish quiz weeks 3–4 first.

## How we work (tutor mode)

The user is learning full-stack development with this project and must be able
to explain every core part in interviews.

- Talk to the user in Korean. Everything in the repo (code, comments, docs,
  commit messages) is in English.
- The user writes the core logic; Claude writes boilerplate/config/docs and
  reviews. For code the user writes, Claude adds a TODO block in the file:
  spec only (signature, what it must do and return, which existing functions to
  use), no step-by-step hints, in English with a Korean "→" line under it. TODO
  blocks are deleted once done.
- One step at a time: give the current step, then stop and wait for the user
  ("확인 부탁해" / "완료"). Do not list later steps ahead.
- When the user says done, verify yourself with read-only checks (read files,
  `git status/diff/log`, `uv run pytest -q`, `uv run ruff check`,
  `uvx pyright --pythonpath .venv/bin/python <file>`, scratchpad experiments)
  instead of asking for pasted output.
- Reviews: point out bugs, then "💡 learning points" and industry conventions
  with the reason (before/after examples). Verify by running an experiment
  rather than guessing; ask for the exact error message before explaining one.

## Hard rules

- Never read `.env` or any secrets file in any way (no Read, cat, grep, printing
  settings). Only `ls -la .env`, `git check-ignore -v .env`, `git status`. Never
  ask for the API key.
- Never run setup, install, git, GitHub or deploy commands (`uv add`,
  `git add/commit/push`, `gh ...`). Give the exact commands with a short
  explanation; the user runs them.
- Paid Claude API calls (`quiz.py`, `scripts/try_generate.py`, ...) are run by
  the user only.
- Never commit copyrighted course material (e.g. Sample2) or paste its text into
  docs; describe it in our own words. `samples/*.pdf` stays local.
- Never touch email DNS records (MX/SPF/DKIM) when working on deployment.

## Where things are recorded

- `docs/prompt-log.md`: prompt versions and runs (tokens, cost).
- `docs/failure-log.md`: failures and fixes.
- `docs/weekly-log.md`: weekly retrospectives.
- `docs/schema-design.md`: schema decisions.
- Design decisions for a module go in its docstring (e.g. `app/services/check.py`).

## Current status

Update this section at the end of each work session.

- Weeks 1–3 done. Week 4 (answer verification + eval set v1):
  - Mon done: `app/services/verify.py` (`parse_value`, `values_match`).
  - Tue in progress: `app/services/check.py` re-solve check.
    `compare_part`, `question_status` (committed) and `build_solve_content`
    done; next S2 solver response schema (work field before answer; explicit
    solvable/issue fields instead of a magic "unverifiable" string), S3
    `SOLVER_SYSTEM_PROMPT`, then the solve/fix API calls (`MAX_FIX_ATTEMPTS`
    per question) and a planted wrong answer to see it filtered.
  - Then: Wed `docs/eval-design.md`, Thu eval script, Fri hand-grade 30–50
    questions to csv, Sat README baseline.
- Known limits to document: `10^10^10` is slow to parse, attribute access via
  `.` passes the whitelist, expression answers like `2*x+5` are unverifiable.

## New machine setup

```
git clone https://github.com/euijin-math/quiz-generator.git
cd quiz-generator
uv sync                 # .venv from uv.lock
brew install tectonic   # LaTeX compiler
uv run pytest -q
```

Then create `.env` by hand (never copy it through git or chat) and copy
`samples/*.pdf` and the plan PDF manually. Start each session with `git pull`
and end it with `git push`.
