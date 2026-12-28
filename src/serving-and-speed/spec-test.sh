#!/bin/bash
# uso: spec-test.sh <etichetta> <modello.gguf> [argomenti extra di llama-server]
label=$1; model=$2; shift 2
cd ~/llama.cpp || exit 1
out=~/bench/$label-$(date +%m%d-%H%M%S)
GGML_VK_VISIBLE_DEVICES=0 ./build-vk/bin/llama-server -m ~/models/$model -ngl 99 -fa on -c 8192 -np 1 -fit off -cram 1024 --host 127.0.0.1 --port 8080 "$@" > $out.server.log 2>&1 &
pid=$!
for i in $(seq 1 120); do
  curl -s http://127.0.0.1:8080/health | grep -q '"ok"' && break
  kill -0 $pid 2>/dev/null || { echo "SERVER MORTO"; tail -15 $out.server.log; exit 1; }
  sleep 2
done
python3 ~/bench/spec_client.py 4 $out.json | tee $out.txt
kill $pid; wait $pid 2>/dev/null
echo "$(date -Is) | $label | $model | llama-server $* | $(git log -1 --format=%h) | $(basename $out)" >> ~/bench/manifest.log
