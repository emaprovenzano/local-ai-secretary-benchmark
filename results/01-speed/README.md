# 01 Speed
**Question.** How fast does each candidate model process a prompt (`pp`) and generate tokens (`tg`) on the iGPU (Vulkan) and on the CPU?
**Method.** `run.sh` wrapper around `llama-bench` (5 repetitions by default), with an environment snapshot per run ([`docs/methodology.md`](../../docs/methodology.md#01-speed)).
**Contents.**
* `runs/`: raw `llama-bench` JSON, logs and compact tables of each benchmark run.
* `all_results.csv`: all measurements flattened (151 rows: 135 llama-bench measurements + 16 llama-server probes of the speculative-decoding test).
* `sanity-uma/`: sanity runs when the UMA setting changed from 6 to 16 GiB.
* `scoreboard/`: Llama-2-7B Q4_0 reference measurement for comparison with the public llama.cpp Vulkan scoreboard.
* `cpu-and-depth/`: CPU-only and depth (context already filled) tests, including a virtual-machine thread test.
* `discarded-2026-10-14/`: runs discarded because file names collided (minute-resolution names; fixed to second resolution) and re-done.
**Derived table.** `../tidy/speed_runs.csv` (+ `speed_server_probes.csv` for the speculative-decoding probes).
