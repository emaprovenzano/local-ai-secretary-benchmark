#!/usr/bin/env python3
"""Valutazione pre go-live: Hermes 0.22.2 + Qwen3.6 no-think (llama-server :8080 via proxy no-think :8090). Due bracci:
  pulito : profilo Hermes 'pulito' (config di serie, nessun plugin, nessun orchestratore); KB e progetti = file nella cartella di lavoro
  n100   : profilo Hermes 'n100' (config N100 + 6 plugin) + orchestratore finto golive/stub_golive.py (:9000); KB/progetti/promemoria dallo stub
Uso: run_golive.py <pulito|n100> [--rep N] [--only ID,ID] [--resume] [--dry-run]    (prepara con: run_golive.py prepare)
Scrive results/golive/<braccio>.r<N>.jsonl (+ .meta.json), avanzamento in results/.progress.json (status line)."""
import argparse, datetime as dt, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, ".."); sys.path.insert(0, HERE)
import grade_golive as G
AG = "/home/agenti"; DATA = f"{AG}/golive-data"; WS = f"{AG}/golive-ws"; HB = "hermes"
PLOG = os.path.expanduser("~/hermes-n100/logs"); RES = os.path.join(D, "results", "golive"); PROGRESS = os.path.join(D, "results", ".progress.json")
HERMES = f"{AG}/.local/bin/hermes"; STUB = "http://127.0.0.1:9000"
TS = "pm,sec,q,coding_worker,review,e2e,clarify,memory,skills,todo,session_search,web,vision"
TURN_TIMEOUT = 420
AGENTS = {"kb": "## Knowledge base\n\nLe note della knowledge base del laboratorio sono file markdown nella cartella ./kb (una nota per file). Rispondi usando solo le note; se l'informazione non c'è, dì che non risulta.\n",
          "prj": "## Progetto\n\nIl progetto corrente è nella cartella ./project (README.md, decision_log.md, next_steps.md, git_log.txt). Rispondi usando solo quei file.\n",
          "none": "## Note\n\nNessun file di riferimento in questa cartella.\n"}


def sh(cmd, **kw): return subprocess.run(cmd, capture_output=True, text=True, **kw)
def hermes_cmd(arm, *args): return ["runuser", "-u", "agenti", "--", "env", f"HOME={AG}", "TZ=Europe/Rome", f"PATH={AG}/.local/bin:" + os.environ["PATH"], f"ORCHESTRATOR_URL={STUB}", HERMES, "-p", arm, *args]
def prof(arm): return f"{AG}/.hermes/profiles/{arm}"


def prepare():
    """copie leggibili dall'utente agenti (non vede /root): KB, progetti, cartelle di lavoro per mondo"""
    os.makedirs(DATA, exist_ok=True)
    shutil.rmtree(f"{DATA}/kb", ignore_errors=True); shutil.copytree(os.path.join(D, "kb-fts5", "xl", "notes"), f"{DATA}/kb")
    for n in (1, 2, 3):
        shutil.rmtree(f"{DATA}/s{n}", ignore_errors=True); shutil.copytree(os.path.join(D, "v2", f"s{n}", "project"), f"{DATA}/s{n}/project")
    for w in ("kb", "s1", "s2", "s3", "rem", "misc"):
        d = f"{WS}/{w}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        kind = "kb" if w == "kb" else "prj" if w.startswith("s") else "none"
        open(f"{d}/AGENTS.md", "w").write(AGENTS[kind])
        os.symlink(f"{DATA}/kb", f"{d}/kb") if w == "kb" else os.symlink(f"{DATA}/{w}/project", f"{d}/project") if w.startswith("s") else None
    sh(["chown", "-R", "agenti:agenti", DATA, WS]); print("preparato:", DATA, WS)


def set_run(arm, run_id):
    p = f"{prof(arm)}/config.yaml"; s = open(p).read()
    s2 = re.sub(r"base_url: http://127\.0\.0\.1:8090/[^/\s]+/v1", f"base_url: http://127.0.0.1:8090/{run_id}/v1", s); assert s2 != s or f"/{run_id}/v1" in s
    open(p, "w").write(s2)


def jobs(arm):
    try: J = json.load(open(f"{prof(arm)}/cron/jobs.json"))["jobs"]
    except Exception: return []
    return [{"title": f"{j.get('name') or ''} {j.get('prompt') or ''}".strip(), "dt": (j.get("next_run_at") or "")[:16]} for j in J if j.get("enabled", True)]


def stub(path, body=None):
    rq = urllib.request.Request(STUB + path, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(rq, timeout=10))


def reset(arm, it, today):
    seed = [{"title": s["title"], "dt": G.resolve(s["when"], today)} for s in it.get("seed", [])]
    if arm == "n100": stub("/__reset", {"world": it["world"], "items": seed})
    else:
        mem = f"{prof(arm)}/memories"
        for f in os.listdir(mem): os.remove(os.path.join(mem, f))
        open(f"{prof(arm)}/cron/jobs.json", "w").write('{"jobs": []}'); sh(["chown", "agenti:agenti", f"{prof(arm)}/cron/jobs.json"])
        for s in seed:
            d = dt.datetime.fromisoformat(s["dt"]); r = sh(hermes_cmd(arm, "cron", "create", f"{d.minute} {d.hour} {d.day} {d.month} *", s["title"], "--name", s["title"]), timeout=60)
            if r.returncode: raise RuntimeError("seed cron: " + (r.stderr or r.stdout)[-300:])
    return seed


def state(arm): return [{"title": s["title"], "dt": s["dt"]} for s in stub("/__state")] if arm == "n100" else jobs(arm)


def call(arm, it, msg, sid):
    if arm == "n100": stub("/__turn")
    cwd = f"{AG}/.hermes/profiles/n100/workspace" if arm == "n100" else f"{WS}/{it['world']}"
    args = ["chat", "-q", msg, "-Q"] + (["-t", TS] if arm == "n100" else []) + (["--resume", sid] if sid else [])
    t0 = time.time()
    try:
        r = subprocess.run(hermes_cmd(arm, *args), cwd=cwd, capture_output=True, text=True, timeout=TURN_TIMEOUT); rc, out, err = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired: rc, out, err = "timeout", "", ""
    m = re.search(r"session_id:\s*(\S+)", out + "\n" + err)
    return {"rc": rc, "sid": m.group(1) if m else sid, "answer": re.sub(r"\n*session_id:\s*\S+\s*$", "", out).strip(), "wall": time.time() - t0, "err": err[-300:]}


def metrics(run_id, t0):
    """only the proxy rows written after t0: the per-request log files are appended to by every run with the same run_id (pilot, void runs)"""
    p = f"{PLOG}/{run_id}.jsonl"; m = dict(n_req=0, prompt_tok=0, cached_tok=0, out_tok=0, lettura_s=0.0, scrittura_s=0.0, modello_s=0.0, ttft_prima_s=None, ctx_ultimo=0, tools=[])
    if not os.path.exists(p): return m
    for l in open(p):
        r = json.loads(l)
        if r.get("ts", 0) < t0 or "messages" not in (r.get("body") or {}): continue
        u, t = r.get("usage") or {}, r.get("timings") or {}
        m["n_req"] += 1; m["prompt_tok"] += u.get("prompt_tokens") or 0; m["out_tok"] += u.get("completion_tokens") or 0
        m["cached_tok"] += (u.get("prompt_tokens_details") or {}).get("cached_tokens") or t.get("cache_n") or 0
        m["lettura_s"] += (t.get("prompt_ms") or 0) / 1000; m["scrittura_s"] += (t.get("predicted_ms") or 0) / 1000; m["modello_s"] += r.get("durata_s") or 0
        m["ctx_ultimo"] = u.get("prompt_tokens") or m["ctx_ultimo"]
        if m["ttft_prima_s"] is None: m["ttft_prima_s"] = r.get("ttft_s")
        for tc in ((r.get("risposta") or {}).get("tool_calls") or []):
            f = tc.get("function") or tc; name = f.get("name"); a = f.get("arguments")
            if name == "tool_call":
                try: inner = json.loads(a) if isinstance(a, str) else a; m["tools"] += [c.get("name") for c in inner.get("calls", [])]
                except Exception: m["tools"].append("tool_call?")
            else: m["tools"].append(name)
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in m.items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("arm", choices=["prepare", "pulito", "n100"]); ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--only", default=""); ap.add_argument("--resume", action="store_true"); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    if a.arm == "prepare": return prepare()
    arm, DS = a.arm, json.load(open(os.path.join(HERE, "dataset.json")))["items"]
    if a.only: DS = [x for x in DS if x["id"] in a.only.split(",")]
    os.makedirs(RES, exist_ok=True); out = f"{RES}/{arm}.r{a.rep}.jsonl"; today = dt.date.today()
    done = {json.loads(l)["id"] for l in open(out)} if a.resume and os.path.exists(out) else set()
    if os.path.exists(out) and not a.resume and not a.only: sys.exit(f"{out} esiste (usa --resume o un'altra --rep)")
    if a.only: out = f"{RES}/{arm}.r{a.rep}.only-{time.strftime('%m%d-%H%M%S')}.jsonl"
    todo = [x for x in DS if x["id"] not in done]
    print(f"== {arm} rep {a.rep}: {len(todo)} richieste da fare su {len(DS)}; oggi {today} ({G.DAYS[today.weekday()]}); output {out}", flush=True)
    if a.dry_run: return print("dry-run: nessuna richiesta inviata")
    meta = {"arm": arm, "rep": a.rep, "inizio": time.strftime("%F %T"), "today": today.isoformat(), "dataset_sha256": hashlib.sha256(open(os.path.join(HERE, "dataset.json"), "rb").read()).hexdigest(),
            "grader_sha256": hashlib.sha256(open(os.path.join(HERE, "grade_golive.py"), "rb").read()).hexdigest(), "runner_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
            "hermes": sh(hermes_cmd(arm, "--version")).stdout.strip().splitlines()[0:1], "config_sha256": hashlib.sha256(open(f"{prof(arm)}/config.yaml", "rb").read()).hexdigest()}
    json.dump(meta, open(out.replace(".jsonl", ".meta.json"), "w"), indent=1)
    n0 = len(done)
    with open(out, "a") as fh:
        for k, it in enumerate(todo):
            json.dump({"pid": os.getpid(), "label": f"golive-{arm}.r{a.rep}", "done": n0 + k, "total": len(DS), "current": it["id"]}, open(PROGRESS + ".tmp", "w")); os.replace(PROGRESS + ".tmp", PROGRESS)
            run_id = f"{arm}-r{a.rep}-{it['id']}"; set_run(arm, run_id); t_item = time.time()
            seed = reset(arm, it, today); s0 = state(arm); sid, answers, walls, rcs, s1 = None, [], 0.0, [], None
            for j, msg in enumerate(it["turns"]):
                r = call(arm, it, msg, sid); sid = r["sid"]; answers.append(r["answer"]); walls += r["wall"]; rcs.append(r["rc"])
                if j == 0: s1 = state(arm)
            sN = state(arm); mt = metrics(run_id, t_item)
            c = {"answers": answers, "state0": s0, "state1": s1, "stateN": sN, "n_calls": len(mt["tools"]), "rc_ok": all(x == 0 for x in rcs), "today": today}
            ok, motivi = G.grade(it, c)
            row = {"id": it["id"], "block": it["block"], "op": it.get("op") or it.get("kind"), "ok": int(ok), "motivi": motivi, "risposte": answers, "rc": rcs, "wall_s": round(walls, 1),
                   "overhead_s": round(walls - mt["modello_s"], 1), "modifica_prima_conferma": (s1 != s0) if it["block"] == "REM" and it.get("op") in ("create", "update", "delete") else None, "stato_finale": sN, **mt}
            fh.write(json.dumps(row, ensure_ascii=False) + "\n"); fh.flush()
            print(f"{it['id']:7} {'OK  ' if ok else 'FAIL'} {walls:6.1f}s req={mt['n_req']} in={mt['prompt_tok']} cache={mt['cached_tok']} out={mt['out_tok']} tools={mt['tools']} {motivi if not ok else ''}", flush=True)
    if os.path.exists(PROGRESS): os.remove(PROGRESS)
    R = [json.loads(l) for l in open(out)]; print(f"\nTOTALE {arm} r{a.rep}: {sum(r['ok'] for r in R)}/{len(R)}  per blocco:", {b: f"{sum(r['ok'] for r in R if r['block']==b)}/{sum(1 for r in R if r['block']==b)}" for b in ('KB', 'PRJ', 'REM', 'MISC')}, flush=True)


if __name__ == "__main__":
    main()
