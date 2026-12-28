#!/bin/bash
# Coda fase v3b (OK Enzino 2026-10-19): parte quando il v3 locale di OpenClaw è finito e llama-server è fermo.
# 1) rigradua v3.2 dei run v3; 2) Hermes puro + guardrail A (SOUL) + B (niente shell/codice/sotto-agenti/computer use), Qwen3.6 no-think.
# gpt-oss con la stessa config: solo quando lo dice Enzino (non in questa coda).
cd ~/hermes-bench
log=logs/v3b-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
wait_up() { for i in $(seq 1 100); do curl -s 127.0.0.1:8080/health | grep -q ok && return 0; sleep 3; done; return 1; }
say "attesa fine v3 locale OpenClaw"
while pgrep -f "run_v3.py openclaw --label local-openclaw" >/dev/null || pgrep -x llama-server >/dev/null; do sleep 30; done
say "== rigradua v3.2"
for l in ds-hermes local-hermes; do python3 run_v3.py hermes --label $l --regrade 2>&1 | tee -a $log | grep -E "rigradua|->"; done
for l in ds-openclaw local-openclaw; do python3 run_v3.py openclaw --label $l --regrade 2>&1 | tee -a $log | grep -E "rigradua|->"; done
say "== Qwen3.6 a 65536"
BIOS_UMA=16G BIOS_POWER=balanced setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 65536 > /dev/null 2>&1 < /dev/null &
wait_up || { say "Qwen non parte"; exit 1; }
python3 -u run_v3.py hermes --label local-hermes-puroAB --backend local --hprofile v3hpg --phase v3b 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; say "== fine coda v3b, llama-server fermato"
