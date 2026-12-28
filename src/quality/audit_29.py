#!/usr/bin/env python3
"""Audit 2.9: seleziona i FAIL (tutti) e un campione stratificato di PASS dai 16 run ufficiali v2 e stampa i "pacchetti" da leggere.
Uso: audit_29.py select            -> scrive results/audit-2.9/sample.json (seed fisso)
     audit_29.py show <da> <a>     -> stampa gli item da..a-1 (domanda, riferimento, risposta, chiamate, esito del grader)
     audit_29.py report            -> legge results/audit-2.9/verdicts.json e calcola accordo + Wilson 95%"""
import glob, json, math, os, random, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
RES = os.path.join(ROOT, "results", "v2"); OUT = os.path.join(ROOT, "results", "audit-2.9")
SEED = 20261021; PER_SKILL = 25

def load_runs():
    runs = {}
    for f in sorted(glob.glob(os.path.join(RES, "*.r?.jsonl"))):
        d = {}
        for l in open(f):
            r = json.loads(l); d[r["uid"]] = r
        runs[os.path.basename(f)[:-6]] = d
    return runs

def load_q():
    q = {}
    for s in (1, 2, 3):
        for l in open(os.path.join(ROOT, "v2", f"s{s}", "questions.jsonl")):
            r = json.loads(l); q[r["uid"]] = r
    return q

def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def select():
    runs = load_runs(); q = load_q(); items = []
    for run, d in runs.items():
        for uid, r in d.items():
            if not r["ok"]: items.append({"run": run, "uid": uid, "grade": "FAIL", "skill": r["skill"]})
    rng = random.Random(SEED); fails = sorted(items, key=lambda x: (x["run"], x["uid"]))
    passes = collections.defaultdict(list)
    for run, d in sorted(runs.items()):
        for uid, r in sorted(d.items()):
            if r["ok"]: passes[r["skill"]].append({"run": run, "uid": uid, "grade": "PASS", "skill": r["skill"]})
    samp = []
    for sk in sorted(passes): samp += rng.sample(passes[sk], min(PER_SKILL, len(passes[sk])))
    allitems = samp + fails
    os.makedirs(OUT, exist_ok=True); json.dump(allitems, open(os.path.join(OUT, "sample.json"), "w"), indent=0)
    print(f"PASS campionati: {len(samp)} ({ {k: min(PER_SKILL, len(v)) for k, v in sorted(passes.items())} }), FAIL: {len(fails)}, seed {SEED}")

def show(a, b):
    items = json.load(open(os.path.join(OUT, "sample.json"))); runs = load_runs(); q = load_q()
    for i in range(a, min(b, len(items))):
        it = items[i]; r = runs[it["run"]][it["uid"]]; qq = q[it["uid"]]
        ans = (r.get("answer") or "").strip()
        calls = [(c.get("name"), c.get("arguments")) if isinstance(c, dict) else c for c in r.get("calls", [])]
        print(f"=== #{i} {it['run']} {it['uid']} [{qq['skill']}] grader={it['grade']}")
        print("D:", qq["question"][:300]); print("RIF:", qq.get("reference_answer") or ("[tool] atteso: " + json.dumps(qq["grading"], ensure_ascii=False)[:600]))
        print("R:", (ans[:900] + (" …[+%d]" % (len(ans) - 900) if len(ans) > 900 else "")) if ans else "(vuota)", "| finish:", r.get("finish"))
        if calls: print("CALL:", json.dumps(calls, ensure_ascii=False)[:500])
        if it["grade"] == "FAIL": print("MOTIVI:", "; ".join(r["detail"].get("motivi", []))[:300])

def report():
    items = json.load(open(os.path.join(OUT, "sample.json"))); v = json.load(open(os.path.join(OUT, "verdicts.json")))
    # verdicts: {"<idx>": "OK"|"NO"|"?"}: OK = il grader ha ragione, NO = il grader sbaglia, ? = dubbio
    cnt = collections.Counter(); per = collections.defaultdict(collections.Counter)
    for i, it in enumerate(items):
        x = v.get(str(i)); 
        if x is None: continue
        cnt[(it["grade"], x)] += 1; per[it["skill"]][(it["grade"], x)] += 1
    for g in ("PASS", "FAIL"):
        n = sum(cnt[(g, x)] for x in ("OK", "NO", "?")); no = cnt[(g, "NO")]; dub = cnt[(g, "?")]
        lo, hi = wilson(no, n)
        print(f"{g}: letti {n}, grader giusto {cnt[(g,'OK')]}, sbagliato {no}, dubbi {dub}; errori {no}/{n} = {100*no/max(n,1):.1f}% (Wilson 95% {100*lo:.1f}-{100*hi:.1f}%)")
    for sk, c in sorted(per.items()): print(" ", sk, dict(c))

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "select": select()
    elif c == "show": show(int(sys.argv[2]), int(sys.argv[3]))
    elif c == "report": report()
    else: print(__doc__)
