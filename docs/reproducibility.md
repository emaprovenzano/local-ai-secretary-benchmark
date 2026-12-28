# Reproducibility

## What can be verified without a GPU (minutes)

1. **Dataset integrity** (frozen files are byte-identical to the originals):
   ```
   cd datasets/v2 && sha256sum -c MANIFEST.sha256
   # same for datasets/v2-64k, datasets/v3, datasets/kb-retrieval/corpus-190, corpus-715
   ```
2. **Every file of the repository against the original**: `reproduce/PROVENANCE.csv` lists each file with its original path and SHA-256. The few files changed for the release (internal notes removed from one archive, a container name redacted, checksum paths fixed) are marked in its `note` column.
3. **Rebuild the original working layout** (the original scripts locate data with paths relative to their own folder, so they run unmodified, and their recorded hashes stay valid, only in that layout):
   ```
   python3 reproduce/materialize.py /tmp/work        # copies files to /tmp/work/{llm-eval-synth,bench,hermes-bench}
   cd /tmp/work/llm-eval-synth
   python3 scripts/validate.py .                      # datasets v1/v2 (regeneration, facts, reference/wrong answers)  -> ALL OK
   python3 scripts/validate_64k.py                    #                                                                 -> ALL OK
   python3 scripts/validate_v3.py                     #                                                                 -> ALL OK
   (cd golive && python3 validate.py)                 # study 11 dataset and orchestrator stub                          -> ALL OK
   python3 scripts/test_grade.py; python3 scripts/test_run_v2.py; python3 scripts/test_conteggi.py; python3 scripts/test_conteggi2.py
   ```
   Note: `test_run_v2.py` and `golive/validate.py` skip host-specific checks (`~/llama.cpp` git commit and the external `n100` plugin directory) when those external paths are absent.
4. **Re-grade every stored answer with the frozen grader** (no server needed):
   ```
   python3 scripts/run_v2.py all --regrade --dry-run
   ```
   Checked when this repository was assembled: 16 official v2 runs, **0 rows changed** (stored scores equal the scores the frozen grader gives today).
5. **Rebuild and cross-check the tidy tables**: `python3 tools/build_tidy.py` (it fails if a derived table disagrees with the original `summary.csv` or with the totals in a run's `meta.json`) and `python3 tools/build_appendices.py` for the question appendices.

## What needs the hardware and the model files

* Install llama.cpp at commit `c83f3058b` with the Vulkan backend (Mesa RADV 26.0.x) on an AMD iGPU; set the BIOS UMA frame buffer to 16 GiB.
* Download the model files named in `environment/models.sha256` and check their SHA-256 (the runner refuses to start otherwise).
* Speed: `src/serving-and-speed/run.sh <label> <cpu|vk> <model.gguf> <llama-bench args>`.
* Quality: `python3 scripts/run_v2.py <label> --rep <N>` (starts and stops the server itself; `--dry-run` first), or the chain scripts for several runs in a row. Study-specific runners: see the README of each `results/NN-*` folder.

## Sources of non-determinism

Sampling is stochastic (temperature as recommended by each model card, seed `1000 + repetition`), and GPU floating-point reductions are not bit-reproducible, so two runs of the same configuration can differ by a few questions; this is why finalists were run three times and repetitions are reported individually. Timings depend on thermal state, other load on the machine and the memory configuration; the environment snapshots record what could be recorded.

## What is not in the repository

* Model files (names and hashes only).
* The raw request-level logs of the agent runs (about 105 MB; 33.8 MB compressed): not committed to git because of size; the compact table `results/tidy/agent_requests.csv` is derived from them.
* Standalone server console logs of the 93 `serve.sh` starts (about 14 MB): the flags and environment of each start are in `environment/snapshots/*.env.txt` and `environment/manifest.log` (the `*.server.console.log` files captured by the quality runners are included in `results/`).
* Pilot logs of the agent runs and working directories of the agents.
* Internal working documents (plans, diaries, architecture notes); these are intentionally outside the scope of this release.
