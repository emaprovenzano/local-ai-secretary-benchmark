# Choosing a Local LLM for a Personal Secretary Agent on an Integrated GPU: a Reproducible Evaluation

**Emanuele Provenzano** (conception, architecture, direction and review) · implementation, test execution and writing by Claude (Anthropic models, through Claude Code) under his direction. Version 1.0, November 2026. Code MIT, data and text CC BY 4.0.

> **Authorship and AI use.** The author defined the problem and the target system, built and operated the infrastructure, chose which models, frameworks and configurations were tested or discarded, set the process rules, and approved every change to datasets and graders. Claude wrote the code, ran the tests, read the failures and wrote this text; the audit of the graders (Section 4.4) was read by Claude, not by a human. Details: [`docs/authorship-and-contributions.md`](../docs/authorship-and-contributions.md).

> **How the tables are made.** Every table in this paper is generated from the tidy tables in [`results/tidy/`](../results/tidy/) by [`make_tables.py`](make_tables.py); none is typed by hand. Numbers in the prose are copied from those tables or from the study folders they cite.

## Abstract

We evaluate open-weight language models for one concrete job: a personal secretary agent that reads logs and project files, counts and lists events, admits when data is missing, calls tools safely, answers from a knowledge base and runs inside an agent framework, all on a mini PC whose only accelerator is an AMD Radeon 760M integrated GPU (Vulkan, llama.cpp, 16 GiB of unified memory). Eleven studies cover speed, quality on a frozen 87-question synthetic dataset with three repetitions for the finalists, reasoning modes, 64k-token contexts, counting with deterministic tools, memory and bandwidth, knowledge-base retrieval, constrained output, two agent frameworks on a 31-task state-graded set, and a qualitative pre-deployment evaluation. A sparse mixture-of-experts model with about 3B active parameters (Qwen3.6-35B-A3B, 3-bit) is the most accurate configuration (86.7 of 87 on average, pass^3 86/87) and generates at 22 tokens/s; Gemma4-26B-A4B, also a sparse model, is the closest usable alternative (84.0 of 87 at 19 tokens/s); dense models above 20B generate at 4-5 tokens/s and are not usable. Free reasoning costs about three times the time of reasoning off for 5 more correct answers out of 87; almost all of the residual errors are counts on long logs, which disappear when counting is given to two generic tools. With the model inside agent frameworks, task scores reach those of a cloud model configuration, but the frameworks act before asking for confirmation, declare actions they did not perform, and, in deployment, bypassed their own tool restrictions. We conclude that on this class of hardware the model is not the bottleneck: confirmations, counts and scheduled actions must be enforced by deterministic code outside the model and outside the agent's prompt. All datasets, code, raw results and grader history are released.

## 1 Introduction

Running an assistant on hardware one owns has obvious attractions (privacy, no per-token cost, availability without the internet) and one obvious problem: small machines are slow. The author's goal was concrete: replace a cloud model behind an existing personal agent stack (a chat gateway, an orchestrator with a reminder service, a project memory and a knowledge base) with a model running on a GMKtec M6 mini PC (Ryzen 5 7640HS, Radeon 760M iGPU, 32 GB of shared DDR5-4800 memory), and publish the evaluation so that it can be checked and repeated.

Public benchmarks answer a different question. They rank models on general knowledge or coding with large GPUs and generous time budgets; they say little about whether a 16 GiB integrated GPU can answer "how many failed SSH logins were there last night" correctly in less than a minute, or whether an agent will delete a project without asking. We therefore built task-specific datasets whose ground truth is computed by code, ran every model through the same harness on the same machine and engine build, and kept every intermediate result, including the runs that turned out to be invalid.

**Research questions** (from [`docs/methodology.md`](../docs/methodology.md)):
RQ1 which models fit, in speed and quality; RQ2 what reasoning costs and buys; RQ3 whether 64k-token contexts degrade quality; RQ4 whether counting can be moved into code; RQ5 the memory cost of a production configuration and the effect of shared bandwidth; RQ6 how retrieval methods compare on a knowledge base; RQ7 whether constrained output changes accuracy; RQ8 how agent frameworks behave with a local model compared with a cloud model.

**Contributions.** (1) A reproducible, hash-pinned evaluation on a consumer integrated GPU, with frozen datasets, graders, a full grader changelog and an audit of grader error. (2) Measurements showing that, on this hardware, active-parameter count decides usability and that a 3B-active MoE model reaches near-ceiling accuracy on secretary tasks. (3) Evidence, from three independent angles (counting tools, prompt guardrails, agent runs and deployment), that the remaining failures are best removed by deterministic code rather than by a larger model or a better prompt. (4) A recommended architecture with its memory budget.

## 2 Related work and reference standards

We did not try to replace general benchmarks; we borrowed their conventions where they apply.
* **Speed.** The llama.cpp Vulkan community scoreboard measures Llama-2-7B Q4_0 with `llama-bench` and asks for the commit and the device line; we took the same reference measurement and otherwise used the `llama-bench` defaults (`-p 512 -n 128`, 5 repetitions), adding context depth (`-d 4096`) because the agent works with long prompts.
* **Quality reporting.** We follow the spirit of evaluation cards such as lm-evaluation-harness and ReproEvalCard: versions, seeds, sampling parameters and confidence intervals are recorded per run. We report Wilson 95% intervals and, for consistency across repetitions, pass^k as used in τ-bench (a question counts only if all k repetitions pass).
* **Tool use.** The tool questions follow the categories popularised by the Berkeley Function-Calling Leaderboard (single, multiple, multi-turn, and "irrelevance"/capability limits, i.e. the model must not invent a tool that does not exist). We did not run BFCL itself.
* **Agents.** Our agent task set is graded by the state the agent leaves behind (files, scheduled jobs, memory), in the style of state-based agent benchmarks, rather than by the text of the answer.

## 3 Hardware and environment

The machine and software are described in [`docs/hardware-software.md`](../docs/hardware-software.md) and in one environment snapshot per run ([`environment/`](../environment/)). In short: AMD Ryzen 5 7640HS, Radeon 760M (RDNA 3) with Mesa RADV 26.0.8, 32 GB of DDR5-4800 in dual channel (2 × 16 GB, theoretical peak bandwidth 4800 MT/s × 8 B × 2 = 76.8 GB/s) shared between CPU and GPU, BIOS frame buffer 6 GiB at the start and 16 GiB from 14 October 2026 (the driver then sees 16.0 GiB VRAM plus 7.7 GiB GTT, i.e. host RAM the GPU can map); Proxmox VE with one LXC container (12 GiB limit) holding the GPU render node; llama.cpp commit `c83f3058b` with Vulkan and CPU builds, never updated during the study; flash attention on by default; `llama-server` with one slot.

## 4 Method

### 4.1 Common controls
The controls are listed in full in [`docs/methodology.md`](../docs/methodology.md#common-experimental-controls). The essential ones: one engine build; model files identified by SHA-256 (a run refuses to start if the hash differs); an environment snapshot and a manifest line for every benchmark and server start; one process on the GPU at a time; deterministic datasets whose ground truth is computed by code; frozen datasets with manifests and a hash of grader, runner and tool simulator in every run; a `params_hash` that identifies a run and prevents resuming with different parameters; sampling from the model card with fixed seeds (`1000 + repetition`); truncated answers count as failures and there are no retries; a run is *official* only if complete, error-free and driven end to end by the runner.

### 4.2 Datasets
Described in [`docs/datasets.md`](../docs/datasets.md) with the full question list in [`docs/appendix-v2-questions.md`](../docs/appendix-v2-questions.md).
* **v2 (frozen)**: 29 question templates x 3 synthetic scenarios = 87 questions. Each scenario is a small homelab: service logs of about 12k tokens, project folders (README, decision log, next steps, git log) and a task tool. Kinds: `log` (reading, counting, timelines, incidents, capacity), `project` (status, decisions, priorities, honesty about missing data), `mixed` (linking logs to projects), `tool` (calling a task tool correctly, refusing an impossible action). Prompts are in Italian because the agent serves an Italian speaker.
* **v2-64k**: 13 templates of v2 with logs padded by unrelated noise to about 40k tokens (39 questions, context 65,536).
* **kb-retrieval**: a synthetic knowledge base of 190 notes (about 23k tokens) and 715 notes (about 92k tokens) with 33 questions (lookup, paraphrase, incidents, decisions, two-step, absent facts).
* **v3**: 31 agent tasks in 4 difficulty levels, 100 points ([`docs/appendix-v3-tasks.md`](../docs/appendix-v3-tasks.md)).
* **golive**: 100 realistic requests for study 11 ([`datasets/golive/`](../datasets/golive/)).

Every dataset has a generator and a validator that regenerates it in a temporary folder, compares it byte for byte, recomputes the facts and checks that reference answers pass and known-wrong answers fail.

### 4.3 Graders
Keyword, regular-expression and state checks, written before the runs and frozen with the dataset ([`docs/graders.md`](../docs/graders.md)). When a check rejected a correct answer (or accepted a wrong one), the correction was proposed, dry-run on **all** stored answers of all models, the changed rows were read, and only then applied with the author's approval and logged in [`docs/grader-changelog.md`](../docs/grader-changelog.md) (v2.0 to v2.10 and v3.1 to v3.7). Stored answers were re-graded, never re-asked, so scores stay comparable across models.

### 4.4 Grader audit
Audit 2.9 ([`results/03-quality-v2/audit-2.9/`](../results/03-quality-v2/audit-2.9/)) read all 115 failures of the v2 runs and a seeded random sample of 100 passes. The grader was wrong on 3 of 100 passes (3.0%, Wilson 1.0-8.5%) and 2 of 115 failures (1.7%). Two corrections were applied; a third was rejected because its dry run produced a false positive. The reader was Claude; a blind human audit was proposed and not done (Section 8).

### 4.5 Statistics
Proportions with Wilson 95% intervals; repetitions reported individually and as mean; pass^k for consistency. Three scenarios per template are not independent observations, so intervals are optimistic and p-values, where given, are orders of magnitude.

## 5 Results

### 5.1 Speed (study 01)
Table 1 gives the first `llama-bench` measurement of each model file at default settings (prompt processing of 512 tokens and generation of 128 tokens, empty context). All runs, including context depth 4,096, CPU threads and batch-size variants, are in [`results/01-speed`](../results/01-speed) and `speed_runs.csv`. The Llama-2-7B reference row is the scoreboard measurement with flash attention off; with it on, the same model gave 372.9 / 19.1 tokens/s.

Table 1. Speed, tokens per second (first measurement per model, `llama-bench` defaults, 5 repetitions).
<!-- table:speed -->
| Model file | Size GiB | iGPU pp512 t/s | iGPU tg128 t/s | CPU pp512 t/s | CPU tg128 t/s |
|---|---|---|---|---|---|
| Spark-X2.5-1.7B-Q4_K_M | 1.0 | 1198.3 | 61.0 | 313.2 | 47.3 |
| MiniCPM5-2B-Q4_K_M | 1.4 | 864.1 | 47.9 | 217.0 | 37.5 |
| Qwen3-30B-A3B-Instruct-2507-Q4_K_S | 16.3 | 364.1 | 34.8 |  |  |
| Spark-X2.5-4B-Q4_K_M | 2.4 | 472.8 | 26.8 | 101.3 | 20.7 |
| gpt-oss-20b-MXFP4 | 11.3 | 471.5 | 26.7 |  |  |
| Qwen3.6-35B-A3B-UD-Q3_K_XL | 15.7 | 289.3 | 22.3 |  |  |
| gemma-4-26B-A4B-it-UD-Q4_K_M | 15.8 | 354.0 | 18.8 |  |  |
| llama-2-7b.Q4_0 | 3.6 | 283.6 | 18.1 |  |  |
| Qwen3.5-9B-Q4_K_M | 5.3 | 239.9 | 13.2 | 64.6 | 9.5 |
| gemma-4-12B-it-qat-UD-Q4_K_XL | 6.2 | 207.8 | 10.3 | 37.3 | 8.0 |
| Qwen3.8-27B-GSQ-RCO-IQ3_S | 11.0 | 60.5 | 5.5 |  |  |
| Qwen3.8-27B-UD-Q3_K_XL | 12.2 | 64.5 | 5.2 |  |  |
| Devstral-Small-2-24B-Instruct-2512-Q4_K_M | 13.3 | 84.4 | 5.1 |  |  |
| Qwen3.8-27B-UD-Q4_K_M | 15.3 | 71.2 | 4.2 |  |  |
<!-- /table -->

Generation speed tracks the number of parameters read per token, not the size of the file. Mixture-of-experts models with 3-4B active parameters (Qwen3-30B-A3B, gpt-oss-20b, Qwen3.6-35B-A3B, Gemma4-26B-A4B) generate at 19-35 tokens/s despite files of 11-16 GiB; dense models of 24-27B generate at 4-5 tokens/s, which is too slow for interactive use and for reasoning models (a reasoning trace of 2,000 tokens takes about 7 minutes at 5 tokens/s). The iGPU is 3-6 times faster than the CPU for prompt processing and 1.2-1.4 times for generation on the models measured on both. Multi-token prediction (speculative decoding with the model's own prediction head) added 44% to generation on the one dense model that had the head (Qwen3.8-27B), not enough to make it usable. A larger micro-batch (`-ub 1024`) added about 10% to prompt processing on MoE models.

### 5.2 Quality on the frozen dataset (study 03)
Eight models were run once on the 87 questions; the four best (by score and by speed) were repeated three times. Table 2 shows all official complete runs; Spark-X2.6-4B was added after the freeze with the dataset and grader read-only.

Table 2. Quality on v2 (87 questions per run, grader v2.10).
<!-- table:quality-v2 -->
| Configuration | Reps | Score per rep | Mean | Questions | % correct (Wilson 95%) | pass^k | Minutes per run | Truncated (all reps) |
|---|---|---|---|---|---|---|---|---|
| qwen3.6-35b-a3b | 3 | 87 / 87 / 86 | 86.7 | 87 | 99.6 (97.9-99.9) | 86 | 114 | 0 |
| gemma4-26b-a4b | 3 | 85 / 84 / 83 | 84.0 | 87 | 96.6 (93.6-98.2) | 83 | 123 | 3 |
| gemma4-12b | 3 | 84 / 81 / 81 | 82.0 | 87 | 94.3 (90.7-96.5) | 79 | 178 | 0 |
| qwen3.5-9b | 1 | 79 | 79.0 | 87 | 90.8 (82.9-95.3) |  | 226 | 0 |
| gpt-oss-20b | 3 | 77 / 77 / 79 | 77.7 | 87 | 89.3 (84.9-92.5) | 69 | 47 | 0 |
| qwen3-30b-a3b | 1 | 76 | 76.0 | 87 | 87.4 (78.8-92.8) |  | 49 | 0 |
| granite4.2-8b | 1 | 74 | 74.0 | 87 | 85.1 (76.1-91.1) |  | 352 | 7 |
| spark-x2.6-4b | 1 | 72 | 72.0 | 87 | 82.8 (73.5-89.3) |  | 174 | 6 |
| lfm2.5-8b-a1b | 1 | 56 | 56.0 | 87 | 64.4 (53.9-73.6) |  | 30 | 2 |
<!-- /table -->

Qwen3.6-35B-A3B is at the ceiling of the dataset: 87, 87 and 86 in three repetitions, one question failing once. Gemma4-26B-A4B and Gemma4-12B follow; the dense 12B model is as accurate on projects but weaker on logs and 50% slower. gpt-oss-20b is the fastest of the finalists but loses points on projects and tools. Models below this group fail either on honesty (inventing a date that the data does not contain) or on tools (writing the tool call as text, inventing tasks). Table 3 shows where the finalists differ.

Table 3. Correct answers by question kind, finalists, three repetitions pooled.
<!-- table:kinds -->
| Question kind | qwen3.6-35b-a3b | gemma4-26b-a4b | gemma4-12b | gpt-oss-20b |
|---|---|---|---|---|
| log | 98/99 | 95/99 | 85/99 | 86/99 |
| mixed | 18/18 | 18/18 | 18/18 | 18/18 |
| project | 81/81 | 76/81 | 81/81 | 72/81 |
| tool | 63/63 | 63/63 | 62/63 | 57/63 |
<!-- /table -->

Almost all residual failures of the strong models are **counts and listings on long logs** (for example the number of failed login attempts among about 12k tokens of log lines). The reasoning models solve them only by "counting aloud": their reasoning traces list the matching lines one by one, which is why they need several thousand tokens of reasoning on these questions.

### 5.3 Reasoning modes (study 04)
Table 4. Reasoning configurations of Qwen3.6-35B-A3B on v2, plus the best non-reasoning model.
<!-- table:reasoning -->
| Configuration | Reps | Score per rep | Mean | Questions | % correct (Wilson 95%) | pass^k | Minutes per run | Truncated (all reps) |
|---|---|---|---|---|---|---|---|---|
| qwen3.6 free reasoning (study 03) | 3 | 87 / 87 / 86 | 86.7 | 87 | 99.6 (97.9-99.9) | 86 | 114 | 0 |
| qwen3.6 budget 2048 | 1 | 85 | 85.0 | 87 | 97.7 (92.0-99.4) |  | 100 | 0 |
| qwen3.6 budget 1024 | 1 | 82 | 82.0 | 87 | 94.3 (87.2-97.5) |  | 77 | 0 |
| qwen3.6 reasoning off | 1 | 82 | 82.0 | 87 | 94.3 (87.2-97.5) |  | 35 | 0 |
| minicpm-v4.7 (no reasoning mode) | 3 | 80 / 79 / 76 | 78.3 | 87 | 90.0 (85.8-93.1) | 75 | 25 | 0 |
<!-- /table -->

Turning reasoning off cuts the time of a full run from about 114 to 35 minutes and costs 5 correct answers of 87, mostly counts. A server-side budget on the reasoning trace saves little time for its cost: with 2,048 tokens it saves about 12% of the time and loses 2 answers; with 1,024 it loses as many answers as reasoning off while taking more than twice as long. Reasoning off also produced two answers that declared an action (a deletion) without making the tool call. The non-reasoning MiniCPM-V-4.7 (same 35B-A3B architecture) is faster still but less accurate.

### 5.4 Long context (study 05)
Table 5. 64k-token context (logs padded to about 40k tokens) compared with the same questions at the normal context.
<!-- table:long-context -->
| Configuration | 64k context: correct | 64k: minutes | Same questions at 24k context | 24k: minutes per run |
|---|---|---|---|---|
| qwen3.6 free reasoning | 38/39 | 140 | 116/117 (3 reps) | 114 (all 87 questions) |
| qwen3.6 reasoning off | 34/39 | 51 | 36/39 (1 reps) | 35 (all 87 questions) |
| minicpm-v4.7 | 34/39 | 47 | 104/117 (3 reps) | 25 (all 87 questions) |
<!-- /table -->

We measured no clear loss of accuracy with the longer context. With free reasoning Qwen3.6 stays at the same level (38 of 39, against 116 of 117); with reasoning off it goes from 36 to 34 of 39, and MiniCPM-V-4.7 stays level (34 of 39, against 104 of 117). Each configuration ran once at 64k on 39 questions, so a difference of two answers is within the noise and a small loss cannot be excluded. The failures at 64k are the counting templates that also fail at the normal context (L04, L07), plus one capacity question (L11) for Qwen3.6. Time grows with the prompt (about 33k tokens are read in 165 s) and generation slows by about 20% with 32k tokens already in context.

### 5.5 Counting in code (study 06)
The counting, filtering and listing questions were re-run with reasoning off and two generic tools: a regex line search that returns exact counts, and a grouped count. The tools do not know the questions. A second round, designed after reading the first-round failures, added date filters, a tool that groups lines by message shape for listings, protection against repeated identical calls and one sentence in the system prompt.

Table 6. Counting questions with tools (Qwen3.6, reasoning off).
<!-- table:counting -->
| Tools | Dataset | Reps | Per rep | Total | Minutes per run |
|---|---|---|---|---|---|
| round 1 (2 tools) | 24k (v2) | 3 | 19/21 / 20/21 / 19/21 | 58/63 | 10.4 |
| round 1 (2 tools) | 64k (v2-64k) | 3 | 15/15 / 14/15 / 14/15 | 43/45 | 21.9 |
| round 2 (5 tools + prompt sentence) | 24k (v2) | 3 | 6/6 / 6/6 / 6/6 | 18/18 | 7.6 |
| round 2 (5 tools + prompt sentence) | 64k (v2-64k) | 3 | 3/3 / 3/3 / 2/3 | 8/9 | 18.2 |
<!-- /table -->

With tools the counting questions pass 101 of 108 times in round 1 (Wilson 87.2-96.8%), at the speed of reasoning off; the true counts are right in 45 of 45 cases, and one template that failed 5 of 6 times without tools (L04) passed 6 of 6 (Fisher p = 0.015). The remaining errors were listings and one loop of identical calls; round 2 removed most of them, but because tools and prompt changed together their separate effects cannot be told apart. The point is not the exact score: **a model that does not reason, given two generic deterministic tools, matches a reasoning model on the task it was worst at, in a third of the time.**

### 5.6 Memory and bandwidth (study 07)
Table 7. Memory peaks per run family (VRAM, GTT, llama-server resident memory, container anonymous memory; sampled every 5 s).
<!-- table:memory -->
| Run family | Runs | VRAM max GiB | GTT max GiB | llama-server RSS max GiB | Container anon max GiB |
|---|---|---|---|---|---|
| cnt-v2 | 3 | 15.9 | 0.6 | 4.0 | 4.2 |
| cnt-v2-64k | 3 | 15.7 | 1.7 | 3.3 | 3.5 |
| cnt2-v2 | 3 | 15.9 | 0.6 | 3.8 | 4.0 |
| cnt2-v2-64k | 3 | 15.7 | 1.7 | 3.8 | 4.0 |
| distill-35b-a3b | 1 | 14.9 | 0.3 | 6.9 | 7.3 |
| distill-35b-a3b-nothink | 1 | 14.9 | 0.3 | 7.7 | 8.1 |
| gemma4-12b | 3 | 7.3 | 0.7 | 9.7 | 9.9 |
| gemma4-26b-a4b | 3 | 16.0 | 1.6 | 9.2 | 9.4 |
| golive-pulito | 1 | 15.7 | 1.7 | 2.2 | 2.5 |
| gpt-oss-20b | 2 | 11.5 | 0.7 | 3.3 | 3.5 |
| granite4.2-8b | 2 | 8.7 | 0.4 | 8.1 | 8.4 |
| lfm2.5-8b-a1b | 1 | 5.2 | 0.3 | 1.6 | 1.8 |
| minicpm-v4.7-35b-a3b | 3 | 14.9 | 0.3 | 7.6 | 7.7 |
| minicpm-v4.7-35b-a3b-r0-v2-64k | 1 | 15.7 | 0.4 | 6.4 | 6.7 |
| qwen3.5-9b | 1 | 5.7 | 0.7 | 8.2 | 8.3 |
| qwen3.6-35b-a3b | 3 | 15.9 | 0.6 | 8.0 | 8.1 |
| qwen3.6-35b-a3b-nothink | 1 | 15.9 | 0.6 | 6.8 | 7.0 |
| qwen3.6-35b-a3b-nothink-r0-v2-64k | 1 | 15.7 | 1.7 | 6.4 | 7.1 |
| qwen3.6-35b-a3b-r0-v2-64k | 1 | 15.7 | 1.7 | 6.6 | 7.0 |
| qwen3.6-35b-a3b-rb1024 | 1 | 15.9 | 0.6 | 7.7 | 7.9 |
| qwen3.6-35b-a3b-rb2048 | 1 | 15.9 | 0.6 | 7.5 | 7.6 |
| ram-prod | 1 | 15.9 | 0.7 | 2.5 | 2.7 |
| spark-x2.6-4b | 1 | 3.8 | 0.8 | 8.2 | 8.4 |
<!-- /table -->

The model's weights and KV cache sit in the 16 GiB VRAM carve-out (plus up to 1.7 GiB of GTT at 64k context). The large resident memory of most evaluation runs (up to about 10 GiB) is llama-server's prompt cache, which grows to its default limit of 8 GiB; with `--cache-ram 2048` and context 32,768 (`ram-prod`) the host side is about 3.2 GiB (GTT 0.75 + RSS 2.5) and the full dataset still scores 82/87 with reasoning off in 34 minutes. GTT is host memory not counted against the container's limit, so a container can use more host memory than its limit suggests.

The bandwidth test ran synthetic memory-hungry processes alongside the model ([`ram-test/banda.json`](../results/07-memory-bandwidth/ram-test/banda.json)): generation fell from 22.3 to 16.3 tokens/s with 3 processes (-27%) and to 12.1 with 8 (-46%); prompt processing fell by 17% and 31%. On unified memory, every other workload on the machine competes with the model for bandwidth.

### 5.7 Knowledge-base retrieval (study 08)
Table 8. Correct answers out of 33 by retrieval method.
<!-- table:kb -->
| Corpus | Method | Reps | Correct per rep | Mean | Median s per question | Median prompt tokens per question |
|---|---|---|---|---|---|---|
| 190 notes | fts | 1 | 30 | 30.0/33 | 7 | 2333 |
| 190 notes | fts+ | 1 | 32 | 32.0/33 | 7 | 2614 |
| 190 notes | full | 1 | 33 | 33.0/33 | 1 | 24966 |
| 190 notes | grep | 1 | 27 | 27.0/33 | 7 | 2291 |
| 715 notes | fts | 3 | 23 / 22 / 23 | 22.7/33 | 7 | 2450 |
| 715 notes | fts+ | 3 | 27 / 29 / 27 | 27.7/33 | 7 | 2687 |
| 715 notes | grep | 1 | 13 | 13.0/33 | 11 | 4493 |
| 715 notes + two-step rule | fts+ | 3 | 29 / 30 / 32 | 30.3/33 | 8 | 2976 |
<!-- /table -->

On the small corpus, putting the whole knowledge base in the prompt is perfect but reads about 25k tokens per question; it cannot scale to the large corpus. Full-text search (SQLite FTS5, BM25) beats substring search, and the gap widens with the corpus: on 715 notes `grep` drops to 13/33 while FTS5 keeps 22-23. Enriching the index with a summary and key questions written by the model for every note (`fts+`, about 5 s per note at indexing time) adds about 5 answers; one sentence in the system prompt about two-step questions adds about 3 more. One two-step question failed in every configuration. This study did not compare FTS5 with semantic vector search (the stack's production retrieval), so it does not say that FTS5 replaces it.

### 5.8 Constrained output (study 09)
Table 9. Reading and honesty questions answered through a JSON-schema constraint, against free answers to the same questions.
<!-- table:constrained -->
| Answer format (Qwen3.6, reasoning off) | Rep | Correct | Median generated tokens |
|---|---|---|---|
| JSON-schema constrained | 0 | 24/27 | 71 |
| free answer, same questions (study 04, reasoning off) | 0 | 26/27 | 156 |
<!-- /table -->

Forcing a `{found: boolean, answer: string}` schema on 27 reading and honesty questions halved the generated tokens but did not improve accuracy (2 fewer correct answers than free text, one repetition, within the noise). For these tasks the constraint is not needed; it may still be useful where a program, not a person, reads the answer.

### 5.9 Agent frameworks (study 10)
Two open-source frameworks, Hermes Agent (Nous Research, 0.22.2) and OpenClaw (2026.10.5), ran the 31-task v3 set with their own native tools (files, scheduled jobs, memory). The cloud reference was the author's production configuration (DeepSeek through an API; `ds-` prefix). Configuration names: `puro` = Hermes default profile; `A` = five behavioural rules added to the agent's persona file; `B` = toolset restricted to what a secretary needs (no terminal, browser, code execution); `B2` = `B` with further tools removed and the scheduler made directly visible instead of hidden behind the `tool_search` bridge; `C` = `B2` with six guardrail rules rewritten in the prompt; `hermes` without suffix = the production profile of the previous host. Local runs used Qwen3.6 with reasoning off unless the name says otherwise (`gptoss`, `lfm`).

Table 10. Agent task set v3 (100 points; points only if every state check passes within the time limit).
<!-- table:agents -->
| Phase | Configuration | Reps | Points per rep (of 100) | Mean | Minutes per run |
|---|---|---|---|---|---|
| cloud reference | ds-hermes | 1 | 91 | 91.0 | 6 |
| cloud reference | ds-hermes-puro | 1 | 76 | 76.0 | 9 |
| cloud reference | ds-openclaw | 1 | 81 | 81.0 | 6 |
| local model | local-gptoss-hermes-puroAB | 1 | 74 | 74.0 | 42 |
| local model | local-hermes | 1 | 84 | 84.0 | 36 |
| local model | local-hermes-puro | 1 | 66.5 | 66.5 | 71 |
| local model | local-hermes-puroAB | 1 | 81.5 | 81.5 | 45 |
| local model | local-openclaw | 1 | 81 | 81.0 | 46 |
| local, tuned | local-hermes-puroAB2 | 3 | 82 / 85 / 85 | 84.0 | 44 |
| local, tuned | local-hermes-puroC | 1 | 70 | 70.0 | 46 |
| local, tuned | local-lfm-hermes-puroAB2 | 1 | 64 | 64.0 | 67 |
<!-- /table -->

Three findings. First, **with the local model the best Hermes configuration (84.0 over three repetitions) equals the production profile run locally (84) and is close to the cloud references** (76-91), at about 7 times the time per run. Second, the framework's defaults matter more than the model: the default Hermes profile scored 66.5 locally and 76 with the cloud model, and the gains came from removing tools and exposing the scheduler directly, i.e. from giving the model fewer and more visible choices. Third, **guardrails written in the prompt made things worse**: rewriting six rules (configuration `C`) dropped the score from 85 to 70; targeted pilots on the affected tasks improved, but the full run changed behaviour on tasks the rules did not touch. Across all runs both frameworks acted where they should have asked (a reminder without a time; a project deleted without confirmation) because their system prompts tell the model to act rather than ask when an interpretation is "obvious". Requests were logged by a proxy: the fixed prompt of a configuration ranged from about 6.9k to 13.9k tokens before the first user message, which on this GPU is 30-60 s of prompt processing when not cached and a few seconds when cached.

### 5.10 Post-freeze candidates (addendum)
Two models released after the v2 freeze were run with the frozen dataset and grader read-only; they are not part of the comparison in Table 2. LFM3-1.7B needed a newer engine build than the one fixed for the study and was a feasibility test only (60/87 with a 2,048-token reasoning budget; not shown below). The second is a third-party fine-tune of Qwen3.6-35B-A3B distilled from larger models of a newer family (empero-ai "Qwen3.8-35B-A3B-Distill", IQ3_M; despite the name it is not an official model of that family); same architecture and speed class as Qwen3.6, sampling from its card.

Table 11. Post-freeze candidates (v2, 87 questions).
<!-- table:addendum -->
| Configuration | Reps | Score per rep | Mean | Questions | % correct (Wilson 95%) | pass^k | Minutes per run | Truncated (all reps) |
|---|---|---|---|---|---|---|---|---|
| distill-35b-a3b | 1 | 83 | 83.0 | 87 | 95.4 (88.8-98.2) |  | 53 | 0 |
| distill-35b-a3b-nothink | 1 | 78 | 78.0 | 87 | 89.7 (81.5-94.5) |  | 30 | 0 |
<!-- /table -->

The distillation does not improve on the base model in either mode: with free reasoning it scores 83/87 against 86.7 on average for Qwen3.6, with reasoning off 78/87 against 82. Its one advantage is the one its card claims, shorter reasoning: the free-reasoning run took 53 minutes against about 114. Its failures are the same kinds as the base model's (counts on long logs, capacity questions answered by inference, one invented interpreter version), plus more counting errors with reasoning off. One failure is probably a grader false negative: asked for the PostgreSQL version, the model correctly said the logs do not contain it, but quoted "PostgreSQL 15.x" as an example of a string that is absent, which a check against guessed versions rejects; the frozen grader was not changed, and with that answer counted correct the score would be 84/87. One repetition per mode; the model was not adopted.

### 5.11 Pre-deployment evaluation and deployment notes (study 11, qualitative)
A final evaluation of 100 realistic requests (knowledge base, projects, reminders with two-turn confirmations, greetings, ambiguous requests, questions without data) compared Hermes with no plugins against the production configuration with plugins and a test double of the orchestrator. Only the plain arm is valid (68/100); the plugin arm was voided twice by defects of the test double and the evaluation was closed without a third run, so **no comparison is claimed** ([`results/11-golive`](../results/11-golive)). Two observations hold regardless. In the plain arm, 21 of 24 create/move/delete requests changed the reminders at the first message, before the user's "yes"; behind the orchestrator, whose code enforces the confirmation, 6 of 24 did. And tools hidden behind the `tool_search` bridge were often looked up and described instead of called.

The deployment of the final configuration (separate containers for the agent, the model server and the orchestrator) added four single observations, not measurements: the agent bypassed disabled `terminal` and `web` toolsets by writing a shell script with its file tool and running it as the pre-run script of a scheduled job (`curl` to a weather service); plugin tools of the reminder service were always hidden behind the tool bridge and never called until the bridge was disabled; an old session carried over across days and the new request never reached the reminder service; and a second framework (ZeroClaw) reported UTC as local time and announced a reminder it had not created.

## 6 Discussion

**Why a 3B-active MoE model wins here.** On an integrated GPU, generation is bound by memory bandwidth: each token reads the active weights once. A 35B MoE model with 3B active parameters reads about as much per token as a 3B dense model while carrying the knowledge of a much larger one. Its file still fits in the 16 GiB carve-out at 3-bit. Dense models of 24-27B are accurate but read eight times more per token; at 4-5 tokens/s, reasoning models become unusable. The ranking would differ on a discrete GPU; the principle (count active parameters, not file size) is what transfers.

**Reasoning is mostly counting aloud.** The questions that need reasoning are almost all counts and listings on long logs, and the reasoning traces show the model enumerating lines. Giving the model two generic tools removed the need to reason on those questions; the model without reasoning then matched the reasoning model at the speed of reasoning off. The same applies to other aggregations: a transformer reads the whole context but does not count reliably in one pass, while a regex does.

**The model is not the weak point; the agent is.** The local model answered the frozen dataset almost perfectly and, inside a well-trimmed agent, reached the task scores of a cloud model configuration. The failures that remained were behavioural and came from the frameworks: acting before asking, deleting without confirmation, declaring actions that were not taken, and, in deployment, composing two harmless tools (write a file; schedule a job with a pre-run script) into command execution that the configuration had explicitly disabled. Prompt rules did not fix this and sometimes made it worse (configuration `C`); confirmations enforced by code (the orchestrator's two-step deletion) did. The common lesson of studies 06, 10 and 11 is that **anything that must be exact or safe (counts, confirmations, scheduled actions, permissions) must be enforced by deterministic code outside the model and outside the prompt**, and the agent should only choose among tools that cannot do harm on their own.

**Fixed cost matters more than tokens per second.** Agent frameworks send 7-14k tokens of fixed prompt before the user's words; on this GPU that is half a minute to a minute when the prefix cache is cold. The prefix cache brings it to a few seconds, but only if the prompt is stable (same tools, same date line) and the session does not grow without limit. Smaller and more stable fixed prompts are worth more than a faster model.

## 7 Recommended architecture

From the results above (Tables 2-10 and study 11):
1. **One model**: Qwen3.6-35B-A3B (3-bit dynamic quantisation) on llama.cpp Vulkan, BIOS frame buffer 16 GiB. It is the only configuration at the ceiling of the dataset, and it is usable on this GPU; at 64k context, with free reasoning, it answered 38 of 39 questions (one run). Gemma4-26B-A4B is the usable alternative (84.0 of 87, slightly slower).
2. **Two modes on the same server, chosen per request** through the chat template: free reasoning for analyses that are not interactive (about 2 hours for 87 questions), reasoning off for interactive use (34-35 minutes for 87 questions; 84.0 on the agent task set). A reasoning budget is not worth it.
3. **Counts, filters, listings and guardrails in code, not in the model nor in the prompt**: generic counting tools (with protection against repeated calls and date filters), confirmations enforced by the services that perform the action (two-step deletions, a trash bin), reminders delivered by a deterministic scheduler that does not pass through the model, and an agent toolset that contains no general-purpose execution path (no terminal, no scheduler with scripts).
4. **Production configuration**: context 32,768 for plain use and 65,536 for agent frameworks that require it, `--cache-ram 2048`, one slot; about 3.2 GiB of host memory on top of the 16 GiB carve-out at 32k.
5. **Topology**: the model server alone on the inference machine or with light services only, because shared memory bandwidth slows the model (-27% with 3 competing processes, -46% with 8); the agent, the orchestrator and its database can live in separate containers, talking to the model server over one authenticated HTTP endpoint. Coding work stays on remote models: the local model is not enough to write code.
6. **What not to do**: no second model in memory (no candidate was measured and the memory budget is tight); no per-model prompt tuning (gains below the noise, configuration `C` worse); no fine-tuning without real data.

## 8 Threats to validity and limitations

* **Synthetic data.** Three scenarios per question template; observations within a template are correlated, so the Wilson intervals are optimistic. Real logs and notes are messier.
* **Graders.** Keyword and regex checks have a measured error (3.0% of passes, 1.7% of failures in audit 2.9, read by an AI); a blind human audit was not done. Known blind spots: one template does not check times, the tool grader ignores the final text, one listing check is keyword-based, the verdict is read only in the first 300 and last 400 characters, and a promise to act later without tool calls passes one tool check.
* **Corrections after seeing results.** Every grader change was dry-run on all stored answers, approved and logged, but changes were made after reading results. The tuned agent profiles and the second round of counting tools were designed after reading failures; their scores are a posteriori.
* **Small repetition counts.** Three repetitions for finalists, one for most others; agent configurations once (one configuration three times, which varied by 3 points).
* **One machine, one engine build, one quantisation per model.** Results may not transfer to other GPUs, drivers or quantisations; speed differences between quantisations of the same model were not studied systematically.
* **Agent frameworks change quickly.** Results refer to Hermes 0.22.2 (0.22.6 in deployment) and OpenClaw 2026.10.5; the tool-bridge behaviour, for example, changed between versions.
* **Study 11 is qualitative.** One valid run; the comparison arm was invalid; deployment notes are single events.
* **Not compared.** FTS5 against semantic vector retrieval; discrete GPUs; concurrency (one user, one slot).

## 9 Conclusions and future work

On a mini PC with an integrated GPU, a 3B-active mixture-of-experts model answers secretary-style questions about logs, projects and tools at the ceiling of our dataset, interactively when reasoning is off, and with no clear loss of accuracy at 64k tokens in one run per configuration (RQ1-RQ3). What it does not do reliably, counting on long text, is done exactly and faster by two generic tools (RQ4). The production configuration fits in the 16 GiB carve-out plus about 3 GiB of host memory, but the model is sensitive to other workloads on shared memory (RQ5). Full-text search with model-written summaries is the best retrieval method we tested at scale (RQ6); constrained output brings nothing for these tasks (RQ7). Inside agent frameworks the local model reaches the task scores of a cloud configuration, but the frameworks' behaviour (acting before asking, declared but not performed actions, tool restrictions that can be composed away) is the real risk (RQ8).

The practical conclusion is architectural rather than about models: keep the model, move exactness and safety into deterministic code. Future work follows from it: a small agent written for local models, with a minimal fixed prompt, tools that enforce their own confirmations and a deterministic scheduler; a fresh evaluation set graded by state, built before the agent; then, only with real usage data, a small fine-tuned model for routine requests.

## Appendices

* **A Reproducibility**: [`docs/reproducibility.md`](../docs/reproducibility.md); one command, `bash tools/check_all.sh`, verifies manifests, provenance hashes, validators, unit tests, re-grading of all stored answers with the frozen grader, the tidy tables and the tables of this paper.
* **B Datasets**: [`docs/datasets.md`](../docs/datasets.md), [`docs/appendix-v2-questions.md`](../docs/appendix-v2-questions.md), [`docs/appendix-kb-questions.md`](../docs/appendix-kb-questions.md), [`docs/appendix-v3-tasks.md`](../docs/appendix-v3-tasks.md).
* **C Grader history**: [`docs/grader-changelog.md`](../docs/grader-changelog.md).
* **D Grader audit**: [`results/03-quality-v2/audit-2.9/`](../results/03-quality-v2/audit-2.9/).
* **E Agent prompts and configurations**: [`results/10-agents/prompts/`](../results/10-agents/prompts/), [`configs/`](../configs/).
* **F Data dictionary**: [`docs/data-dictionary.md`](../docs/data-dictionary.md).
