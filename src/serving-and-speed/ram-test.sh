#!/bin/bash
# Misura RAM lato modello (MISURA-RAM.md): 1) run v2 no-think con ctx 32768 e --cache-ram 2048 + memwatch; 2) prova di contesa sulla banda.
# Log: ~/bench/ram-test-<data>.log (anche a schermo)
export BIOS_UMA=${BIOS_UMA:-16G} BIOS_POWER=${BIOS_POWER:-balanced}
log=~/bench/ram-test-$(date +%m%d-%H%M%S).log
cd ~/llm-eval-synth || exit 1
say() { echo "$(date -u +%H:%M:%S) $*" | tee -a "$log"; }
while pgrep -x llama-server >/dev/null; do sleep 30; done
say "== 1) run v2 no-think, ctx 32768, --cache-ram 2048"
~/bench/memwatch.sh ram-prod >> "$log" 2>&1 & mw=$!
python3 -u scripts/run_ram.py qwen3.6-35b-a3b-nothink-ram --rep 0 2>&1 | grep -E "^(OK|FAIL|TOTALE|RUN |server|stop|scritto|Traceback|Error|extract|reason|honesty|tool|scenario)" | cut -c1-200 | tee -a "$log"
sleep 15; kill $mw 2>/dev/null; wait $mw 2>/dev/null
say "== 2) prova di contesa sulla banda (server ctx 32768, --cache-ram 2048)"
setsid nohup bash ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 32768 --cache-ram 2048 > ~/bench/ram-test-server.log 2>&1 < /dev/null &
until curl -sf http://127.0.0.1:8080/health >/dev/null; do sleep 3; done
python3 -u scripts/prova_banda.py --hogs 0,3,8 --trials 3 --out results/v2-ram/banda.json 2>&1 | tee -a "$log"
kill $(pgrep -x llama-server); sleep 10
pgrep -x llama-server && say "ATTENZIONE: llama-server ancora attivo" || say "nessun llama-server residuo"
say "fine"
