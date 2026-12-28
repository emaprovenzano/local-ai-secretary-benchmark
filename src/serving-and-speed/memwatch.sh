#!/bin/bash
# uso: memwatch.sh <etichetta> [intervallo_s=5]
# Campiona la memoria mentre gira llama-server: VRAM e GTT della iGPU (sysfs), RSS di llama-server, RAM anonima del CT (cgroup).
# Scrive ~/bench/memwatch-<etichetta>-<data>.csv; esce quando llama-server, dopo essere comparso, non c'è più. A schermo: una riga al minuto + picchi finali.
lab=$1; dt=${2:-5}
[ -z "$lab" ] && { echo "uso: memwatch.sh <etichetta> [intervallo_s]"; exit 1; }
dev=/sys/class/drm/card0/device
out=~/bench/memwatch-$lab-$(date +%m%d-%H%M%S).csv
echo "ts,vram_mib,gtt_mib,llama_rss_mib,ct_anon_mib" > $out
echo "memwatch $lab -> $out (ogni ${dt}s)"
seen=0; n=0
while :; do
  pid=$(pgrep -x llama-server | head -1)
  if [ -z "$pid" ]; then [ $seen = 1 ] && break; sleep $dt; continue; fi
  seen=1
  v=$(( $(cat $dev/mem_info_vram_used) >> 20 )); g=$(( $(cat $dev/mem_info_gtt_used) >> 20 ))
  r=$(( $(ps -o rss= -p $pid 2>/dev/null || echo 0) >> 10 ))
  a=$(( $(awk '$1=="anon"{print $2}' /sys/fs/cgroup/memory.stat) >> 20 ))
  echo "$(date +%H:%M:%S),$v,$g,$r,$a" >> $out
  n=$((n+1)); [ $((n % (60/dt))) = 0 ] && echo "$(date +%H:%M:%S) VRAM ${v} MiB  GTT ${g} MiB  llama RSS ${r} MiB  CT anon ${a} MiB"
  sleep $dt
done
echo "fine $lab: $n campioni; picchi:"
awk -F, 'NR>1{for(i=2;i<=5;i++) if($i>m[i]) m[i]=$i} END{printf "  VRAM %d MiB, GTT %d MiB, VRAM+GTT %d MiB, llama RSS %d MiB, CT anon %d MiB\n", m[2], m[3], m[2]+m[3], m[4], m[5]}' $out
