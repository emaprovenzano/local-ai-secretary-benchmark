#!/bin/bash
# uso: [BIOS_UMA=.. BIOS_POWER=..] [FORCE=1] [RADV_PERFTEST=...] run.sh <etichetta> <cpu|vk> <file.gguf> [argomenti di llama-bench]
label=$1; be=$2; model=$3; shift 3
# un altro processo llama-* sulla iGPU falsa le misure (FORCE=1 per ignorare)
if [ -z "$FORCE" ] && pgrep -x 'llama-(server|bench|cli)' >/dev/null; then
  echo "ERRORE: processi llama attivi (FORCE=1 per ignorare):"; pgrep -a -x 'llama-(server|bench|cli)'; exit 2
fi
cd ~/llama.cpp || exit 1
out=~/bench/$label-$be-$(date +%m%d-%H%M%S)
if [ "$be" = vk ]; then
  bin=./build-vk/bin/llama-bench; base="-ngl 99"; export GGML_VK_VISIBLE_DEVICES=0
else
  bin=./build-cpu/bin/llama-bench; base="-t 10"
fi
~/bench/envsnap.sh $out.env.txt $be $model   # env file + riassunto a schermo
$bin -m ~/models/$model $base "$@" -o json > $out.json 2> $out.log
rc=$?
echo "$(date -Is) | rc=$rc | $label | $be | RADV_PERFTEST=${RADV_PERFTEST:-} | $bin -m $model $base $* | llama.cpp $(git log -1 --format=%h) | $(basename $out) | uma=${BIOS_UMA:-non-dichiarato} | power=${BIOS_POWER:-non-dichiarato} | env=$(basename $out).env.txt" >> ~/bench/manifest.log
if [ $rc -ne 0 ]; then
  echo "FALLITO ($label $be, codice $rc). Ultime righe del log:"; tail -8 $out.log
  mv $out.json $out.json.incompleto; exit 1
fi
python3 ~/bench/show.py $out.json | tee $out.txt
