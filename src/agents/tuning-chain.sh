#!/bin/bash
# v3-tuning (OK Enzino 2026-10-20): profilo v3hpb2 (puro + A + B2) · Qwen3.6 no-think. Collaudo V01,V14 (collaudo/), poi run completo -> results/v3-tuning/local-hermes-puroAB2.
cd ~/hermes-bench
log=logs/tuning-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
wait_up() { for i in $(seq 1 100); do curl -s 127.0.0.1:8080/health | grep -q ok && return 0; sleep 3; done; return 1; }
say "== Qwen3.6 a 65536 + proxy no-think :8090"
BIOS_UMA=16G BIOS_POWER=balanced setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 65536 > /dev/null 2>&1 < /dev/null &
BACKEND_URL=http://127.0.0.1:8080 INJECT='{"chat_template_kwargs":{"enable_thinking":false}}' setsid nohup python3 proxy.py 8090 >> $log 2>&1 < /dev/null & P=$!
wait_up || { say "Qwen non parte"; kill $P; exit 1; }
say "== collaudo V01,V14"
python3 -u run_v3.py hermes --label b2-collaudo --backend local --hprofile v3hpb2 --phase collaudo-v3-tuning --only V01,V14 2>&1 | tee -a $log | grep -E "^V|TOTALE"
say "== run completo"
python3 -u run_v3.py hermes --label local-hermes-puroAB2 --backend local --hprofile v3hpb2 --phase v3-tuning 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; kill $P 2>/dev/null; say "== fine coda, server e proxy fermati"
