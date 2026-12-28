#!/bin/bash
# 2.7 velocità v2 — UMA16 balanced, llama.cpp c83f3058b, -r 5 (default)
cd ~/llama.cpp
export BIOS_UMA=16G BIOS_POWER=balanced RADV_PERFTEST=nogttspill
R=~/bench/run.sh
# avanzamento per la status line (rimosso a fine batch)
P=~/bench/.progress.json; TOTAL=23; DONE=0
trap 'rm -f $P' EXIT
step() { printf '{"pid": %d, "label": "2.7-v2", "done": %d, "total": %d, "current": "%s"}\n' $$ $DONE $TOTAL "$1" > $P; }
# A) tutti i modelli: pp512/tg128, fa 0 e 1
for m in Devstral-Small-2-24B-Instruct-2512-Q4_K_M MiniCPM5-2B-Q4_K_M Qwen3-30B-A3B-Instruct-2507-Q4_K_S \
         Qwen3.5-9B-Q4_K_M Qwen3.6-35B-A3B-UD-Q3_K_XL Qwen3.8-27B-GSQ-RCO-IQ3_S Qwen3.8-27B-UD-Q3_K_XL \
         Qwen3.8-27B-UD-Q4_K_M Spark-X2.5-1.7B-Q4_K_M Spark-X2.5-4B-Q4_K_M gemma-4-12B-it-qat-UD-Q4_K_XL \
         gemma-4-26B-A4B-it-UD-Q4_K_M gemma-4-31B-it-Q4_K_S gpt-oss-20b-MXFP4; do
  step "$m fa0,1"; $R v2-$m vk $m.gguf -fa 0,1; DONE=$((DONE+1))
done
# B) candidati qualità: prompt lungo come i log reali (12288 token), fa1, solo pp
for m in MiniCPM5-2B-Q4_K_M Spark-X2.5-1.7B-Q4_K_M Spark-X2.5-4B-Q4_K_M Qwen3.5-9B-Q4_K_M \
         gemma-4-12B-it-qat-UD-Q4_K_XL Qwen3-30B-A3B-Instruct-2507-Q4_K_S Qwen3.6-35B-A3B-UD-Q3_K_XL \
         gemma-4-26B-A4B-it-UD-Q4_K_M gpt-oss-20b-MXFP4; do
  step "$m p12k"; $R v2-p12k-$m vk $m.gguf -fa 1 -p 12288 -n 0; DONE=$((DONE+1))
done
echo "FINE batch $(date -Is)"
