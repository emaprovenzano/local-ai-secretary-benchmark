# 02 Quality v1 (historic)
**Question.** First attempt at the quality comparison with a 29-question dataset (one scenario), run before the dataset and graders were frozen.
**Why kept.** Transparency: it exposed grader weaknesses that led to v2 (see [`docs/grader-changelog.md`](../../docs/grader-changelog.md)). It is not used for the final comparison.
**Contents.** One `*.jsonl/.csv/.meta.json/.console.log` per model, retry logs for truncated answers (`retry4096`, `retry8192`), re-grade logs, `summary.csv`, `summary_by_type.csv`, and `toolcall-checks/` (short tool-calling checks of three models).
**Derived table.** `../tidy/quality_v1_answers.csv`.
