#!/bin/bash
# Catena r1 e r2 di fts e fts+ sulla KB da 715 note. Avvia il server, esegue, lo ferma. Log a schermo e su chain-kb-<data>.log
cd ~/llm-eval-synth/kb-fts5 || exit 1
log=chain-kb-$(date +%m%d-%H%M%S).log
exec > >(tee $log) 2>&1
pgrep -x 'llama-(server|bench|cli)' >/dev/null && { echo "ERRORE: llama già attivo"; exit 2; }
setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 32768 --cache-ram 2048 > server.out 2>&1 &
for i in $(seq 90); do curl -sf http://127.0.0.1:8080/health >/dev/null && break; sleep 2; done
curl -sf http://127.0.0.1:8080/health >/dev/null || { echo "ERRORE: server non pronto"; kill $(pgrep -x llama-server); exit 3; }
echo "server pronto $(date -Is)"
for r in 1 2; do
  python3 run_kb.py fts  --rep $r --notes xl/notes --tag xl | tail -1
  python3 run_kb.py fts+ --rep $r --notes xl/notes --summaries summaries-xl.json --tag xl | tail -1
done
kill $(pgrep -x llama-server); sleep 5
pgrep -x llama-server >/dev/null && echo "ATTENZIONE: server ancora attivo" || echo "server fermo $(date -Is)"
