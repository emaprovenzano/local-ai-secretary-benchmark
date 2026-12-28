# 06 Counting tools
**Question.** Can counting, filtering and listing be given to deterministic tools instead of the model?
**Method.** The counting/listing questions of v2 and v2-64k, same prompts and grader, plus generic tools (see [`docs/methodology.md`](../../docs/methodology.md#06-counting-tools)). `v2/` and `v2-64k/` = round 1 (regex line search + grouped counts, 3 repetitions). `round2-v2/` and `round2-v2-64k/` = round 2 on the questions still failing (date filters, message-shape grouping tool, protection against repeated identical calls, one extra sentence in the system prompt; 3 repetitions). Registries: `configs/models/models-conteggi*.json`. Code: `src/counting-tools/`.
**Note.** In round 2 the tools and the prompt changed together, so their separate effects cannot be told apart; the round-2 tools were designed after seeing the round-1 failures.
**Derived tables.** `../tidy/quality_runs.csv`, `../tidy/quality_answers.csv`.
