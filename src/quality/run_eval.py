#!/usr/bin/env python3
"""Runner: manda le domande a un server OpenAI-compatibile (llama-server --jinja) e applica grade.py.
Solo libreria standard. Stampa tutto a schermo.

Uso: run_eval.py <etichetta> [--url http://127.0.0.1:8080] [--only L01,P05] [--merge] [--max-tokens 2048] [--reps 1]
Tool task: ciclo multi-turno (max --tool-turns): ogni tool_call riceve un risultato simulato deterministico
(tool_result(), dati presi da project/),
le chiamate di tutti i turni vengono gradate insieme.
--merge (con --only): sostituisce solo quelle domande nei risultati esistenti dell'etichetta e ricalcola i totali.
--regrade: niente server; rigradua <etichetta>.jsonl con questions.jsonl/grade.py attuali e riscrive csv/meta/summary.
--dry-run (solo con --regrade): stampa le righe che cambierebbero e i totali prima/dopo; non scrive nulla, non lancia by_type.py.
Output in <dir>/results/: <etichetta>.jsonl (risposte complete) e <etichetta>.csv (riga per domanda);
scrive results/summary.csv: una riga per etichetta (punteggi per skill)."""
import argparse, csv, hashlib, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from grade import grade

ap = argparse.ArgumentParser()
ap.add_argument("label")
ap.add_argument("--url", default="http://127.0.0.1:8080")
ap.add_argument("--only", default="")
ap.add_argument("--max-tokens", type=int, default=2048)
ap.add_argument("--reps", type=int, default=1)
ap.add_argument("--tool-turns", type=int, default=4)
ap.add_argument("--merge", action="store_true")
ap.add_argument("--regrade", action="store_true")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
if a.dry_run and not a.regrade:
    ap.error("--dry-run è valido solo con --regrade")

rd = lambda p: open(os.path.join(D, p), encoding="utf-8").read()
system = rd("system_prompt.txt").strip()
tools = json.loads(rd("tools.json"))
qs = [json.loads(l) for l in open(os.path.join(D, "questions.jsonl"), encoding="utf-8")]
if a.only:
    keep = set(a.only.split(","))
    qs = [q for q in qs if q["id"] in keep]
os.makedirs(os.path.join(D, "results"), exist_ok=True)


def post(payload):
    req = urllib.request.Request(a.url + "/v1/chat/completions", json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=3600) as r:
        d = json.load(r)
    return d, time.time() - t0


def http_err(e):
    """Testo completo dell'errore: per HTTPError include il corpo della risposta del server."""
    if isinstance(e, urllib.error.HTTPError):
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return f"HTTP {e.code}: {body[:2000]}"
    return f"{type(e).__name__}: {e}"


base = os.path.join(D, "results", a.label)
try:
    if a.regrade:
        props = json.load(open(base + ".meta.json", encoding="utf-8"))["server"]
        props["default_generation_settings"] = {"n_ctx": props["n_ctx"]}
    else:
        with urllib.request.urlopen(a.url + "/props", timeout=30) as r:
            props = json.load(r)
except Exception as e:
    sys.exit(f"server non raggiungibile su {a.url} (o meta mancante per --regrade): {http_err(e)}")
n_ctx = (props.get("default_generation_settings") or {}).get("n_ctx")
sha = lambda p: hashlib.sha256(open(os.path.join(D, p), "rb").read()).hexdigest()[:16]
meta = {"label": a.label, "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "args": vars(a), "n_questions": len(qs),
        "server": {"n_ctx": n_ctx, "model_path": props.get("model_path"), "build_info": props.get("build_info"),
                   "total_slots": props.get("total_slots")},
        "sha256_16": {f: sha(f) for f in ["questions.jsonl", "scripts/grade.py", "system_prompt.txt", "tools.json"]}}
print(f"server: {meta['server']['model_path']}  n_ctx={n_ctx}  build={meta['server']['build_info']}")


def build(q):
    ctx = ""
    for f in q["context_files"]:
        ctx += f"=== {f} ===\n{rd(f)}\n"
    user = (ctx + "\n" if ctx else "") + q["question"]
    p = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
         "temperature": 0, "max_tokens": a.max_tokens}
    if q["kind"] == "tool":
        p["tools"] = tools
    return p


TOOL_RESULT = "simulato v2: dati da project/ (next_steps.md, decision_log.md, git_log.txt)"


def _sections(text, rx):
    """Divide un markdown in {titolo: [righe]} sulle intestazioni che matchano rx."""
    out, cur = {}, None
    for line in text.splitlines():
        h = re.match(rx, line)
        if h:
            cur = h.group(1).strip()
            out[cur] = []
        elif cur and line.strip():
            out[cur].append(line.strip())
    return out


def tool_result(name, args):
    """Risultato simulato deterministico e coerente con i file del progetto."""
    if name == "pm_list_tasks":
        sec = {k.lower(): v for k, v in _sections(rd("project/next_steps.md"), r"^## (.+)").items()}
        st = args.get("status")
        tasks = [{"id": l[2:].split()[0], "title": l[2:].split(" ", 1)[1]} for l in sec.get(st, [])]
        return {"status": st, "tasks": tasks}
    if name == "pm_move_task":
        return {"ok": True, "task_id": args.get("task_id"), "status": args.get("status")}
    if name == "q_search":
        words = [w for w in re.findall(r"\w+", str(args.get("query", "")).lower()) if len(w) > 2]
        hits = [{"title": t, "text": " ".join(b)} for t, b in _sections(rd("project/decision_log.md"), r"^## (.+)").items()
                if any(w in (t + " " + " ".join(b)).lower() for w in words)]
        return {"results": hits[:int(args.get("k") or 3)]}
    if name == "notify_send":
        return {"ok": True, "sent": True, "severity": args.get("severity")}
    if name == "reminder_create":
        return {"ok": True, "id": "R-1", "when": args.get("when")}
    if name == "git_log":
        lines = [l for l in rd("project/git_log.txt").splitlines() if l.strip()]
        if args.get("since"):
            lines = [l for l in lines if len(l.split()) > 1 and l.split()[1] >= str(args["since"])[:10]]
        return {"commits": lines[:int(args.get("limit") or 20)]}
    return {"error": f"tool sconosciuto: {name}"}


def run_q(q):
    """Esegue una domanda; per le tool task continua finché il modello smette di chiamare tool."""
    p = build(q)
    turns, calls, dt = [], [], 0.0
    for t in range(a.tool_turns if q["kind"] == "tool" else 1):
        d, x = post(p)
        dt += x
        turns.append(d)
        m = d["choices"][0]["message"]
        tcs = m.get("tool_calls") or []
        for tc in tcs:
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except Exception:
                args = {"_invalid_json": tc["function"]["arguments"]}
            calls.append({"name": tc["function"]["name"], "arguments": args, "turn": t})
        if not tcs:
            break
        p["messages"].append({"role": "assistant", "content": m.get("content") or "", "tool_calls": tcs})
        for i, tc in enumerate(tcs):
            p["messages"].append({"role": "tool", "tool_call_id": tc.get("id") or f"call_{t}_{i}",
                                  "content": json.dumps(tool_result(tc["function"]["name"], calls[len(calls) - len(tcs) + i]["arguments"]),
                                                        ensure_ascii=False)})
    return turns, calls, dt


strip = lambda s: re.sub(r"<think>.*?</think>", "", s or "", flags=re.S).strip()
rows, full = [], []
PROG = os.path.join(D, "results", ".progress.json")  # letto dalla status line (~/bench/eval_status.py); rimosso a fine run
t_start = time.time()


def progress(cur):
    if a.regrade:
        return
    done = len(rows)
    tmp = PROG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"label": a.label, "done": done, "total": len(qs) * a.reps, "current": cur,
                   "ok": sum(r["ok"] for r in rows), "start": t_start, "now": time.time(),
                   "max_tokens": a.max_tokens, "only": a.only, "pid": os.getpid()}, f)
    os.replace(tmp, PROG)


print(f"{'id':4} {'skill':8} {'esito':5} {'s':>6} {'tok_in':>6} {'tok_out':>7} {'pp t/s':>7} {'tg t/s':>7}  risposta")
for q in ([] if a.regrade else qs):
    for rep in range(a.reps):
        progress(q["id"])
        try:
            turns, calls, dt = run_q(q)
        except Exception as e:
            err = http_err(e)
            print(f"{q['id']:4} {q['skill']:8} ERRORE {err[:200]}")
            rows.append({"id": q["id"], "kind": q["kind"], "skill": q["skill"], "rep": rep, "ok": 0, "seconds": 0,
                         "finish": "", "error": err})
            full.append({**rows[-1], "answer": "", "calls": [], "detail": {}})
            sys.stdout.flush()
            continue
        d = turns[-1]
        m = d["choices"][0]["message"]
        raw = m.get("content") or ""
        text = strip(" ".join(strip(x["choices"][0]["message"].get("content")) for x in turns))
        ok, det = grade(q, answer=text, calls=[{k: c[k] for k in ("name", "arguments")} for c in calls],
                        finish=d["choices"][0].get("finish_reason"))
        tm = d.get("timings", {})
        u = {k: sum(x.get("usage", {}).get(k, 0) for x in turns) for k in ("prompt_tokens", "completion_tokens")}
        shown = (json.dumps(calls, ensure_ascii=False) if calls else text).replace("\n", " ")[:90]
        print(f"{q['id']:4} {q['skill']:8} {'OK' if ok else 'FAIL':5} {dt:6.1f} {u.get('prompt_tokens', 0):6} "
              f"{u.get('completion_tokens', 0):7} {tm.get('prompt_per_second', 0):7.1f} {tm.get('predicted_per_second', 0):7.1f}  {shown}")
        rows.append({"id": q["id"], "kind": q["kind"], "skill": q["skill"], "rep": rep, "ok": int(ok), "seconds": round(dt, 1),
                     "tok_in": u.get("prompt_tokens", 0), "tok_out": u.get("completion_tokens", 0),
                     "pp_tps": round(tm.get("prompt_per_second", 0), 1), "tg_tps": round(tm.get("predicted_per_second", 0), 1),
                     "finish": d["choices"][0].get("finish_reason"), "turns": len(turns), "error": ""})
        full.append({**rows[-1], "answer": text, "calls": calls, "detail": det, "raw_content": raw,
                     "reasoning_content": m.get("reasoning_content") or "", "raw_turns": [x["choices"][0]["message"] for x in turns],
                     "usage_turns": [x.get("usage", {}) for x in turns], "timings_turns": [x.get("timings", {}) for x in turns],
                     "model": d.get("model")})
        sys.stdout.flush()

to_row = lambda r: {k: v for k, v in r.items()
                    if k not in ("answer", "calls", "detail") and not k.startswith(("raw_", "usage", "timings", "reasoning", "model"))}
if a.regrade:
    byq = {q["id"]: q for q in qs}
    full = [json.loads(l) for l in open(base + ".jsonl", encoding="utf-8")]
    old_tot, changed = sum(r["ok"] for r in full), []
    for r in full:
        if r.get("error"):
            continue
        ok, det = grade(byq[r["id"]], answer=r["answer"], calls=[{k: c[k] for k in ("name", "arguments")} for c in r["calls"]],
                        finish=r.get("finish"))
        if int(ok) != r["ok"]:
            why = "; ".join(det.get("motivi", [])) or "-"
            print(f"rigradua {r['id']}{'#' + str(r['rep']) if r.get('rep') else ''}: {r['ok']} -> {int(ok)}, {why}")
            changed.append(r)
        r["ok"], r["detail"] = int(ok), det
    if a.dry_run:  # niente scritture: solo il confronto prima/dopo
        print(f"\n[dry-run] {a.label}: {old_tot} -> {sum(r['ok'] for r in full)} su {len(full)} "
              f"({len(changed)} righe cambiate); nessun file scritto")
        sys.exit(0)
    rows = [to_row(r) for r in full]
elif a.merge:
    if not a.only or not os.path.exists(base + ".jsonl"):
        sys.exit("--merge richiede --only e un .jsonl esistente per l'etichetta")
    old = [json.loads(l) for l in open(base + ".jsonl", encoding="utf-8")]
    redo = {(r["id"], r["rep"]) for r in full}
    byid = {(r["id"], r["rep"]): r for r in full}
    full = [byid.pop((r["id"], r["rep"])) if (r["id"], r["rep"]) in redo else r for r in old] + list(byid.values())
    rows = [to_row(r) for r in full]
    print(f"merge: sostituite {len(redo)} righe in {a.label}.jsonl, totali ricalcolati su {len(rows)} righe")
with open(base + ".jsonl", "w", encoding="utf-8") as f:
    for r in full:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
cols = ["id", "kind", "skill", "rep", "ok", "seconds", "tok_in", "tok_out", "pp_tps", "tg_tps", "finish", "turns", "error"]
with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, cols, extrasaction="ignore")
    wr.writeheader()
    wr.writerows(rows)

ok_rows = rows  # tutte le righe: un errore conta come FAIL nel denominatore
n_err = sum(1 for r in rows if r.get("error"))
skills = ["extract", "reason", "honesty", "tool"]
agg = {s: [r["ok"] for r in ok_rows if r["skill"] == s] for s in skills}
tot = [r["ok"] for r in ok_rows]
secs = sum(r.get("seconds") or 0 for r in ok_rows)
print("\n" + "-" * 60)
for s in skills:
    if agg[s]:
        print(f"{s:8} {sum(agg[s])}/{len(agg[s])}")
print(f"{'TOTALE':8} {sum(tot)}/{len(tot)}   tempo totale {secs:.0f}s   troncate (finish=length): "
      f"{sum(1 for r in ok_rows if r['finish'] == 'length')}   errori: {n_err}")
if n_err:
    print(f"ATTENZIONE: {n_err} richieste in errore (contate come FAIL). Run NON confrontabile, vedi colonna error.")
meta.update({"merge": a.merge, "regrade": a.regrade, "tool_result": TOOL_RESULT, "end": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "total_ok": sum(tot), "n": len(tot), "errors": n_err,
             "by_skill": {s: [sum(agg[s]), len(agg[s])] for s in skills}, "seconds": round(secs)})
if (a.merge or a.regrade) and os.path.exists(base + ".meta.json"):
    old_meta = json.load(open(base + ".meta.json", encoding="utf-8"))
    hist = old_meta.get("history", []) + [{k: meta.get(k) for k in ("start", "args", "sha256_16", "tool_result", "total_ok", "by_skill")}]
    meta = {**old_meta, "history": hist, "last_merge": meta}
    meta.update({k: meta["last_merge"][k] for k in ("total_ok", "n", "errors", "by_skill", "seconds")})
with open(base + ".meta.json", "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=1)
# summary.csv: una riga per etichetta (un nuovo run della stessa etichetta sostituisce la vecchia)
sp = os.path.join(D, "results", "summary.csv")
prev = [r for r in csv.reader(open(sp, encoding="utf-8"))][1:] if os.path.exists(sp) else []
prev = [r for r in prev if r and r[0] != a.label]
with open(sp, "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f)
    wr.writerow(["label", "total", "n"] + [f"{s}_ok" for s in skills] + [f"{s}_n" for s in skills] + ["seconds", "truncated", "errors", "n_ctx", "date"])
    wr.writerows(prev)
    wr.writerow([a.label, sum(tot), len(tot)] + [sum(agg[s]) for s in skills] + [len(agg[s]) for s in skills]
                + [round(secs), sum(1 for r in ok_rows if r["finish"] == "length"), n_err, n_ctx, meta["start"][:10]])
if os.path.exists(PROG):
    os.remove(PROG)
print(f"scritto: results/{a.label}.csv, .jsonl, .meta.json, summary.csv")
sys.stdout.flush()
import subprocess  # tabelle per tipo + ~/lab/RISULTATI.md sempre allineate a summary.csv
subprocess.run([sys.executable, os.path.join(HERE, "by_type.py")], check=False)
