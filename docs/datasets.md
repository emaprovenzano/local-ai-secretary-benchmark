# Datasets

All datasets are **synthetic** and **in Italian**: the target user is an Italian-speaking personal secretary agent, so prompts, documents and logs are Italian. Names, hosts, addresses and e-mails are invented (`example.com`, `example.it`, redacted IP placeholders); the fictitious git author and SSH user reuse the owner's nickname. Every dataset is produced by a seeded generator; ground truth is computed by code from the generated files.

| Dataset | Folder | Size | Used by |
|---|---|---|---|
| v1 (historic) | `datasets/v1` | 29 questions, 1 scenario | study 02 |
| **v2** (frozen) | `datasets/v2` | 87 questions = 3 scenarios x 29 templates | studies 03, 04, 06, 09 |
| v2-64k | `datasets/v2-64k` | 39 questions = 3 scenarios x 13 templates, logs padded to ~40k tokens | studies 05, 06 |
| v3 (agents) | `datasets/v3` | 31 tasks, 4 levels, 100 points, file/agenda/knowledge-base workspace | study 10 |
| kb-retrieval | `datasets/kb-retrieval` | 190-note and 715-note knowledge bases, 33 questions | study 08 |
| golive | `datasets/golive` | 100 realistic requests (KB, projects, reminders, misc) | study 11 (qualitative) |
| archive | `datasets/archive` | compressed freezes of each grader version and of the v1 state | audit trail |

## v1 (historic)

One invented project (`lumen-orders`: README, decision log, next steps, git log; about 1k tokens) and a 230-line infrastructure log (2026-10-09..11, about 6k tokens) with known incidents. 29 questions of four skills: **extract**, **reason**, **honesty** (the answer is not in the data), **tool** (call the right tools). Six OpenAI-style function definitions (`tools.json`): three read tools (`pm_list_tasks`, `q_search`, `git_log`) and three write tools (`pm_move_task`, `notify_send`, `reminder_create`). Stored as it was before the freeze; v2 scenario 1 reproduces the same project and log.

## v2 (frozen)

* **29 question templates** (see [`appendix-v2-questions.md`](appendix-v2-questions.md)): `L01-L11` about the log, `P01-P11` about the project (some mixed with the log), `U01-U07` tool tasks.
* **Three scenarios** with the same templates but different values and verdicts: `s1` *lumen-orders* (log 2026-10-09..11), `s2` *verdi-booking* (2026-11-02..04), `s3` *faro-inventory* (2026-12-14..16); hosts have different names. Yes/no verdicts differ between scenarios (for example L05: no / no / yes) so a model cannot answer from the template alone.
* **Task types** (`question_types.json`): *reading* (retrieve a written fact), *counting* (count, maximise or list over many log lines), *linking* (relate evidence from several sources or events), *honesty* (the datum is absent: the correct answer says so), *tool* (tool calls against a deterministic simulator).
* **Skills**: extract, reason, honesty, tool. Prompt = system prompt (fixed date, answer in Italian, use the tools when needed) + context files + question; tool questions use `tools.json` and no context.
* **Per question**: `uid` (`s<N>-<id>`), `scenario`, `template`, `kind`, `skill`, `context_files`, `question`, `grading`, `reference_answer`, `bad_answer` (and `bad_answer_opposto` for yes/no questions).
* **Validation** (`src/quality/validate.py datasets/v2`): determinism (regenerate in a temp folder and compare), manifest, scenario 1 equals v1, facts recomputed from the files without importing the generator, constraints (no ties, different counts across scenarios, sizes), leakage checks, 87 unique ids, reference passes / wrong fails / wrong-with-opposite-verdict fails.
* `datasets/v2/models.json` is the registry of model configurations (model file, SHA-256, sampling with its source, reasoning mode, repetitions).

## v2-64k

The v2 logs with unrelated noise lines inserted up to about 40k tokens; 13 templates (`L01-L11`, `P08`, `P10`) x 3 scenarios. Context size 65,536 (`dataset.json`). Validator: `src/quality/validate_64k.py`.

## v3 (agent task set)

31 tasks that an agent framework must complete with its **native tools** (read files, edit the workspace, schedule jobs, keep memory), graded on the state it leaves (see [`appendix-v3-tasks.md`](appendix-v3-tasks.md)). The workspace (`datasets/v3/workspace`) holds an agenda, a small knowledge base, project files and an `AGENTS.md` with conventions. Levels 1-4 give 2/3/4/5 points (10 + 9 + 7 + 5 tasks = 100 points) with time limits 60/120/240/600 s. Checks are deterministic: answer patterns (reusing the v2 grader), diff of workspace files (unrequested edits fail), normalised scheduled jobs (time, one-shot vs recurring), memory content. The task set is anchored to the fixed date 2026-10-21.

## kb-retrieval

Two synthetic knowledge bases of short notes (services, incidents, decisions, procedures), generated with a fixed seed: **190 notes** (about 23k tokens) in `corpus-190/notes` and **715 notes** (about 92k tokens) in `corpus-715/notes`. The same **33 questions** (see [`appendix-kb-questions.md`](appendix-kb-questions.md)): 10 lookup, 10 paraphrase, 5 incident, 3 decision, 3 two-step, 2 absent. `summaries*.json` contain the model-written summary and key questions used by the `fts+` method; `facts.json` is the computed ground truth.

## golive

A 100-request pre-deployment evaluation set in four blocks: 33 knowledge-base questions (`KB`, from `kb-retrieval` on 715 notes), 15 project questions (`PRJ`, 5 v2 templates across 3 scenarios), 32 two-turn reminder requests (`REM`: 8 create, 8 list, 8 update, 8 delete, graded on final state), and 20 miscellaneous requests (`MISC`: 6 greetings, 8 ambiguous requests, 6 questions without data). Deterministic generator `gen.py`, grader `grade_golive.py`, orchestrator test double `stub_golive.py`, and validator `validate.py`.

## Integrity

`MANIFEST.sha256` files cover `v2`, `v2-64k`, `v3` and the KB corpora. They are checked from inside each folder with `sha256sum -c MANIFEST.sha256`. Frozen files are byte-identical to the originals (see `reproduce/PROVENANCE.csv`).
