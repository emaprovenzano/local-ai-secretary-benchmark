<div align="center">

# Choosing a Local LLM for a Personal Secretary Agent on an Integrated GPU

**Can a mini PC with no graphics card run a daily AI secretary? Eleven reproducible studies say yes — and show that the model is not what breaks first.**

[![Paper](https://img.shields.io/badge/paper-v1.0-blue)](paper/paper.md)
[![Studies](https://img.shields.io/badge/studies-11-teal)](#the-eleven-studies)
[![Code: MIT](https://img.shields.io/badge/code-MIT-green)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data%20%26%20text-CC%20BY%204.0-lightgrey)](LICENSE)
[![llama.cpp c83f3058b](https://img.shields.io/badge/llama.cpp-c83f3058b-orange)](docs/hardware-software.md)

[Read the Paper](paper/paper.md) · [Key Findings](#key-findings) · [Leaderboard](#the-leaderboard-frozen-v2-dataset-87-questions) · [Recommended Architecture](#recommended-architecture) · [Reproduce](#reproducible-by-design)

</div>

<p align="center">
  <img src="paper/figures/igpu-speed-vs-quality.svg" alt="Sparse MoE vs Dense models on Radeon 760M iGPU: generation speed and accuracy on frozen v2" width="100%">
</p>

> **Testbed:** one **GMKtec M6** mini PC — Ryzen 5 7640HS, **Radeon 760M iGPU** (Vulkan, 16 GiB UMA), 32 GB DDR5-4800 unified memory (76.8 GB/s theoretical peak). **No discrete GPU; a cloud model appears only as the reference in the agent study.** Models were judged on a secretary's daily work: reading logs and project files, counting and listing events, admitting when data is missing, calling tools safely, searching a knowledge base, and running inside an agent framework.

---

## Key findings

| | Finding | Evidence |
|---|---|---|
| 🏆 | **One model wins, and it is a sparse one.** Qwen3.6-35B-A3B (MoE, ~3B active params, 3-bit) averages **86.7 / 87** across 3 reps at **22.3 t/s**. Dense 24–27B models crawl at **4–5 t/s**. | [§5.1](paper/paper.md#51-speed-study-01), [§5.2](paper/paper.md#52-quality-on-the-frozen-dataset-study-03) |
| 🧠 | **Reasoning mostly means counting aloud.** Free reasoning takes **3×** the time of reasoning off (114 vs 35 min for 87 questions) for only +4.7 answers, almost all counts. | [§5.3](paper/paper.md#53-reasoning-modes-study-04) |
| 🔢 | **Move counting to code and the gap closes.** With two generic tools (regex count, grouped count), the non-reasoning model gets **45 / 45** true counts right at reasoning-off speed. | [§5.5](paper/paper.md#55-counting-in-code-study-06) |
| 📏 | **64k context mostly holds up.** With logs padded to ~40k tokens: **38 / 39** with free reasoning, 34 / 39 with reasoning off (36 / 39 at the normal context; one run each); prompt processing grows with length and generation slows by ~20%. | [§5.4](paper/paper.md#54-long-context-study-05) |
| 🔎 | **Full-text search beats grep at scale.** On 715 notes: `grep` **13 / 33**, SQLite FTS5 **22.7**, FTS5 + model summaries **27.7**, + two-step rule **30.3**. | [§5.7](paper/paper.md#57-knowledge-base-retrieval-study-08) |
| 🚦 | **Memory bandwidth is shared.** Generation drops **−27%** with 3 competing processes and **−46%** with 8. Keep the inference node dedicated. | [§5.6](paper/paper.md#56-memory-and-bandwidth-study-07) |
| 🤖 | **The model matches the cloud inside an agent, but the agent misbehaves.** Best local Hermes hits **84.0 / 100** (cloud: 76–91), yet frameworks still act before asking, declare unexecuted actions, and bypassed disabled shell tools via file + scheduler. | [§5.9](paper/paper.md#59-agent-frameworks-study-10), [§5.11](paper/paper.md#511-pre-deployment-evaluation-and-deployment-notes-study-11-qualitative) |

> **The bottom line:** on this class of hardware the model is not the bottleneck. **Confirmations, counts and scheduled actions must be enforced by deterministic code**, outside the model and outside the agent's prompt.

---

## The leaderboard (frozen v2 dataset, 87 questions)

| Model (GGUF) | Architecture | Correct (mean of reps) | Generation on iGPU | Minutes per run | Verdict |
|---|---|---|---|---|---|
| **Qwen3.6-35B-A3B** UD-Q3_K_XL | MoE · 3B active | **86.7** (87 / 87 / 86) | 22.3 t/s | 114 (35 reasoning off) | ✅ chosen |
| Gemma4-26B-A4B UD-Q4_K_M | MoE · 4B active | 84.0 (85 / 84 / 83) | 18.8 t/s | 123 | accurate, slower |
| Gemma4-12B QAT UD-Q4_K_XL | Dense · 12B | 82.0 (84 / 81 / 81) | 10.3 t/s | 178 | dense, slow |
| Qwen3.5-9B Q4_K_M | Dense · 9B | 79 | 13.2 t/s | 226 | dense, slow |
| gpt-oss-20b MXFP4 | MoE · 3.6B active | 77.7 (77 / 77 / 79) | 26.7 t/s | 47 | fast, less accurate |
| Qwen3-30B-A3B Q4_K_S | MoE · 3B active | 76 | 34.8 t/s | 49 | fastest, less accurate |
| Granite 4.2 8B | Dense · 8B | 74 | – | 352 | slowest run |

Showing the top 7 of 9 models from Study 03 (`spark-x2.6-4b` at 72/87 and `lfm2.5-8b-a1b` at 56/87 are omitted here). Full tables, Wilson 95% confidence intervals and `pass^k` are in [§5.2 of the paper](paper/paper.md#52-quality-on-the-frozen-dataset-study-03). All tables and charts are generated from [`results/tidy/`](results/tidy) by [`paper/make_tables.py`](paper/make_tables.py) and [`paper/make_figures.py`](paper/make_figures.py).

---

## System bottlenecks: reasoning cost & unified memory

Turning reasoning off cuts run time by **3×** (114 → 35 min), and two generic counting tools recover the lost accuracy (**45 / 45** true counts). Meanwhile, because CPU and iGPU share the same DDR5-4800 memory bus, competing workloads directly throttle token generation.

<p align="center">
  <img src="paper/figures/reasoning-and-bandwidth.svg" alt="Reasoning modes cost vs accuracy and unified memory bandwidth contention" width="100%">
</p>

## Retrieval at scale & agent frameworks

On 715 notes, SQLite FTS5 enriched with model-written summaries (`fts+`) plus a two-step rule more than doubles `grep` accuracy (**30.3** vs **13.0 / 33**). Inside agent frameworks, removing unnecessary tools and exposing the scheduler directly raised local Hermes from **66.5** to **84.0 / 100** — whereas adding six prompt guardrail rules dropped it back to **70.0**.

<p align="center">
  <img src="paper/figures/kb-and-agents.svg" alt="Knowledge-base retrieval on 715 notes and agent framework scores on v3" width="100%">
</p>

---

## Recommended architecture

```mermaid
flowchart LR
    U["User / Chat Gateway"] --> A["Trimmed Agent (minimal tools, no shell)"]
    A --> D["Deterministic Code Layer (counts, 2-step delete, scheduler, FTS5 KB)"]
    D -->|Auth HTTP| M["Dedicated GMKtec M6 (llama-server Vulkan, Qwen3.6-35B-A3B, 16 GiB VRAM + ~3.2 GiB RAM)"]
```

* **Two modes on one server (per request):** reasoning off for interactive tasks (35 min / 87 q, 84.0 on v3); free reasoning for offline log analysis.
* **Keep the inference node isolated:** context 32,768 (65,536 for agents), `--cache-ram 2048`, single slot, no heavy co-located services.
* **Hard rules in code, coding in the cloud:** confirmations, reminders, counts and permissions live in deterministic services; coding workloads stay on remote models ([full design in §7](paper/paper.md#7-recommended-architecture)).

---

## Reproducible by design

- **Frozen datasets** with SHA-256 manifests, seeded generators and ground truth computed by code.
- **Grader history in the open:** every correction was dry-run on all stored answers, approved and logged in [`docs/grader-changelog.md`](docs/grader-changelog.md).
- **Provenance for every file:** original path and SHA-256 in [`reproduce/PROVENANCE.csv`](reproduce/PROVENANCE.csv).
- **Failed and void runs are kept** with the reason they failed, not hidden.
- **One command checks it all** (hashes, validators, unit tests, re-grading, tidy tables, paper tables, SVG figures, markdown links & anchors):

```bash
bash tools/check_all.sh   # → ALL OK
```

---

## The eleven studies

| Study | Question | Folder |
|---|---|---|
| 01 Speed | How fast do the candidate models process and generate on this GPU and on the CPU? | [`results/01-speed`](results/01-speed) |
| 02 Quality v1 | First 29-question dataset (historic, before the freeze). | [`results/02-quality-v1`](results/02-quality-v1) |
| 03 Quality v2 | Frozen dataset: 87 questions (3 scenarios × 29 templates), 3 repetitions for the finalists, grader audit. | [`results/03-quality-v2`](results/03-quality-v2) |
| 04 Reasoning configurations | Free reasoning vs reasoning budgets vs reasoning off. | [`results/04-reasoning-configs`](results/04-reasoning-configs) |
| 05 Long context | The same task family with logs padded to about 40k tokens (64k context). | [`results/05-long-context-64k`](results/05-long-context-64k) |
| 06 Counting tools | Moving counting, filtering and listing from the model into code (two rounds). | [`results/06-counting-tools`](results/06-counting-tools) |
| 07 Memory and bandwidth | Memory footprint in production settings and the effect of shared memory bandwidth. | [`results/07-memory-bandwidth`](results/07-memory-bandwidth) |
| 08 Knowledge-base retrieval | grep vs SQLite FTS5 vs FTS5 with model-written summaries vs whole KB in the prompt (190 and 715 notes). | [`results/08-kb-retrieval`](results/08-kb-retrieval) |
| 09 Constrained output | JSON-schema constrained answers vs free answers. | [`results/09-constrained-output`](results/09-constrained-output) |
| 10 Agents | Two open-source agent frameworks on a 31-task, 100-point set; cloud reference vs local model; request-level token and timing logs. | [`results/10-agents`](results/10-agents) |
| 11 Pre-deployment (qualitative) | 100 realistic requests with two agent configurations, plus notes from the real deployment (one valid run; not a comparison). | [`results/11-golive`](results/11-golive) |

## Data at a glance

* **2,565** graded answers from 46 quality runs (41 *official*), 11 model files and 18 run labels, plus 203 answers from the historic v1 dataset.
* **135** llama-bench measurements across 15 model files (112 Vulkan, 23 CPU), 16 llama-server probes, 41 memory-sampling runs.
* **466** graded knowledge-base answers, **403** agent task results (13 runs of the 31-task set), **2,287** logged agent requests.
* The datasets are synthetic and in **Italian** on purpose, because the target is an Italian-speaking secretary. Everything else is in English.

## Start here

1. **Read the paper:** [`paper/paper.md`](paper/paper.md).
2. **Look at the data:** [`results/tidy/`](results/tidy) (start with `quality_runs.csv`; columns in [`results/tidy/README.md`](results/tidy/README.md) and [`docs/data-dictionary.md`](docs/data-dictionary.md)).
3. **Understand the method:** [`docs/methodology.md`](docs/methodology.md), then [`docs/datasets.md`](docs/datasets.md) and [`docs/graders.md`](docs/graders.md).
4. **Re-run the checks:** [`docs/reproducibility.md`](docs/reproducibility.md) (`python3 reproduce/materialize.py`, validators and unit tests, then `python3 tools/build_tidy.py`).

<details>
<summary><b>Repository layout</b></summary>

```
datasets/      the datasets, with generators, validators and SHA-256 manifests (frozen versions kept byte-identical)
src/           code, grouped by purpose (quality harness, counting tools, KB retrieval, serving and speed scripts, agents)
configs/       model/run configurations and agent profiles
environment/   hardware and software snapshots, model file hashes, command manifest
results/       raw results of every study, numbered, plus results/tidy/ (one-row-per-observation tables)
docs/          methodology, datasets, graders, grader changelog, hardware and software, reproducibility, data dictionary
reproduce/     PROVENANCE.csv (every file with its original path and SHA-256) and materialize.py
tools/         build_tidy.py (derives and cross-checks the tidy tables), check_all.sh, check_links.py
paper/         the paper (paper.md), make_tables.py, make_figures.py, and generated SVG figures/
```
</details>

## Limitations, in short

Synthetic scenarios (three per question template). Keyword/regex graders with measured error rates, and corrections made after seeing results (each approved, dry-run on all stored answers and logged). Few repetitions. One machine and one llama.cpp build. Model files are not redistributed. The agent results depend on framework versions current in October 2026. Full list: [§8 of the paper](paper/paper.md#8-threats-to-validity-and-limitations).

## Authorship

Author: **Emanuele Provenzano** ([@enzinodev](https://github.com/enzinodev)).

> Conceived, architected and directed by Emanuele Provenzano; implementation, test execution and writing by Claude (Anthropic models, through Claude Code) under his direction and review. He defined the problem and the target system, built and operated the infrastructure, made the architectural decisions, chose which models, frameworks and configurations were tested or discarded, set the process rules, and approved every change to the datasets and the graders (each one is logged in [`docs/grader-changelog.md`](docs/grader-changelog.md)). Details: [`docs/authorship-and-contributions.md`](docs/authorship-and-contributions.md).

## License and citation

Code under the **MIT License**, data and text under **CC BY 4.0** (details in [`LICENSE`](LICENSE)). Model files are not redistributed. To cite this work, use [`CITATION.cff`](CITATION.cff) (GitHub shows a "Cite this repository" button).
