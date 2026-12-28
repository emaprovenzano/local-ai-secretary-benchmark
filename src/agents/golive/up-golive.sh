#!/bin/bash
# Starts the infrastructure of the pre-go-live evaluation: llama-server (Qwen3.6, ctx 65536, 1 slot, 2 GiB prompt cache), the no-think logging proxy (:8090) and the stub (:9000).
# Idempotent: starts only what is missing. Stop with: kill $(pgrep -x llama-server); kill <pids printed below>  (chain-golive.sh stops everything itself at the end).
cd ~/llm-eval-synth/golive || exit 1
export BIOS_UMA=${BIOS_UMA:-16G} BIOS_POWER=${BIOS_POWER:-balanced}
curl -sf http://127.0.0.1:8080/health >/dev/null || { setsid nohup ~/bench/serve.sh Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf 65536 --cache-ram 2048 > ~/hermes-n100/logs/server.out 2>&1 < /dev/null & }
curl -s -o /dev/null http://127.0.0.1:8090/v1/models || { BACKEND_URL=http://127.0.0.1:8080 LOG_DIR=$HOME/hermes-n100/logs INJECT='{"chat_template_kwargs":{"enable_thinking":false}}' setsid nohup python3 ~/hermes-bench/proxy.py 8090 > ~/hermes-n100/logs/proxy.out 2>&1 < /dev/null & }
curl -sf http://127.0.0.1:9000/__state >/dev/null || { setsid nohup python3 stub_golive.py > ~/hermes-n100/logs/golive-stub.out 2>&1 < /dev/null & }
for i in $(seq 90); do curl -sf http://127.0.0.1:8080/health >/dev/null && curl -sf http://127.0.0.1:9000/__state >/dev/null && break; sleep 2; done
curl -sf http://127.0.0.1:8080/health >/dev/null && echo "llama-server ok" || { echo "ERROR: llama-server not ready"; exit 2; }
curl -sf http://127.0.0.1:9000/__state >/dev/null && echo "stub ok" || { echo "ERROR: stub not ready"; exit 2; }
curl -s -o /dev/null http://127.0.0.1:8090/v1/models && echo "proxy ok" || { echo "ERROR: proxy not ready"; exit 2; }
