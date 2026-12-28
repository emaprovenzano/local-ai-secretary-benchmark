#!/usr/bin/env python3
"""Punteggi per tipo di compito (question_types.json) da tutti i results/<etichetta>.jsonl.
Non rigradua: usa il campo ok già salvato. Stampa la tabella, scrive results/summary_by_type.csv
e il riepilogo markdown (default ~/lab/RISULTATI.md, generato: non modificarlo a mano).
Uso: by_type.py [--md PATH]   (run_eval.py lo richiama a fine run)"""
import csv, glob, json, os, sys, time

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
types = {k: v for k, v in json.load(open(os.path.join(D, "question_types.json"), encoding="utf-8")).items() if not k.startswith("_")}
ids = [json.loads(l)["id"] for l in open(os.path.join(D, "questions.jsonl"), encoding="utf-8")]
tagged = [i for v in types.values() for i in v]
if sorted(tagged) != sorted(ids):
    sys.exit(f"question_types.json non copre esattamente le domande: mancanti {set(ids) - set(tagged)}, "
             f"extra/doppie {[i for i in tagged if tagged.count(i) > 1 or i not in ids]}")
order = [r[0] for r in csv.reader(open(os.path.join(D, "results", "summary.csv"), encoding="utf-8"))][1:]
MD = sys.argv[sys.argv.index("--md") + 1] if "--md" in sys.argv else os.path.expanduser("~/lab/RISULTATI.md")
summ = {r["label"]: r for r in csv.DictReader(open(os.path.join(D, "results", "summary.csv"), encoding="utf-8"))}
rows, fails = [], {}
for lab in order:
    p = os.path.join(D, "results", lab + ".jsonl")
    if not os.path.exists(p):
        continue
    ok = {}
    for l in open(p, encoding="utf-8"):
        r = json.loads(l)
        ok.setdefault(r["id"], []).append(r["ok"])
        if not r["ok"]:
            fails.setdefault(lab, []).append(r["id"] + (" (troncata)" if r.get("finish") == "length" else "")
                                             + (" (errore)" if r.get("error") else ""))
    row = {"label": lab}
    for t, qs in types.items():
        v = [x for q in qs for x in ok.get(q, [])]
        row[t] = f"{sum(v)}/{len(v)}"
    v = [x for t, qs in types.items() if t != "conteggio" for q in qs for x in ok.get(q, [])]
    row["senza_conteggio"] = f"{sum(v)}/{len(v)}"
    v = [x for xs in ok.values() for x in xs]
    row["totale"] = f"{sum(v)}/{len(v)}"
    rows.append(row)
cols = ["label"] + list(types) + ["senza_conteggio", "totale"]
w = max(len(r["label"]) for r in rows) if rows else 10
print(f"{'modello':{w}} " + " ".join(f"{c:>15}" for c in cols[1:]))
for r in rows:
    print(f"{r['label']:{w}} " + " ".join(f"{r[c]:>15}" for c in cols[1:]))
with open(os.path.join(D, "results", "summary_by_type.csv"), "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, cols)
    wr.writeheader()
    wr.writerows(rows)

def md_table(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, b)) + " |" for b in body])


sk = ["extract", "reason", "honesty", "tool"]
out = [f"# Risultati qualità (generato da `llm-eval-synth/scripts/by_type.py` il {time.strftime('%Y-%m-%d %H:%M')}; non modificare a mano)",
       "", "Note e decisioni: `PLAN.md` (stato per modello), `ARCHITETTURA.md` (considerazioni), "
       "`llm-eval-synth/results/PATTERN_CHANGES.md` (correzioni regex).", "",
       "## Per skill", "",
       md_table(["modello", "totale"] + sk + ["tempo", "troncate", "errori", "ctx"],
                [[l, f"{summ[l]['total']}/{summ[l]['n']}"] + [f"{summ[l][s + '_ok']}/{summ[l][s + '_n']}" for s in sk]
                 + [f"{int(summ[l]['seconds']) // 60} min", summ[l]["truncated"], summ[l]["errors"], summ[l]["n_ctx"]]
                 for l in order if l in summ]),
       "", "## Per tipo di compito", "",
       "lettura = recuperare un fatto scritto; conteggio = contare/max/elencare tutto su molte righe; "
       "collegamento = mettere in relazione fonti; onestà = il dato non c'è; tool = chiamate agli strumenti.", "",
       md_table(["modello"] + list(types) + ["senza conteggio", "totale"], [[r[c] for c in cols] for r in rows]),
       "", "## FAIL per modello", "",
       md_table(["modello", "FAIL"], [[l, ", ".join(fails.get(l, [])) or "-"] for l in order if l in summ]),
       "", "Domande per tipo: " + "; ".join(f"{t}: {' '.join(v)}" for t, v in types.items()), ""]
open(MD, "w", encoding="utf-8").write("\n".join(out))
print(f"scritto: results/summary_by_type.csv, {MD}")
