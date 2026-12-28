#!/usr/bin/env python3
"""Prova senza modello: la nota giusta compare tra i primi 5 risultati usando la domanda come query? (recupero hit@5)
Per grep non c'è ordinamento: si prova con il nome del servizio come testo (cosa farebbe un modello) e si conta se la nota è tra le righe restituite.
Uso: test_kb.py [--notes DIR] [--summaries FILE]"""
import os, re, sys, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kb_tools as K

ap = argparse.ArgumentParser(); ap.add_argument("--notes"); ap.add_argument("--summaries")
a = ap.parse_args()
H = K.HERE
F = json.load(open(os.path.join(H, "facts.json")))
Q = [json.loads(l) for l in open(os.path.join(H, "questions.jsonl"))]
S = json.load(open(a.summaries)) if a.summaries else None


def needed(q):
    """note da trovare al primo passo"""
    t = q["domanda"]
    for i in F["incidenti"]:
        if i["data"] in t:
            return [f"incidente-{i['n']:02d}.md"]
    for d in F["decisioni"]:
        if d["argomento"] in t:
            return [f"decisione-{d['n']:02d}.md"]
    if q["tipo"] == "assente":
        return []
    return [f"servizio-{q['servizio'].lower()}.md"]


modes = ["grep", "fts"] + (["fts+"] if S else [])
tot = {m: [0, 0] for m in modes}
for m in modes:
    kb = K.KB(m, a.notes, S)
    for q in Q:
        nd = needed(q)
        if not nd:
            continue
        if m == "grep":
            d = re.search(r"\d+ \w+ 2026", q["domanda"])
            if d:
                probe = d.group(0)
            elif q["tipo"] == "decisione":
                probe = next(x["argomento"] for x in F["decisioni"] if x["argomento"] in q["domanda"]).split()[-1]
            else:
                probe = q["servizio"]
            ok = all(n in kb.call("cerca_testo", {"testo": probe}) for n in nd)
        else:
            r = [n for n, _ in kb.search(q["domanda"])]
            ok = all(n in r for n in nd)
        tot[m][0] += ok; tot[m][1] += 1
        if not ok:
            print(f"  [{m}] manca {nd} per {q['id']} {q['domanda']}")
for m in modes:
    print(f"{m}: recupero {tot[m][0]}/{tot[m][1]}")
