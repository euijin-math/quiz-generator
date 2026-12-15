# Failure Log

Every time the quiz generator fails, or succeeds only after a retry, or produces a
quiz that is wrong: what happened, why, and what we did about it.

- Prompt versions and normal runs: `docs/prompt-log.md`.
- Sample2 is copyrighted course material: describe failures in our own words and
  never paste its text here (this repo is public).

## Kinds of failure

| Kind           | Caught by                                 | Exit code | Retried?         |
| -------------- | ----------------------------------------- | --------- | ---------------- |
| Schema         | Pydantic `ValidationError` (parse_quiz)   | 5         | yes              |
| Question count | `WrongQuestionCountError`                 | 5         | yes              |
| LaTeX compile  | `LatexCompileError` (tectonic)            | 5         | yes              |
| Stopped early  | `StoppedEarlyError` (refusal, max_tokens) | 5         | no               |
| API            | `anthropic.APIError`                      | 4         | no (SDK retries) |
| Wrong content  | a person (or the week 4 checks)           | 0         | no               |
| Layout         | a person; tectonic log `Overfull \hbox`   | 0         | no               |

"Exit 5 after retries" means every attempt failed; the last JSON is saved as
`out/quiz/<pdf name>.failed.json`. A run that exits 0 but printed
"Fixed after N attempts" is also a failure worth recording: it cost an extra call.
"Layout" means the PDF compiled but looks wrong (e.g. text runs out of the
solution box). tectonic reports it as a warning in its log, which `compile_pdf`
does not read yet.

## Week 3 Sat: all samples (prompt v4)

| Run | Sample         | Command (flags)                                  | Exit | Attempts | Time  | Input tokens | Output tokens | Cost  | Notes                                                                                                                                                                         |
| --- | -------------- | ------------------------------------------------ | ---- | -------- | ----- | ------------ | ------------- | ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 7   | Sample1        | --n 5 --answers                                  | 0    | 1        | 24.1s | 13,089       | 2,670         | $0.11 | mc 2 / sa 2 / fr 1. R code plain text again (no `\texttt`, unlike Run 6). `%` escaped as `\%`. All questions and answers are correct.                                         |
| 8   | Sample3        | --n 5 --answers                                  | 0    | 1        | 25.2s | 12,340       | 2,557         | $0.10 | mc 2 / sa 2 / fr 1 (same mix as Run 7). Calculus, no code. 6 pages but fewer input tokens than Sample1 (5 pages). All questions and answers are correct.                      |
| 9   | Sample2        | --n 5 --tier basic --answers                     | 0    | 1        | 41.1s | 33,214       | 4,340         | $0.22 | mc 2 / sa 2 / fr 1 (3rd time in a row). No figures. Input +1,892 vs week 2 (v2), the same increase as Sample1: the system prompt grew, not the PDF.                           |
| 10  | Sample1 (copy) | --n 3 --answers --prompt "...underscores, #, %%" | 0    | 1        | 31.7s | 13,148       | 3,198         | $0.12 | Stress test for code special characters. All escaped (`\_`, `\#`, `\%\%`) inside `\texttt{}`, one line each; compiled first try. Layout problems: see F-1.                        |

### Summary

- 4 runs, 4 valid on the first attempt: no schema, count, compile or API failure,
  and no retry. Total cost $0.55.
- Questions and answers checked by hand for Runs 7 and 8: all correct.
  Runs 9 and 10 not checked yet.
- With no type flags, Claude picked mc 2 / sa 2 / fr 1 for all three samples.
  Possibly a default habit for N = 5; check the mix spread in the week 4 eval.
- No figures in 18 questions (Runs 7–10). The prompt says draw a figure only
  if the question **requires** one (see prompt-log, open issues for v5).
- R code: plain text in Run 7, `\texttt{}` with every special character escaped
  in Run 10, where the prompt asked for `_`, `#` and `%%` on purpose. The compile
  failure feared since v3 did not happen even when provoked; the risk is lower
  than expected but not zero (plain-text code with `_` would still break).
- Input tokens: +1,892 for both Sample1 and Sample2 compared with week 2 (v2).
  The increase is the longer system prompt (a fixed cost on every request), not
  the PDF.
- The only problem found is a layout one (F-1).

## Failures

### F-1 — Long inline code runs out of the solution box

- Run: 10
- Kind: Layout
- Symptom: in Q3 (a), the solution mentions the code
  `all_counts[all_counts %% 2 == 0]` inside a sentence. The line breaks in the
  middle of the code and the rest sticks out of the solution box. Recompiling
  the .tex with `tectonic --keep-logs` shows three such lines:
  `Overfull \hbox` of 41.8pt (Q3 solution), 14.8pt and 4.6pt (Q2 and Q1: the
  question text follows the last code line with no line break).
- Cause: LaTeX breaks lines only at spaces, and `\texttt{}` is never hyphenated.
  `all\_counts[all\_counts` has no space, so it cannot be split and overflows.
- Fixed by: not fixed yet. Candidates: a prompt rule (long code on its own line,
  not inside a sentence; a line break after a code block), `\emergencystretch` in
  the template (helps only where there are spaces), and counting
  `Overfull \hbox` warnings from the tectonic log in the week 4 eval.
- Status: open.

<!--
Copy this block for each failure. Number them F-1, F-2, ...

### F-1 — <one-line title>

- Run: <run number from the table above>
- Kind: <Schema / Question count / LaTeX compile / Stopped early / API / Wrong content / Layout>
- Symptom: <what we saw: the error message, or what was wrong in the quiz>
- Cause: <why it happened; say if it is a guess>
- Fixed by: <retry loop / prompt change (v5) / code change / not fixed yet>
- Status: <open / fixed in commit ...>
-->
