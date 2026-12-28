# 09 Constrained output
**Question.** If the server forces the answer into a JSON schema, does accuracy or generated-token count change?
**Method.** Nine reading and honesty templates of v2 (27 questions) answered with a response-format constraint (`{trovato: boolean, risposta: string}`), no tools, small token limit; the grader sees the `risposta` field. Comparison file: the free-answer run of the same configuration in `../04-reasoning-configs`. Code: `src/constrained-output/`.
**Limits.** One repetition, 27 questions.
**Derived tables.** `../tidy/quality_runs.csv`, `../tidy/quality_answers.csv`.
