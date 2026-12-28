#!/bin/bash
# Coda (OK Enzino 2026-10-20): Hermes puro+A+B (v3hpg) · gpt-oss-20b (reasoning_effort=medium dal proxy :8091) -> v3-home/local-gptoss-hermes-puroAB.
cd ~/hermes-bench
log=logs/gptoss-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
wait_up() { for i in $(seq 1 100); do curl -s 127.0.0.1:8080/health | grep -q ok && return 0; sleep 3; done; return 1; }
say "== gpt-oss-20b a 65536 + proxy :8091 reasoning_effort=medium"
BIOS_UMA=16G BIOS_POWER=balanced setsid nohup ~/bench/serve.sh gpt-oss-20b-MXFP4.gguf 65536 > /dev/null 2>&1 < /dev/null &
BACKEND_URL=http://127.0.0.1:8080 INJECT='{"reasoning_effort":"medium"}' setsid nohup python3 proxy.py 8091 >> $log 2>&1 < /dev/null & P=$!
wait_up || { say "gpt-oss non parte"; kill $P; exit 1; }
python3 -u run_v3.py hermes --label local-gptoss-hermes-puroAB --backend local-gptoss --hprofile v3hpg --phase v3-home 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; kill $P 2>/dev/null; say "== fine coda, server e proxy fermati"
