#!/bin/bash
# uso: envsnap.sh <file.env.txt> <cpu|vk> [modello.gguf]
# Scrive lo stato dell'ambiente (per riproducibilità) su <file> e ne stampa un riassunto. Usato da run.sh e serve.sh.
f=$1; be=$2; model=$3
[ -z "$f" ] && { echo "uso: envsnap.sh <file> <cpu|vk> [modello.gguf]"; exit 1; }
d=$(ls -d /sys/class/drm/card*/device 2>/dev/null | while read x; do [ -r $x/mem_info_vram_total ] && { echo $x; break; }; done)
rd() { cat "$d/$1" 2>/dev/null || echo n/d; }
t=$(cat $d/hwmon/hwmon*/temp1_input 2>/dev/null | head -1); t=${t:-n/d}
gov=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo n/d)
c=$(git -C ~/llama.cpp log -1 --format='%h %ci'); dirty=$(git -C ~/llama.cpp status --porcelain | wc -l)
sha=$(awk -v m="$model" '$2==m || $2=="*" m {print $1; exit}' ~/bench/models.sha256 2>/dev/null); sha=${sha:-assente}
uma=${BIOS_UMA:-non-dichiarato}; pw=${BIOS_POWER:-non-dichiarato}
vram=$(rd mem_info_vram_total); gtt=$(rd mem_info_gtt_total); vu=$(rd mem_info_vram_used); gu=$(rd mem_info_gtt_used)
{
  date -Is; uname -r; grep -m1 'model name' /proc/cpuinfo; free -h
  echo "vram_total=$vram gtt_total=$gtt vram_used=$vu gtt_used=$gu"
  echo "gpu_temp_mC=$t"; echo "cpu_governor=$gov"
  [ "$be" = vk ] && vulkaninfo --summary 2>/dev/null | grep -E 'deviceName|driverInfo|apiVersion'
  echo "llama.cpp $c (file modificati: $dirty)"
  echo "RADV_PERFTEST=${RADV_PERFTEST:-} GGML_VK_VISIBLE_DEVICES=${GGML_VK_VISIBLE_DEVICES:-}"
  echo "BIOS_UMA=$uma BIOS_POWER=$pw"
  echo "model=$model sha256=$sha"
} > "$f"
echo "env: $(basename $f) | $(uname -r) | gov=$gov temp=${t}mC | uma=$uma power=$pw"
echo "env: vram_total=$vram gtt_total=$gtt vram_used=$vu gtt_used=$gu"
echo "env: llama.cpp $c (mod=$dirty) | sha256=${sha:0:16}"
