# Data dictionary (raw files)

The one-row-per-observation tables in `results/tidy/` are described in [`results/tidy/README.md`](../results/tidy/README.md). This page describes the **raw files** they are derived from. Raw files are kept exactly as written by the harness; some field names are in Italian (the original working language) and are translated here.

## Quality runs (harness `run_v2.py` and derived runners): `<label>.r<rep>.*`

| File | Content |
|---|---|
| `<label>.r<N>.jsonl` | One JSON object per graded question. `uid`, `scenario`, `template`, `id`, `kind`, `skill`, `rep`; `ok` (1/0, the *current* grade after any re-grading), `detail` (grader details, failure reasons in `motivi`), `answer` (final text), `calls` (tool calls), `finish` (`stop` or `length`), `turns`, `raw_turns` (full server messages), `reasoning_content`, `usage` (prompt and completion tokens), `timings` and `timings_turns` (server timings: tokens per second, ms), `seconds`, `error`, `params_hash` |
| `<label>.r<N>.meta.json` | Run identity: `label`, `rep`, `start`/`end`, `official`, `complete`, `only` (subset re-asked), `params_hash` and `params`, `sha256` of the model file, manifest, grader, runner, tool simulator and `models.json`, `llama_cpp` commit, `host` (kernel, BIOS settings declared), `server` (command, properties, context size), `totals` (questions, passed, errors, truncated, seconds, tokens, per skill, per scenario), `regrades` (every re-grade: date, totals before/after, changed uids, old/new `params_hash`) |
| `<label>.r<N>.console.log`, `.server.console.log` | Runner output and server start log |
| `<label>.r<N>.only-<date>.*` | Partial re-runs of selected questions (pilot or repair); never counted in the official run |
| `<label>.r<N>.regrade*.console.log` | Output of re-grading passes |
| `summary.csv` | One row per complete official run: `label, rep, ok, n`, passes per scenario and per skill, truncated, errors, seconds, tokens, `official`, `n_ctx`, `date` |

Other fields used by derived runners: counting-tools rows add `n_tool_calls`, `tool_turns`, `answer_all_turns`; constrained-output rows add `answer_raw` and `json_ok`.

## Speed (study 01)

* `*.json`: raw `llama-bench` output (one object per test and repetition: build, device, model, `n_prompt`, `n_gen`, `n_depth`, `n_batch`, `n_ubatch`, `flash_attn`, `avg_ts`, `stddev_ts`, `samples_ts`).
* `*.log`, `*.txt`: console output and the compact table printed by `show.py`.
* `all_results.csv`: all measurements flattened (one row per test); the tidy version is `results/tidy/speed_runs.csv`.
* `environment/snapshots/*.env.txt`: the environment of each run.

## Memory (study 07)

`memwatch-<run>-<date>.csv`: columns `ts` (time of day), `vram_mib`, `gtt_mib`, `llama_rss_mib` (resident memory of `llama-server`), `ct_anon_mib` (anonymous memory of the container), one row every 5 s.

## Knowledge-base retrieval (study 08)

`<corpus>-<method>-r<rep>.jsonl`, with `corpus` in {`s` = 190 notes, `xl` = 715 notes, `xl-regola` = 715 notes with the two-step rule, `prova` = pilot} and `method` in {`grep`, `fts`, `ftsp` = fts+, `full`}. Fields (Italian names): `id`, `tipo` (type), `ok`, `risposta` (answer, first 600 characters), `err`, `chiamate` (tool calls with arguments and result size), `n_chiamate`, `token_prompt_totali` (prompt tokens summed over all turns), `token_generati`, `ctx_ultimo` (prompt size of the last turn), `secondi`.

## Agents (study 10)

* `v3-away/`, `v3-home/`, `v3-tuning/` -> `<configuration>/V01.json ... V31.json`: `id`, `level`, `points_max`, `points`, `ok`, `detail` (check results and reasons), `seconds`, `timeout`, `turns` (messages and answers), `crons` (scheduled jobs normalised, with the framework's original job), `memory`, `file_cambiati` (files changed in the workspace), `run_id`, `attesa_llama_s` (time waiting for the model server), `regrades`. Configuration names encode backend, framework and variant: `ds-*` = cloud reference model, `local-*` = local model; `hermes`/`openclaw` = framework; the suffixes (`puro`, `AB`, `AB2`, `C`) denote tool-set and prompt variants, documented by the profile files of the same name in `configs/agent-profiles/`; `-r1`, `-r2` = repetitions.
* `run1/`, `run2/`, `run3/`, `oc/`: the fixed 6-turn scenario that measures the fixed token cost (`turns-r<k>.json`, `summary.json`, `env.json`); `scenario*-tabella.txt` are the summary tables.
* `prompts/`: the exact system prompt and tool definitions each configuration sent to the model.

## Configurations (`configs/`)

* `models/*.json`: run registries. Fields: `label`, `gguf` (file name), `sha256`, `server_args`, `sampling` and `sampling_source`, `reasoning` mode, `request_extra` (extra request fields, for example the chat-template switch that disables reasoning), `reps`, `group`, `note`.
* `agent-profiles/`: the agent configurations used (with the extract of the production configuration they started from).
