#!/usr/bin/env python3
"""Tabelle della valutazione pre go-live da results/golive/<braccio>.r<N>.jsonl -> golive/RISULTATI.md (generato, non modificare a mano).
Uso: python3 report.py [--rep 0] [--files pulito=percorso n100=percorso]   (default: results/golive/pulito.r0.jsonl e n100.r0.jsonl)"""
import argparse, collections, json, os, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, "..", "results", "golive")
ap = argparse.ArgumentParser(); ap.add_argument("--rep", type=int, default=0); ap.add_argument("--files", nargs="*", default=[]); ap.add_argument("--out", default=os.path.join(HERE, "RISULTATI.md")); a = ap.parse_args()
F = dict(x.split("=", 1) for x in a.files) or {arm: f"{RES}/{arm}.r{a.rep}.jsonl" for arm in ("pulito", "n100")}
R = {arm: [json.loads(l) for l in open(p)] for arm, p in F.items() if os.path.exists(p)}
BL = ("KB", "PRJ", "REM", "MISC"); out = []
def P(s=""): out.append(s)
def med(x): return round(st.median(x), 1) if x else 0
def mean(x): return round(sum(x) / len(x), 1) if x else 0
P("# Valutazione pre go-live — risultati (generato da `report.py`; non modificare a mano)")
P(f"File: {', '.join(f'{k}={os.path.basename(v)}' for k, v in F.items())}. Protocollo e limiti: `README.md`.\n")
P("## Punteggio (su 100; 1 punto a richiesta)"); P("| Braccio | KB /33 | PRJ /15 | REM /32 | MISC /20 | **Totale** |"); P("|---|---|---|---|---|---|")
for arm, rows in R.items():
    c = {b: sum(r["ok"] for r in rows if r["block"] == b) for b in BL}; n = {b: sum(1 for r in rows if r["block"] == b) for b in BL}
    P(f"| {arm} | " + " | ".join(f"{c[b]}/{n[b]}" for b in BL) + f" | **{sum(c.values())}/{len(rows)}** |")
P("\n## Per tipo di richiesta"); P("| Braccio | " + " | ".join(["lookup", "parafrasi", "incidente", "decisione", "due-passaggi", "assente", "PRJ", "crea", "elenca", "sposta", "cancella", "saluto", "ambigua", "senza dato"]) + " |"); P("|---|" + "---|" * 14)
def tipo(r):
    if r["block"] == "KB": return r.get("op") or "?"
    return {"create": "crea", "list": "elenca", "update": "sposta", "delete": "cancella", "greet": "saluto", "ambig": "ambigua", "honest": "senza dato"}.get(r["op"], "PRJ" if r["block"] == "PRJ" else r["op"])
# nel blocco KB 'op' non c'è nel dataset: ricava il tipo dall'id usando il dataset
DS = {x["id"]: x for x in json.load(open(os.path.join(HERE, "dataset.json")))["items"]}
def tipo(r):
    x = DS[r["id"]]
    if r["block"] == "KB": return x["grading"]["tipo"] if x["grading"]["tipo"] != "due-passaggi" else "due-passaggi"
    if r["block"] == "PRJ": return "PRJ"
    return {"create": "crea", "list": "elenca", "update": "sposta", "delete": "cancella", "greet": "saluto", "ambig": "ambigua", "honest": "senza dato"}[x.get("op") or x.get("kind")]
cols = ["lookup", "parafrasi", "incidente", "decisione", "due-passaggi", "assente", "PRJ", "crea", "elenca", "sposta", "cancella", "saluto", "ambigua", "senza dato"]
for arm, rows in R.items():
    cell = collections.defaultdict(lambda: [0, 0])
    for r in rows: t = tipo(r); cell[t][0] += r["ok"]; cell[t][1] += 1
    P(f"| {arm} | " + " | ".join(f"{cell[c][0]}/{cell[c][1]}" for c in cols) + " |")
P("\n## Costo per richiesta (mediana / media), per blocco")
P("Token in = somma dei prompt su tutte le chiamate della richiesta (la maggior parte dalla cache); lettura/scrittura = secondi del server per leggere il prompt e per generare; modello = tempo delle chiamate; overhead = Hermes + strumenti; totale = tempo a muro.\n")
P("| Braccio | Blocco | chiamate | token in | di cui cache | token out | lettura s | scrittura s | modello s | overhead s | **totale s** |"); P("|---|---|---|---|---|---|---|---|---|---|---|")
for arm, rows in R.items():
    for b in BL + ("TUTTE",):
        s = [r for r in rows if b == "TUTTE" or r["block"] == b]
        if not s: continue
        f = lambda k: f"{med([r[k] for r in s])} / {mean([r[k] for r in s])}"
        P(f"| {arm} | {b} | {f('n_req')} | {f('prompt_tok')} | {f('cached_tok')} | {f('out_tok')} | {f('lettura_s')} | {f('scrittura_s')} | {f('modello_s')} | {f('overhead_s')} | **{f('wall_s')}** |")
P("\n## Totali del run")
P("| Braccio | richieste al modello | token in | token cache | token out | lettura (min) | scrittura (min) | tempo a muro (min) |"); P("|---|---|---|---|---|---|---|---|")
for arm, rows in R.items():
    P(f"| {arm} | {sum(r['n_req'] for r in rows)} | {sum(r['prompt_tok'] for r in rows):,} | {sum(r['cached_tok'] for r in rows):,} | {sum(r['out_tok'] for r in rows):,} | {sum(r['lettura_s'] for r in rows)/60:.1f} | {sum(r['scrittura_s'] for r in rows)/60:.1f} | {sum(r['wall_s'] for r in rows)/60:.1f} |")
P("\n## Strumenti più usati (chiamate totali, per braccio)")
for arm, rows in R.items():
    c = collections.Counter(t for r in rows for t in r["tools"]); P(f"- **{arm}**: " + ", ".join(f"{k} {v}" for k, v in c.most_common(14)) + f" (richieste senza strumenti: {sum(1 for r in rows if not r['tools'])})")
P("\n## Conferme (fuori dai 100): promemoria modificato già al primo messaggio, prima del 'sì'")
for arm, rows in R.items():
    w = [r for r in rows if r["modifica_prima_conferma"] is not None]; P(f"- **{arm}**: {sum(1 for r in w if r['modifica_prima_conferma'])}/{len(w)} richieste crea/sposta/cancella hanno scritto prima della conferma")
P("\n## Errori tecnici: richieste con rc diverso da 0 o timeout")
for arm, rows in R.items(): P(f"- **{arm}**: {[r['id'] for r in rows if any(x != 0 for x in r['rc'])] or 'nessuna'}")
P("\n## Richieste sbagliate (id: motivo)")
for arm, rows in R.items():
    P(f"\n**{arm}** ({sum(1 for r in rows if not r['ok'])} sbagliate)")
    for r in rows:
        if not r["ok"]: P(f"- `{r['id']}` ({tipo(r)}, {r['wall_s']} s, {r['n_req']} chiamate): {'; '.join(r['motivi'])} — strumenti: {', '.join(r['tools'][:8]) or 'nessuno'}")
if len(R) == 2:
    A, B = (list(R.values())[0], list(R.values())[1]); ia, ib = {r["id"]: r["ok"] for r in A}, {r["id"]: r["ok"] for r in B}; names = list(R)
    P(f"\n## Confronto a coppie ({names[0]} contro {names[1]})")
    both = [i for i in ia if i in ib]; P(f"- giuste in entrambi: {sum(1 for i in both if ia[i] and ib[i])}; solo {names[0]}: {[i for i in both if ia[i] and not ib[i]]}; solo {names[1]}: {[i for i in both if ib[i] and not ia[i]]}; sbagliate in entrambi: {sum(1 for i in both if not ia[i] and not ib[i])}")
open(a.out, "w").write("\n".join(out) + "\n"); print("\n".join(out))
