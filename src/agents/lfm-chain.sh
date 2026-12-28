#!/bin/bash
# v3-tuning (OK Enzino 2026-10-20): LFM2.5-24B-A2B Q4_K_M (ragiona sempre, nessun INJECT) · Hermes puro+A+B2 (v3hpb2) -> results/v3-tuning/local-lfm-hermes-puroAB2.
# Presuppone llama-server LFM già su :8080 e proxy :8090 senza INJECT (avviati a mano per il collaudo); a fine run li ferma.
cd ~/hermes-bench
log=logs/lfm-chain-$(date +%m%d-%H%M%S).log
say() { echo "$(date +%T) $*" | tee -a $log; }
say "== run completo LFM2.5-24B · B2"
python3 -u run_v3.py hermes --label local-lfm-hermes-puroAB2 --backend local --hprofile v3hpb2 --phase v3-tuning 2>&1 | tee -a $log | grep -E "^V|TOTALE"
kill $(pgrep -x llama-server) 2>/dev/null; kill $(pgrep -f "proxy.py 8090") 2>/dev/null; say "== fine coda, server e proxy fermati"
