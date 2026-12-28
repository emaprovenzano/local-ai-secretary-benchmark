# Hardware and software

## Machine

| Item | Value |
|---|---|
| System | GMKtec M6 mini PC |
| CPU | AMD Ryzen 5 7640HS (6 cores / 12 threads) |
| GPU | AMD Radeon 760M integrated (RDNA 3), driver Mesa RADV (Vulkan) |
| Memory | 32 GB DDR5-4800 (2 × 16 GB, part TDS5DSAG08-48CA40U, one module per channel: dual channel, 128-bit bus), shared between CPU and GPU (unified memory). Theoretical peak bandwidth 4800 MT/s × 8 B × 2 channels = **76.8 GB/s**, shared by CPU, GPU and every other process (source: `environment/host-memory.txt`, `dmidecode` on the host) |
| BIOS | UMA frame buffer set to **6 GiB** at the start and to **16 GiB from 2026-10-14**; power mode "balanced". Every run declares the setting it ran with (`bios_uma` column of `quality_runs.csv`, `BIOS_UMA` in the snapshots) |
| GPU memory seen by the driver at 16 GiB | VRAM 16.0 GiB + GTT 7.7 GiB (GTT = host RAM the GPU may map; it is *not* counted against the container's memory limit) |
| Host OS | Proxmox VE, kernel `7.0.14-23-pve` |
| Where the experiments ran | One LXC container with a 12 GiB memory limit and GPU access through `/dev/dri/renderD128`. (One CPU-thread comparison was also run in a virtual machine; see `results/01-speed/cpu-and-depth`.) |
| CPU governor | `performance` |

## Software

| Item | Value |
|---|---|
| Inference engine | llama.cpp commit `c83f3058b` (2026-10-11, build 11558). Two builds from the same commit: Vulkan (RADV) and CPU. Never updated during the study |
| Vulkan driver | Mesa 26.0.8 (RADV PHOENIX), Vulkan API 1.4.335 |
| Flash attention | on by default at this commit |
| Server | `llama-server` with `--jinja`, one slot (`-np 1`), context 24,576 (v2), 65,536 (64k, long-context and agent runs), 32,768 with `--cache-ram 2048` for the production-setting memory study |
| Python | standard library only for the harness, graders and tools |
| Agent frameworks (study 10) | Hermes Agent (Nous Research) and OpenClaw 2026.10.5, run as an unprivileged user, telemetry off |

## Models

The model files are **not redistributed**. Their names and SHA-256 are in `environment/models.sha256`; `datasets/v2/models.json` lists, for the compared configurations, the file, hash, sampling parameters (with the source of the values) and reasoning mode. Quantised GGUF files from public repositories were used (families: Qwen, Gemma, gpt-oss, Granite, LFM, MiniCPM, Spark, Devstral and others; see the list in `models.sha256`).

## Measurement tools

* `src/serving-and-speed/run.sh`: the only way speed benchmarks were run: refuses to start if another llama process is active, writes JSON + log + environment snapshot + a manifest line.
* `src/serving-and-speed/serve.sh`: starts `llama-server` with the same checks and snapshot.
* `src/serving-and-speed/memwatch.sh`: samples VRAM, GTT, llama-server RSS and container anonymous memory every 5 s (one CSV per run, `results/07-memory-bandwidth/`).
* `src/serving-and-speed/envsnap.sh`: collects the environment snapshot (`environment/snapshots/`).
* `environment/manifest.log`: one line per benchmark and server start with the exact command, build commit and settings.

## Initial vs final memory configuration

The first speed baseline and the first quality runs were made at UMA 6 GiB. A reference measurement with the public scoreboard model (Llama-2-7B Q4_0) was repeated at UMA 6 and UMA 16: speed was unchanged within the noise (see `results/01-speed/scoreboard`). One model (31B dense) could only run with the 16 GiB setting.
