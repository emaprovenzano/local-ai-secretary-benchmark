# 05 Long context (64k)
**Question.** Does answer quality degrade when the logs are padded to about 40k tokens (context 65,536)?
**Method.** Dataset [`datasets/v2-64k`](../../datasets/v2-64k) (13 templates x 3 scenarios), same harness and graders.
**Contents.** `<label>.r<N>.*` per run and `summary.csv`.
**Derived tables.** `../tidy/quality_runs.csv`, `../tidy/quality_answers.csv` (study column `05-long-context-64k`).
