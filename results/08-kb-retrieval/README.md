# 08 Knowledge-base retrieval
**Question.** Which way of finding the right note works best: substring search + open file (`grep`), SQLite FTS5 with BM25 (`fts`), FTS5 enriched with model-written summaries and key questions (`fts+`), or the whole KB in the prompt (`full`)?
**Method.** [`docs/methodology.md`](../../docs/methodology.md#08-knowledge-base-retrieval); datasets [`datasets/kb-retrieval`](../../datasets/kb-retrieval). File names: `<corpus>-<method>-r<rep>.jsonl` (`s` = 190 notes, `xl` = 715 notes, `xl-regola` = 715 notes with an added two-step rule in the system prompt, `prova` = pilot, `ftsp` = fts+).
**Limits.** Synthetic corpus; summaries are written by the same model that answers; the 190-note comparison has one repetition.
**Derived table.** `../tidy/kb_retrieval_answers.csv`.
