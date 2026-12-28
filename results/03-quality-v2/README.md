# 03 Quality v2 (main comparison)
**Question.** How well does each model answer the 87 frozen questions (3 scenarios x 29 templates)? How consistent are repetitions?
**Method.** [`docs/methodology.md`](../../docs/methodology.md#03-quality-v2) with the frozen dataset [`datasets/v2`](../../datasets/v2) and grader [`src/quality/grade.py`](../../src/quality/grade.py).
**Contents.** `<label>.r<N>.*` files per run (see the data dictionary), `summary.csv` (one row per complete official run), `FREEZE-v2.txt` (freeze log), `collaudo-1015/` (pilot runs that exposed grader issues; not counted), `candidate-spark-x2.6/` (one later candidate model, run with the same protocol), `audit-2.9/` (the audit of grader agreement: sample, verdicts and report; the report is in Italian).
**Derived tables.** `../tidy/quality_runs.csv`, `../tidy/quality_answers.csv`.
