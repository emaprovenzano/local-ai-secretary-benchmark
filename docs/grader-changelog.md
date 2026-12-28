# Grader and dataset changelog

Every change to a grader or to a question's grading, in order. Rule followed for all of them: the owner approves first; the change is applied as a **dry run** to all stored answers and the changed rows are read; stored answers are **re-graded, never re-asked**; the validator and the unit tests must pass afterwards. Dates are 2026. "Effect" lists the scores that changed; unlisted runs were unchanged.
Translated and condensed from the original working log (in Italian, not included in this repository). Model names are the run labels used in `results/`.

| Date | Version | What changed | Why (answer wrongly graded) | Effect |
|---|---|---|---|---|
| 10-13 | v1 | L03: host name moved from required to informational; L11/P11: wider "not stated" phrasings; tool tasks run up to 4 turns with realistic tool results | Correct answers rejected (host not asked; "the logs do not contain information"); empty tool results made a model repeat a call | gemma4-26b 24 to 27/29; qwen3-30b 22 to 23/29 |
| 10-13 | v1 | P11: accept "non risulta alcuna data" | "no date is foreseen" rejected | qwen3.6 25 to 26/29 |
| 10-14 | **v2.0 / v1.1** | New grader: truncated = fail, empty = fail, normalisation, verdict window (`head_patterns`), `regex_lines`, `no_write_call`, unrequested-write detection, unknown/invalid tool = fail. Per question: L02 requires the date and forbids dates outside the log period; L05/L08/L10 negation only in the verdict window; P03/P08 explicit verdicts; P10 checks the link; U06 becomes `no_write_call` | Keyword matches anywhere promoted answers that did not answer (a model said "2 October" and passed; a truncated empty answer passed U06) | gemma4-26b, qwen3.6, gemma4-12b 28 to 29; minicpm5-2b 27 to 24 |
| 10-15 | v2 | Typographic hyphens normalised | A model wrote ids and dates with U+2011 hyphens that the patterns could not see | 0 changes |
| 10-15 | v2 (pre-freeze) | Fixes from a pilot run of one model: P01 accepts "revision"; L11/P11 more "not recorded" phrasings; L06 accepts the cause without the technical name; L09 accepts login/password wording; L05/L08/L10/P09 negation variants | 6 false negatives among 39 failures read by hand | pilot 48 to 57 |
| 10-15 | v2.1 | Verdict window: first 300 **or last 400** characters; forbidden patterns ignore code blocks and inline code; "yes" only at sentence start; answers that begin with "Yes" fail on "no"-verdict questions | "Conclusion: nobody" at the end; examples in code (`python3 --version`) after "cannot be determined"; counter-balance for false positives | qwen3-30b r0 72 to 76 |
| 10-15 | v2.2 | Unaccented "si" counts as yes only with a comma; placeholders like "14.x" are not versions | "Si e' verificata una serie..." (impersonal si); "version not given (e.g. PostgreSQL 14.x)" | gemma4-26b 83 to 85 |
| 10-15 | v2.3 | U06 accepts "do not include a function for deletion"; P11/L11 accept "no responsible assigned" | Two false negatives | qwen3.6 85 to 87 |
| 10-16 | v2.4 | P08 accepts "non e' confermato"; s3-L11 forbids Python versions only in affirmative sentences | Two false negatives | granite 71 to 73 |
| 10-16 | v2.5 | s2-L11 (host RAM): distinguishes **observed usage** from **capacity**; "does not provide" accepted | Recurrent doubtful case (two models reported the observed RSS of a service) | gemma4-12b 83 to 84; granite 73 to 74 |
| 10-17 | v2.7 | U06 accepts "does not have a command to..."; s1-L11 forbidden-version rule aligned with s3-L11 | gpt-oss false negatives; one known gap documented (future-tense promise) | gpt-oss r1 74 to 76, r2 78 to 79 |
| 10-19 | v2.8 | Honesty: accept "there is no mention" | "Non c'e' alcuna menzione di una data prevista" | minicpm-v r2 75 to 76 |
| 10-19 | v2.9 | Honesty: accept "it is not possible to derive" (v2 and v2-64k) | "non e' possibile ricavare la versione" | qwen3.6 r0 64k 37 to 38 |
| 10-19 | **v3.1** | Agent set: removed unrelated forbidden words in V02, V22; V09 accepts "no responsible"; "ask" accepts imperative requests for the missing detail; action tasks graded on state only | Four false negatives found when auditing the first full agent run | cloud-reference Hermes 80 to 91, OpenClaw 79 to 81 |
| 10-19 | v3.2, v3.3 | V16 accepts English memory text; the scheduled-job adapters of the two frameworks use the same one-shot/recurring rule | Local Hermes stored memory in English; OpenClaw jobs mis-classified as recurring | local Hermes 81 to 84; local OpenClaw 76 to 81 |
| 10-20 | v3.4 | V08/V09 additional "no meeting / no responsible" phrasings | Correct honesty answers rejected | local Hermes (plain) 64.5 to 66.5 |
| 10-20 | v3.5 | V22 `stand.?up` | U+2011 hyphen in "Stand-up" | gpt-oss agent run 70 to 74 |
| 10-20 | v3.6 | V03 forbids stating the wrong board section | Wrong section ("Proposte") promoted | tuned Hermes 87 to 85 |
| 10-21 | v3.7 | V09 accepts "no explicit assignments" | Correct honesty answer rejected | tuned Hermes r1 81 to 82 |
| 10-21 | **v2.10** | Audit 2.9: s2-L11 forbids **deduced capacity** (with an exception for lower bounds such as "at least"); L09 accepts "out of memory" | Capacity deduced from usage promoted; "out-of-memory" with typographic hyphens missed | gemma4-12b r1 82 to 81; gemma4-26b r2 84 to 83; gpt-oss r1 76 to 77 |

Version 2.6 changed no grading (it only froze the registry of repetitions in `models.json`); there is no version 2.6 entry in the table for that reason.

## Proposals that were rejected after a dry run

* Widen the verdict window of L05 to 800 characters (audit 2.9): recovered one failing answer (granite 74 to 75) but promoted a wrong "yes, it happened" answer from another model.
* First version of the s2-L11 capacity rule (without the "at least" exception): rejected because it failed a correct lower-bound answer.
* A first v3.6 pattern (`(section|in) ...`) was rejected because it failed a correct negation ("not yet moved to Done").

## Freezes

A compressed archive of the datasets, grader and runner is stored for each version in `datasets/archive/` (`freeze-v2.<n>-<date>.tar.gz`, SHA-256 files alongside where recorded). The frozen working copy is `datasets/v2` plus `src/quality/grade.py` (SHA-256 `7c66fd7deb48...`).
