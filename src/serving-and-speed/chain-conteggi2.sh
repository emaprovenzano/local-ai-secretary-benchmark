#!/bin/bash
# uso: chain-conteggi2.sh <dataset:rep> [<dataset:rep> ...]   es. v2:0 v2-64k:0
# Lancia in sequenza run_conteggi2.py (test 3 del 2026-10-26) con memwatch in parallelo. Log: ~/bench/chain-conteggi2-<data>.log
[ $# -eq 0 ] && { echo "uso: chain-conteggi2.sh <dataset:rep> ..."; exit 1; }
export BIOS_UMA=${BIOS_UMA:-16G} BIOS_POWER=${BIOS_POWER:-balanced}
log=~/bench/chain-conteggi2-$(date +%m%d-%H%M%S).log
cd ~/llm-eval-synth || exit 1
lab=qwen3.6-35b-a3b-nothink-cnt2
say() { echo "$(date -u +%H:%M:%S) $*" | tee -a "$log"; }
say "catena conteggi: $*"
summary=()
for item in "$@"; do
  ds=${item%%:*}; rep=${item##*:}
  rdir=results/v2-conteggi2; [ "$ds" = v2-64k ] && rdir=results/v2-conteggi2-64k
  while pgrep -x llama-server >/dev/null; do sleep 30; done
  say "== start $ds r$rep"
  ~/bench/memwatch.sh "cnt2-$ds-r$rep" >> "$log" 2>&1 & mw=$!
  t0=$(date +%s)
  python3 -u scripts/run_conteggi2.py $lab --rep "$rep" --dataset "$ds" 2>&1 | grep -E "^(OK|FAIL|TOTALE|RUN |server|stop|scritto|Traceback|Error|s[123]-)" | cut -c1-200 | tee -a "$log"
  rc=${PIPESTATUS[0]}
  sleep 15; kill $mw 2>/dev/null; wait $mw 2>/dev/null
  dt=$(( ($(date +%s) - t0) / 60 ))
  tot=$(grep -h "^TOTALE" $rdir/$lab.r$rep.console.log 2>/dev/null | tail -1 | awk '{print $2}')
  say "== fine $ds r$rep rc=$rc ${dt} min ${tot:-?}"
  summary+=("$ds r$rep rc=$rc ${dt}min ${tot:-?}")
done
say "riepilogo:"; for s in "${summary[@]}"; do say "  $s"; done
pgrep -a llama-server && say "ATTENZIONE: llama-server ancora attivo" || say "nessun llama-server residuo"
