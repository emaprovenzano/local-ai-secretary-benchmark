#!/bin/bash
# 2.7b velocità v2 dei 4 candidati tool-calling — come v2-speed.sh (UMA16 balanced, c83f3058b, -r 5)
cd ~/llama.cpp
export BIOS_UMA=16G BIOS_POWER=balanced RADV_PERFTEST=nogttspill
R=~/bench/run.sh
P=~/bench/.progress.json; TOTAL=8; DONE=0
trap 'rm -f $P' EXIT
step() { printf '{"pid": %d, "label": "2.7b-v2", "done": %d, "total": %d, "current": "%s"}\n' $$ $DONE $TOTAL "$1" > $P; }
M="granite-4.2-8b-Q4_K_M LFM2.5-8B-A1B-Q4_K_M Llama-xLAM-2-8B-fc-r-Q4_K_M NousResearch_Hermes-4-14B-Q4_K_M"
for m in $M; do step "$m fa0,1"; $R v2-$m vk $m.gguf -fa 0,1; DONE=$((DONE+1)); done
for m in $M; do step "$m p12k"; $R v2-p12k-$m vk $m.gguf -fa 1 -p 12288 -n 0; DONE=$((DONE+1)); done
echo "FINE batch $(date -Is)"
