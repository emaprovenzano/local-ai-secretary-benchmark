#!/bin/bash
# uso: [BIOS_UMA=.. BIOS_POWER=..] [FORCE=1] serve.sh <file.gguf> [ctx=24576] [argomenti extra per llama-server]
# Avvia llama-server su iGPU (porta 8080, 1 slot), log a schermo e su ~/bench/serve-*.log, env file e riga nel manifest.
m=$1; ctx=${2:-24576}
[ -z "$m" ] && { echo "uso: serve.sh <file.gguf> [ctx] [extra...]"; exit 1; }
shift; [ $# -gt 0 ] && shift
# un solo server alla volta, nessun altro llama-* sulla iGPU (FORCE=1 per ignorare)
if [ -z "$FORCE" ] && pgrep -x 'llama-(server|bench|cli)' >/dev/null; then
  echo "ERRORE: processi llama attivi (FORCE=1 per ignorare):"; pgrep -a -x 'llama-(server|bench|cli)'; exit 2
fi
cd ~/llama.cpp || exit 1
export GGML_VK_VISIBLE_DEVICES=0
out=~/bench/serve-$(basename $m .gguf)-$(date +%m%d-%H%M%S)
cmd=(./build-vk/bin/llama-server -m ~/models/$m -ngl 99 -c $ctx -np 1 --jinja --host 127.0.0.1 --port 8080 "$@")
~/bench/envsnap.sh $out.env.txt vk $m   # env file + riassunto a schermo
echo "$(date -Is) | serve | $m | ctx=$ctx | $* | llama.cpp $(git log -1 --format=%h) | cmd=GGML_VK_VISIBLE_DEVICES=0 ${cmd[*]} | uma=${BIOS_UMA:-non-dichiarato} | power=${BIOS_POWER:-non-dichiarato} | env=$(basename $out).env.txt" >> ~/bench/manifest.log
"${cmd[@]}" 2>&1 | tee $out.log
