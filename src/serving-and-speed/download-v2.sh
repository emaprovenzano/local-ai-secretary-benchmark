#!/bin/bash
# Scarica i candidati tool-calling (2026-10-14), verifica sha256 contro Hugging Face, aggiunge a models.sha256
cd ~/models
while read repo file; do
  echo "== $(date -Is) $repo/$file"
  [ -f "$file" ] && { echo "già presente, salto"; continue; }
  exp=$(curl -sS -m 30 "https://huggingface.co/api/models/$repo/tree/main" | python3 -I -c "import json,sys; print(next(f['lfs']['oid'] for f in json.load(sys.stdin) if f['path']=='$file'))")
  curl -fL --retry 5 -C - -o "$file.part" "https://huggingface.co/$repo/resolve/main/$file" || { echo "ERRORE download $file"; continue; }
  got=$(sha256sum "$file.part" | cut -d' ' -f1)
  if [ "$got" = "$exp" ]; then mv "$file.part" "$file"; echo "$got  $file" | tee -a ~/bench/models.sha256; echo "OK sha256"
  else echo "ERRORE sha256 $file: atteso $exp, ottenuto $got (lascio $file.part)"; fi
done <<'LIST'
ibm-granite/granite-4.2-8b-GGUF granite-4.2-8b-Q4_K_M.gguf
LiquidAI/LFM2.5-8B-A1B-GGUF LFM2.5-8B-A1B-Q4_K_M.gguf
Salesforce/Llama-xLAM-2-8b-fc-r-gguf Llama-xLAM-2-8B-fc-r-Q4_K_M.gguf
bartowski/NousResearch_Hermes-4-14B-GGUF NousResearch_Hermes-4-14B-Q4_K_M.gguf
LIST
echo "FINE download $(date -Is)"
