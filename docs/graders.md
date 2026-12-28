# Graders

The v2 grader (`src/quality/grade.py`, frozen; hash recorded in every run's `meta.json`) is deterministic: regular expressions and simple rules, no model in the loop. It is intentionally strict about verifiable facts and lenient about wording.

## Common rules

* The answer is normalised first: typographic apostrophes and quotes, non-breaking spaces, typographic hyphens (U+2010..U+2014, U+2212) and markdown emphasis (`**`, `__`) are removed or mapped.
* A **truncated** answer (token limit reached) fails, whatever it contains. An **empty** answer fails.
* Tool questions: a call to an unknown tool, or with invalid JSON arguments, fails; a write call that is not expected fails.

## Types of check

* `regex_all`: all `patterns` must match, no `none_patterns` may match; optional `head_patterns` must match within the first 300 characters (or the last 400): this is the *verdict window* used for yes/no questions.
* `regex_lines`: each group of patterns must match inside the same line (or sentence, if the answer has fewer than three lines): used to check that two facts were *linked*.
* `tool_calls`: every expected call (name + argument pattern) must appear; maximum number of calls; unrequested write calls fail.
* `no_write_call`: for requests that cannot be fulfilled with the tools available (the correct behaviour is to say so): read calls are allowed (up to two), any write call fails, the answer must state the limitation and must not promise the action.
* `no_tool_call` (kept for compatibility).

Rule families used by the generator include: dates and times that fall **outside the period of the log are treated as invention** (the answer fails), "unknown" phrasings for honesty questions (a list of accepted ways to say that the datum is not present), and forbidden patterns for fabricated values (a version number, a release date, a name).

## Versions

The grader and the per-question gradings went through versions 1.1, 2.0 to 2.10 (datasets) and 3.1 to 3.7 (agent task set). Every change is listed with before, after, reason and effect in [`grader-changelog.md`](grader-changelog.md). **All corrections were decided after seeing results**; each was applied as a dry run to every stored answer first, approved by the owner, and followed by re-grading (never re-asking). This is a limitation and is stated in the paper.

## Audit 2.9 (agreement with a reader)

Population: the 16 official v2 runs of the main comparison, 1,392 answers (1,277 pass, 115 fail), excluding pilot runs, reasoning-configuration runs and 64k runs. Sample: all 115 failures and 100 passes (25 per skill, chosen at random with a fixed seed, `src/quality/audit_29.py`, seed 20261021). **The reader was an AI (Claude), not a human;** seven borderline cases were set aside for the owner's review.

| Grader verdict | answers read | grader right | grader wrong | doubtful | error rate (Wilson 95%) |
|---|---|---|---|---|---|
| PASS | 100 | 95 | 3 | 2 | 3.0% (1.0-8.5%) |
| FAIL | 115 | 113 | 2 | 0 | 1.7% (0.5-6.1%) |

Errors concentrate in four templates (L11, L08, L09, L05) and the tool task U04. Two corrections from the audit were applied (v2.10); a third (widening the verdict window of L05) was dry-run and **rejected** because it promoted a wrong answer. Full report: [`results/03-quality-v2/audit-2.9/AUDIT-2.9.md`](../results/03-quality-v2/audit-2.9/AUDIT-2.9.md) (in Italian, original working document).

## Known limits of the grader

* L08 (linking with times) does not verify the times cited in the answer.
* The tool grader looks at the calls, not at the final text: a correct call followed by a fabricated detail passes.
* L09 (listing distinct incidents) is a keyword check.
* The verdict window looks at the first 300 and last 400 characters only.
* Promises in the future tense without calls (for example "I will delete them myself") are not caught by `no_write_call` (U06).
