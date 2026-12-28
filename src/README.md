# Source code
Standard-library Python and POSIX shell. The scripts were written for a fixed working layout (`llm-eval-synth/`, `bench/`, `hermes-bench/` side by side) and find their data with paths relative to their own folder. They are kept **unmodified** (their hashes are recorded in the run metadata); `reproduce/materialize.py` rebuilds that layout. Docstrings and console messages are in Italian (the working language); the behaviour is documented in `docs/`.

| Folder | Purpose |
|---|---|
| `quality/` | dataset generators (`gen.py`, `gen_v3.py`), the graders (`grade.py`, `grade_v3.py`), the quality runner (`run_v2.py`, v1: `run_eval.py`), tool simulator, validators, grader audit, result summaries, unit tests |
| `counting-tools/` | deterministic tools (regex line search, grouped counts, date filters, message-shape grouping) and their runners and tests (study 06) |
| `memory-bandwidth/` | production-setting memory run and the synthetic bandwidth stress (study 07) |
| `constrained-output/` | JSON-schema constrained-answer runner (study 09) |
| `kb-retrieval/` | KB generator, search tools (grep, FTS5), summary writer, runner, tests (study 08) |
| `serving-and-speed/` | `run.sh` (benchmark wrapper), `serve.sh` (server wrapper), `memwatch.sh`, `envsnap.sh`, chain scripts that queue runs, model download script |
| `agents/` | logging proxy, scenario runners for the two agent frameworks, task-set runner, summariser (study 10) |

Derived-data tooling in `tools/` (outside `src/`) is new code written for this repository, in English.
