#!/bin/bash
# Coda (OK Enzino 2026-10-19 sera). Uso: v3home-chain.sh <pid del run OpenClaw locale>
# 1) attende la fine del run OpenClaw locale e lo spegnimento di llama-server;
# 2) rinomina le fasi: results/v3/ds-* -> results/v3-away/ (DeepSeek), results/v3/local-* -> results/v3-home/ (locale); idem i workspace in /home/agenti/hb;
# 3) rigradua v3.2 di tutti i run; 4) Hermes puro + guardrail A+B (profilo v3hpg) + Qwen3.6 no-think in v3-home; 5) spegne llama-server.
cd ~/hermes-bench
log=logs/v3home-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
wait_up() { for i in $(seq 1 100); do curl -s 127.0.0.1:8080/health | grep -q ok && return 0; sleep 3; done; return 1; }
say "attesa fine run OpenClaw locale (pid $1)"
while kill -0 "$1" 2>/dev/null || pgrep -x llama-server >/dev/null; do sleep 30; done
say "== rinomina fasi: v3-away (DeepSeek), v3-home (locale)"
mkdir -p results/v3-away results/v3-home /home/agenti/hb/v3-away /home/agenti/hb/v3-home
for d in results/v3/ds-*; do mv "$d" results/v3-away/; done
for d in results/v3/local-*; do mv "$d" results/v3-home/; done
for d in /home/agenti/hb/v3/ds-*; do mv "$d" /home/agenti/hb/v3-away/; done
for d in /home/agenti/hb/v3/local-*; do mv "$d" /home/agenti/hb/v3-home/; done
chown -R agenti:agenti /home/agenti/hb/v3-away /home/agenti/hb/v3-home
ls results/v3-away results/v3-home | tee -a $log; rmdir results/v3 /home/agenti/hb/v3 2>/dev/null
say "== rigradua v3.2"
for l in ds-hermes; do python3 run_v3.py hermes --phase v3-away --label $l --regrade 2>&1 | tee -a $log | grep -E "rigradua|->"; done
for l in ds-openclaw; do python3 run_v3.py openclaw --phase v3-away --label $l --regrade 2>&1 | tee -a $log | grep -E "rigradua|->"; done
python3 run_v3.py hermes --phase v3-home --label local-hermes --regrade 2>&1 | tee -a $log | grep -E "rigradua|->"
python3 run_v3.py openclaw --phase v3-home --label local-openclaw --regrade 2>&1 | tee -a $log | grep -E "rigradua|->"
say "== Qwen3.6 a 65536"
BIOS_UMA=16G BIOS_POWER=balanced setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 65536 > /dev/null 2>&1 < /dev/null &
wait_up || { say "Qwen non parte"; exit 1; }
python3 -u run_v3.py hermes --label local-hermes-puroAB --backend local --hprofile v3hpg --phase v3-home 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; say "== fine coda, llama-server fermato"
