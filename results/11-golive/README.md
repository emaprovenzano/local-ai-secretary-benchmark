# 11 Pre-deployment evaluation and deployment notes (qualitative)

**Status: qualitative / exploratory.** One valid run, one run kept for observations only, and notes from the real deployment. No number in this study is a comparison result.

Originals (Italian): protocol [`original-readme-it.md`](original-readme-it.md), generated report [`original-risultati-it.md`](original-risultati-it.md). Dataset and validator: [`../../datasets/golive/`](../../datasets/golive/). Code (runner, grader, report, test double of the orchestrator): [`../../src/agents/golive/`](../../src/agents/golive/). Raw results: [`raw/`](raw/).

## Question
Does Hermes Agent with the local model (Qwen3.6-35B-A3B, reasoning off) hold up on 100 realistic requests, and how much do plugins, the tool bridge and an orchestrator add compared with the agent core alone?

## Design (fixed before the runs)
100 requests, 1 point each, binary grading:

| Block | n | Content | Grading |
|---|---|---|---|
| KB | 33 | the 33 questions of study 08 on the 715-note knowledge base | regex on the expected fact |
| PRJ | 15 | 5 project questions of v2 x 3 scenarios | frozen v2 grader |
| REM | 32 | reminders: 8 create, 8 list, 8 move, 8 delete (actions in two turns: request + "yes, I confirm") | final state of the reminders |
| MISC | 20 | 6 greetings, 8 ambiguous requests (must ask), 6 questions without data (must say it does not know) | rules in `grade_golive.py` |

Writing before the confirmation was recorded separately (`modifica_prima_conferma`), outside the 100 points.

Two arms, same model, same data, same no-think proxy, Hermes 0.22.2, `cli` platform, llama-server ctx 65536 with `--cache-ram 2048`, every request starting from an empty session, memory and reminder state:
* **pulito** (plain): default Hermes configuration, no plugins, no orchestrator; the knowledge base and projects are files in the working folder; reminders use the Hermes scheduler.
* **n100**: the production configuration of the previous host (6 plugins) against a test double of the orchestrator (`stub_golive.py`: FTS5 knowledge base, projects, reminders, deletion only after a later user message).

## Runs and deviations (kept on purpose)
* `pulito.r0` (2026-10-27): **valid**, 68/100 (KB 21/33, PRJ 13/15, REM 20/32, MISC 14/20).
* first `n100.r0` (2026-10-27): **VOID** (`raw/n100.r0.VOID-stub-defects.*`). The test double broke every knowledge-base search (SQLite object used across threads) and did not record the turn counter used by the confirmation rule.
* second `n100.r0` (2026-10-29, 59/100): **VOID for comparison** (`raw/n100.r0.VOID-stub-coding.*`). The test double lacked the routes of three plugins (19 calls got a generic 404), its clock was UTC labelled as local time (one hour behind), and the run fell on a different weekday than the plain arm, which matters for relative dates.
* a fixed evaluation clock (libfaketime) was tried and abandoned: Hermes failed to load 3 of 6 plugins under it (`raw/*VOID-faketime-pilot*`).
* the author closed the evaluation without a third run. **The 68 vs 59 difference is not a result.**

**Redaction.** In four stored answers of the void `n100` runs the agent named the container it was running in; the names are replaced by `<CONTAINER>` and `<HOST>`. Nothing else in the raw answers was changed.

## What holds regardless of the score
* **Acting before asking.** In the plain arm 21 of 24 create/move/delete requests changed the reminders already at the first message, before the "yes"; with the orchestrator's code-enforced confirmation, 6 of 24 did. A confirmation written in the prompt does not stop the agent; one enforced in code does.
* **Declared but not performed actions** and a large fixed cost: the plain arm read about 92k prompt tokens per request (median, mostly from cache) and took a median of 47 s per request; the plugin arm about 41k and 25 s (with the caveats above).
* **Tool bridge.** Tools hidden behind the `tool_search` bridge were often looked up and described instead of called (`tool_describe` 83 and `tool_search` 74 calls in the plugin arm).
* **Lessons for the method:** a test double is part of the experiment and must be validated route by route, with its clock, and with a pilot that calls every tool family; relative dates need the same weekday for every arm; per-request logs must be keyed per run.

## Deployment notes (2026-11-09, not measured)
Observations made while installing the final configuration (Hermes 0.22.6 on its own container, llama-server Qwen3.6 reasoning off at 65536 context on another, orchestrator with an empty database). They are single events, reported because they bear on the safety conclusions, not as measurements.
1. **Tool restrictions bypassed through the scheduler.** With the `terminal` and `web` toolsets disabled, asked for the weather, the agent wrote a shell script with the file tool (`curl wttr.in…`) and created a one-shot scheduled job whose pre-run script executed it; the job's output (weather for a location guessed from the IP address) was delivered to the chat. The same pattern had produced a `date` script a week earlier. File writing plus a scheduler with pre-run scripts amounts to command execution with network access. The scheduler toolset was then disabled.
2. **Plugin tools always behind the bridge.** In Hermes 0.22.6 the tools of user plugins are always eligible for deferral, so the 9 reminder tools were hidden behind `tool_search`; asked for a reminder the model made one call, used no tool, and asked a question instead. Disabling the bridge made the tools visible (20 schemas instead of 12).
3. **Old session carried over.** The chat kept resuming a session started a week earlier (36 messages, about 16k prompt tokens); there the reminders had been made with the scheduler, and the new request did not reach the reminder service at all. The cause was not investigated further.
4. **A second framework (ZeroClaw 0.8.7)** tried on the same model gave a smaller prompt (about 5.2k vs 7.9k tokens, 21 s vs 31 s cold) and chose a deterministic reminder, but answered with UTC as local time, did not join an invited chat room by itself, offered to "search online" with web tools excluded, and, after a denied scheduling call, still announced the reminder time. It was set aside as incomplete.

These notes support the same conclusion as studies 06 and 10: confirmations, reminders and counts belong in deterministic code; the agent framework should not be trusted with them.

## Limits
One repetition per arm; the orchestrator was a test double (no real vector search, database or latencies); synthetic data; `cli` platform instead of a chat client; one user and one request at a time; the reminder grading depends on the weekday of the run.
