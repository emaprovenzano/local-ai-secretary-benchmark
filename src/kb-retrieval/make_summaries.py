#!/usr/bin/env python3
"""Genera per ogni nota riassunto + domande chiave con il modello (server già acceso, Qwen3.6 no-think, temperatura 0.3).
Uso: make_summaries.py [--notes DIR] [--out summaries.json]   Salta le note già presenti nel file (riprende dopo interruzioni)."""
import os, sys, re, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_kb import post, strip_think, EXTRA
P = ("Leggi la nota e rispondi in italiano esattamente in questo formato, senza altro testo:\n"
     "RIASSUNTO: <una o due frasi che riportano i fatti chiave: nomi, numeri, date>\n"
     "DOMANDE: <tre domande a cui la nota risponde, separate da ' | '>\n\nNOTA:\n")
ap = argparse.ArgumentParser(); ap.add_argument("--notes", default=os.path.join(HERE, "notes")); ap.add_argument("--out", default=os.path.join(HERE, "summaries.json"))
a = ap.parse_args()
S = json.load(open(a.out)) if os.path.exists(a.out) else {}
files = sorted(f for f in os.listdir(a.notes) if f.endswith(".md"))
tok = 0
for i, f in enumerate(files, 1):
    if f in S:
        continue
    d, dt = post("http://127.0.0.1:8080", {"messages": [{"role": "user", "content": P + open(os.path.join(a.notes, f)).read()}],
                 "max_tokens": 400, "temperature": 0.3, "top_p": 0.8, "top_k": 20, "seed": 7, **EXTRA})
    t = strip_think(d["choices"][0]["message"]["content"])
    m = re.search(r"RIASSUNTO:\s*(.*?)\s*DOMANDE:\s*(.*)", t, re.S)
    S[f] = {"riassunto": m.group(1).strip() if m else t, "domande": m.group(2).strip() if m else "", "formato_ok": bool(m)}
    tok += d["usage"]["completion_tokens"]
    json.dump(S, open(a.out, "w"), ensure_ascii=False, indent=1)
    if i % 20 == 0:
        print(f"{i}/{len(files)} token generati {tok}", flush=True)
print(f"fatto: {len(S)} note, formato ok {sum(v['formato_ok'] for v in S.values())}, token generati {tok}")
