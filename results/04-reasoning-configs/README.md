# 04 Reasoning configurations
**Question.** What does limiting or disabling reasoning cost in accuracy, and what does it save in time?
**Method.** Same dataset and harness as study 03; the reasoning model run with reasoning disabled through the chat template, with a server-side reasoning budget of 1,024 and of 2,048 tokens; a second model run with reasoning off. Registry: `configs/models/models-2.8b.json`. Runs are outside the v2 freeze (they use it read-only).
**Contents.** `<label>.r<N>.*` per configuration and `summary.csv`.
**Derived tables.** `../tidy/quality_runs.csv`, `../tidy/quality_answers.csv` (study column `04-reasoning-configs`).
