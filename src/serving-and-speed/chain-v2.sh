#!/bin/bash
# uso: chain-v2.sh <label:rep> [<label:rep> ...]
# Lancia in sequenza i run v2 ufficiali (run_v2.py), ognuno con memwatch in parallelo.
# Prima di ogni run aspetta che non ci sia nessun llama-server; se un run fallisce passa al successivo.
# Opzionali: CHAIN_MODELS=<models.json> CHAIN_RDIR=<dir risultati> (default v2/models.json e results/v2; per le prove 2.8b),
#            CHAIN_DATASET=<cartella dataset> (default v2; es. v2-64k).
# Log: ~/bench/chain-v2-<data>.log (anche a schermo); a fine catena riepilogo con esito e durata per run.
[ $# -eq 0 ] && { echo "uso: chain-v2.sh <label:rep> ..."; exit 1; }
log=~/bench/chain-v2-$(date +%m%d-%H%M%S).log
cd ~/llm-eval-synth || exit 1
rdir=${CHAIN_RDIR:-results/v2}
extra=(--results-dir "$rdir"); [ -n "$CHAIN_MODELS" ] && extra+=(--models "$CHAIN_MODELS"); [ -n "$CHAIN_DATASET" ] && extra+=(--dataset "$CHAIN_DATASET")
say() { echo "$(date -u +%H:%M:%S) $*" | tee -a "$log"; }
say "catena: $* (risultati: $rdir${CHAIN_MODELS:+, modelli: $CHAIN_MODELS}${CHAIN_DATASET:+, dataset: $CHAIN_DATASET})"
summary=()
for item in "$@"; do
  lab=${item%%:*}; rep=${item##*:}
  while pgrep -x llama-server >/dev/null; do sleep 30; done
  say "== start $lab r$rep"
  ~/bench/memwatch.sh "$lab-r$rep${CHAIN_DATASET:+-$CHAIN_DATASET}" >> "$log" 2>&1 & mw=$!
  t0=$(date +%s)
  python3 -u scripts/run_v2.py "$lab" --rep "$rep" "${extra[@]}" 2>&1 | grep -E "^(OK|FAIL|TOTALE|RUN UFFICIALE|server|stop|scritto|Traceback|Error)" | tee -a "$log"
  rc=${PIPESTATUS[0]}
  sleep 15; kill $mw 2>/dev/null; wait $mw 2>/dev/null   # se il server non è mai partito memwatch non uscirebbe da solo
  dt=$(( ($(date +%s) - t0) / 60 ))
  tot=$(grep -h "^TOTALE" $rdir/$lab.r$rep.console.log 2>/dev/null | tail -1 | awk '{print $2}')
  say "== fine $lab r$rep rc=$rc ${dt} min ${tot:-?}"
  summary+=("$lab r$rep rc=$rc ${dt}min ${tot:-?}")
done
say "riepilogo:"; for s in "${summary[@]}"; do say "  $s"; done
pgrep -a llama-server && say "ATTENZIONE: llama-server ancora attivo" || say "nessun llama-server residuo"
