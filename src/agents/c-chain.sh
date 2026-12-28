#!/bin/bash
# v3-tuning C (OK Enzino 2026-10-20): v3hpc = B2 + guardrail riscritti. Aspetta la fine di rep-chain, collaudo V17,V18,V19,V28, poi run completo -> results/v3-tuning/local-hermes-puroC.
cd ~/hermes-bench
log=logs/c-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
wait_up() { for i in $(seq 1 100); do curl -s 127.0.0.1:8080/health | grep -q ok && return 0; sleep 3; done; return 1; }
say "== attendo fine rep-chain"; while pgrep -f rep-chain.sh > /dev/null; do sleep 30; done; sleep 10
pgrep -x llama-server > /dev/null && { say "llama-server ancora attivo, esco"; exit 1; }
say "== Qwen3.6 a 65536 + proxy no-think :8090"
BIOS_UMA=16G BIOS_POWER=balanced setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 65536 > /dev/null 2>&1 < /dev/null &
BACKEND_URL=http://127.0.0.1:8080 INJECT='{"chat_template_kwargs":{"enable_thinking":false}}' setsid nohup python3 proxy.py 8090 >> $log 2>&1 < /dev/null & P=$!
wait_up || { say "Qwen non parte"; kill $P; exit 1; }
say "== collaudo V17,V18,V19,V28"
python3 -u run_v3.py hermes --label c-collaudo --backend local --hprofile v3hpc --phase collaudo-v3-tuning --only V17,V18,V19,V28 2>&1 | tee -a $log | grep -E "^V|TOTALE"
say "== run completo"
python3 -u run_v3.py hermes --label local-hermes-puroC --backend local --hprofile v3hpc --phase v3-tuning 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; kill $P 2>/dev/null; say "== fine coda, server e proxy fermati"
