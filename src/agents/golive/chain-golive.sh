#!/bin/bash
# uso: chain-golive.sh <braccio:rep> [<braccio:rep> ...]   es. pulito:0 n100:0
# Valutazione pre go-live (golive/README.md): per ogni braccio avvia (se serve) stub, controlla server e proxy, lancia run_golive.py con memwatch.
# A fine catena ferma stub, proxy e llama-server. Log: ~/bench/chain-golive-<data>.log
[ $# -eq 0 ] && { echo "uso: chain-golive.sh <braccio:rep> ..."; exit 1; }
export BIOS_UMA=${BIOS_UMA:-16G} BIOS_POWER=${BIOS_POWER:-balanced}
log=~/bench/chain-golive-$(date +%m%d-%H%M%S).log
cd ~/llm-eval-synth/golive || exit 1
say() { echo "$(date -u +%H:%M:%S) $*" | tee -a "$log"; }
python3 validate.py 2>&1 | tail -2 | tee -a "$log"
curl -sf http://127.0.0.1:8080/health >/dev/null || { say "ERRORE: llama-server non risponde su :8080"; exit 2; }
curl -s -o /dev/null http://127.0.0.1:8090/v1/models || { say "ERRORE: proxy no-think non risponde su :8090"; exit 2; }
for item in "$@"; do
  arm=${item%%:*}; rep=${item##*:}
  if [ "$arm" = n100 ]; then curl -sf http://127.0.0.1:9000/__state >/dev/null || { say "ERRORE: stub non risponde su :9000"; exit 2; }; fi
  say "== start $arm r$rep"
  ~/bench/memwatch.sh "golive-$arm-r$rep" >> "$log" 2>&1 & mw=$!
  t0=$(date +%s)
  python3 -u run_golive.py "$arm" --rep "$rep" 2>&1 | tee -a "$log" | grep -E "^(TOTALE|ERRORE|Traceback)" 
  sleep 10; kill $mw 2>/dev/null; wait $mw 2>/dev/null
  say "== fine $arm r$rep $(( ($(date +%s) - t0) / 60 )) min"
done
kill $(ps -eo pid,cmd | awk '/stub_golive.py/ && !/awk/ {print $1}') 2>/dev/null
kill $(ps -eo pid,cmd | awk '/hermes-bench\/proxy.py 8090/ && !/awk/ {print $1}') 2>/dev/null
kill $(pgrep -x llama-server) 2>/dev/null; sleep 5
pgrep -x llama-server >/dev/null && say "ATTENZIONE: llama-server ancora attivo" || say "server, proxy e stub fermi"
