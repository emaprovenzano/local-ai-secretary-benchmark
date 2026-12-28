#!/bin/bash
# Coda (OK Enzino 2026-10-20): Hermes puro (profilo v3hp, senza guardrail) 1) DeepSeek -> v3-away/ds-hermes-puro;
# 2) Qwen3.6 no-think a 65536 -> v3-home/local-hermes-puro. A fine coda spegne proxy e llama-server.
cd ~/hermes-bench
log=logs/puro-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
wait_up() { for i in $(seq 1 100); do curl -s 127.0.0.1:8080/health | grep -q ok && return 0; sleep 3; done; return 1; }
say "== proxy DeepSeek :8089"
BACKEND_URL=https://api.deepseek.com KEY_FILE=~/.secrets/deepseek.key setsid nohup python3 proxy.py 8089 >> $log 2>&1 < /dev/null & P1=$!
sleep 2
python3 -u run_v3.py hermes --label ds-hermes-puro --backend ds --hprofile v3hp --phase v3-away 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $P1 2>/dev/null
say "== Qwen3.6 a 65536 + proxy no-think :8090"
BIOS_UMA=16G BIOS_POWER=balanced setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 65536 > /dev/null 2>&1 < /dev/null &
BACKEND_URL=http://127.0.0.1:8080 INJECT='{"chat_template_kwargs":{"enable_thinking":false}}' setsid nohup python3 proxy.py 8090 >> $log 2>&1 < /dev/null & P2=$!
wait_up || { say "Qwen non parte"; kill $P2; exit 1; }
python3 -u run_v3.py hermes --label local-hermes-puro --backend local --hprofile v3hp --phase v3-home 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; kill $P2 2>/dev/null; say "== fine coda, server e proxy fermati"
