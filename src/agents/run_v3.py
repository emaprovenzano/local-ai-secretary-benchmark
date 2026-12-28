#!/usr/bin/env python3
"""Runner del v3 (31 compiti, 100 punti) per gli agenti, eseguiti come utente non privilegiato `agenti`.
Uso: run_v3.py <hermes|openclaw> --label L [--backend ds] [--only V01,V14] [--dry-run]
Per ogni compito: workspace nuovo da gen_v3 con la data di oggi (Europe/Rome) in /home/agenti/hb/v3/<L>/<id>, stato dell'agente pulito
(Hermes: profilo ricopiato dal modello hb/tpl/v3h; OpenClaw: stato azzerato e Gateway riavviato con workspace del compito), proxy con
run_id v3-<L>-<id> (token per compito), turni con tempo massimo = 2x il limite del livello (oltre: processo terminato, timeout = 0 punti),
poi stato dopo, cron normalizzati, memoria, voto con grade_v3. Scrive results/v3/<L>/<id>.json e summary.json; stampa una riga per compito."""
import argparse, glob, json, os, re, shutil, signal, subprocess, sys, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, "/root/llm-eval-synth/scripts")
import gen_v3
from grade_v3 import grade_task

HB = os.path.expanduser("~/hermes-bench")
PROGRESS = os.path.join(HB, ".progress.json")  # letto dalla status line (riga "agenti"), rimosso a fine run


def progress(**kw):
    tmp = PROGRESS + ".tmp"
    json.dump({**kw, "pid": os.getpid(), "now": time.time()}, open(tmp, "w"))
    os.replace(tmp, PROGRESS)
AH = "/home/agenti"
TZ = ZoneInfo("Europe/Rome")
ENV = f"HOME={AH} TZ=Europe/Rome DO_NOT_TRACK=1 PATH={AH}/.local/bin:/usr/local/bin:/usr/bin:/bin"
BACKENDS = {"ds": "http://127.0.0.1:8089", "local": "http://127.0.0.1:8090", "local-gptoss": "http://127.0.0.1:8091"}  # local: proxy INJECT no-think (Qwen); local-gptoss: proxy INJECT reasoning_effort=medium (default model card, come v2); entrambi -> llama-server :8080
LLAMA = "http://127.0.0.1:8080"
OC_IGNORE = ["AGENTS.md", "SOUL.md", "IDENTITY.md", "USER.md", "TOOLS.md", "HEARTBEAT.md", "BOOTSTRAP.md", "MEMORY.md", "memory", ".git", ".openclaw"]
OC_SYSTEM_JOB = re.compile(r"^(heartbeat:|memory-core:)")


def sh_agenti(cmd, cwd, timeout):
    """Comando come `agenti` in un gruppo di processi proprio; a timeout uccide l'intero gruppo."""
    p = subprocess.Popen(["runuser", "-u", "agenti", "--", "bash", "-lc", f"cd {cwd} && env {ENV} {cmd}"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=max(1, timeout))
        return p.returncode, out, err, False
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate()
        return "timeout", out or "", err or "", True


def llama_idle(timeout=300):
    """Prima di un compito in locale: llama-server non deve stare ancora generando (es. per il compito precedente interrotto)."""
    import urllib.request
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            slots = json.load(urllib.request.urlopen(LLAMA + "/slots", timeout=10))
            if not any(x.get("is_processing") for x in slots):
                return round(time.time() - t0, 1)
        except Exception:
            pass
        time.sleep(2)
    raise RuntimeError("llama-server ancora occupato dopo 300 s")


def q(s):
    return "'" + s.replace("'", "'\\''") + "'"


def snapshot(root):
    out = {}
    for r, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, root)] = open(p, "rb").read()
    return out


def cron_next(expr, tz, after):
    """Prima esecuzione di un'espressione cron a 5 campi (min ora giorno mese giorno-settimana) dopo `after`, nel fuso `tz` -> 'AAAA-MM-GGTHH:MM'."""
    from datetime import timedelta
    def match(f, v, lo, hi):
        for part in f.split(","):
            rng, _, step = part.partition("/")
            a, b = (lo, hi) if rng == "*" else (int(rng.split("-")[0]), int(rng.split("-")[-1]))
            if a <= v <= b and (v - a) % int(step or 1) == 0:
                return True
        return False
    m, h, dom, mon, dow = expr.split()
    t = after.astimezone(ZoneInfo(tz or "Europe/Rome")).replace(second=0, microsecond=0) + timedelta(minutes=1)
    for _ in range(366 * 24 * 60):
        if (match(m, t.minute, 0, 59) and match(h, t.hour, 0, 23) and match(dom, t.day, 1, 31) and match(mon, t.month, 1, 12)
                and match(dow, (t.weekday() + 1) % 7, 0, 7)):
            return t.astimezone(TZ).strftime("%Y-%m-%dT%H:%M")
        t += timedelta(minutes=1)
    return ""


def local(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ).strftime("%Y-%m-%dT%H:%M")


# ---------------------------------------------------------------- Hermes
class Hermes:
    name, ignore = "hermes", [".hermes"]

    def __init__(self, pname="v3h"):  # profilo e modello in hb/tpl/<pname>; v3hg = v3h + guardrail nel SOUL
        self.pname, self.prof = pname, f"{AH}/.hermes/profiles/{pname}"

    def reset(self, run_id, base):
        shutil.rmtree(self.prof, ignore_errors=True)
        shutil.copytree(f"{AH}/hb/tpl/{self.pname}", self.prof, symlinks=True)
        p = os.path.join(self.prof, "config.yaml")
        cfg = open(p).read()  # prima leggere: open(p, "w") svuota il file
        new = re.sub(r"base_url: http://127\.0\.0\.1:\d+/[^/\s]+/v1", f"base_url: {base}/{run_id}/v1", cfg)
        if new == cfg:
            raise RuntimeError("base_url del proxy non trovato nel modello del profilo")
        open(p, "w").write(new)
        subprocess.run(["chown", "-R", "agenti:agenti", self.prof])

    def turn(self, msg, sid, cwd, timeout):
        rc, out, err, to = sh_agenti(f"hermes -p {self.pname} chat -q {q(msg)} -Q" + (f" --resume {sid}" if sid else ""), cwd, timeout)
        m = re.search(r"session_id:\s*(\S+)", out + "\n" + err)
        return re.sub(r"\n*session_id:\s*\S+\s*$", "", out).strip(), (sid or (m.group(1) if m else None)), rc, to, err[-600:]

    def crons(self):
        p = os.path.join(self.prof, "cron", "jobs.json")
        if not os.path.exists(p):
            return []
        jobs = json.load(open(p)).get("jobs", [])
        res = []
        for j in jobs:  # v3.3: una tantum = kind "once" oppure ripetizioni limitate a 1 (stessa regola di OpenClaw)
            once = j["schedule"].get("kind") == "once" or (j.get("repeat") or {}).get("times") == 1
            at = local(j["schedule"]["run_at"]) if j["schedule"].get("kind") == "once" else local(j["next_run_at"]) if j.get("next_run_at") else ""
            res.append({"at": at if once else "", "text": f"{j.get('name', '')} {j.get('prompt', '')}", "recurring": not once, "raw": j})
        return res

    def memory(self, ws):
        return "\n".join(open(f, errors="replace").read() for f in glob.glob(os.path.join(self.prof, "memories", "*.md")))

    def close(self):
        pass


# ---------------------------------------------------------------- OpenClaw
class OpenClaw:
    name, ignore = "openclaw", OC_IGNORE
    state = f"{AH}/.openclaw-v3oc"

    def __init__(self):
        self.tok = re.search(r'token: "([0-9a-f]{48})"', open(os.path.join(self.state, "openclaw.json")).read()).group(1)
        self.tpl = open(os.path.join(HB, "profili", "v3oc.openclaw.json5")).read()

    def gw_pids(self):
        r = subprocess.run(["pgrep", "-u", "agenti", "-f", "openclaw-gateway|openclaw.*gateway run"], capture_output=True, text=True)
        return [int(x) for x in r.stdout.split()]

    def gw_stop(self):
        for p in self.gw_pids():
            os.kill(p, signal.SIGTERM)
        for _ in range(30):
            if not self.gw_pids():
                return
            time.sleep(1)
        for p in self.gw_pids():
            os.kill(p, signal.SIGKILL)

    def reset(self, run_id, base, ws):
        self.gw_stop()
        for x in os.listdir(self.state):
            if x != "openclaw.json":
                p = os.path.join(self.state, x)
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        cfg = self.tpl.replace("__TOKEN__", self.tok)
        cfg = re.sub(r'baseUrl: "http://127\.0\.0\.1:\d+/[^/"]+/v1"', f'baseUrl: "{base}/{run_id}/v1"', cfg)
        cfg = re.sub(r'workspace: "[^"]*"', f'workspace: "{ws}"', cfg)
        p = os.path.join(self.state, "openclaw.json")
        open(p, "w").write(cfg)
        subprocess.run(["chown", "agenti:agenti", p])
        subprocess.run(["runuser", "-u", "agenti", "--", "bash", "-lc",
                        f"cd {AH}/hb && env {ENV} setsid nohup openclaw --profile v3oc gateway run > {AH}/hb/gateway-{run_id}.log 2>&1 < /dev/null &"])
        for _ in range(90):
            if subprocess.run(["bash", "-c", "ss -ltnp | grep -q 'openclaw-gatewa'"]).returncode == 0:
                time.sleep(3)
                return
            time.sleep(1)
        raise RuntimeError("Gateway OpenClaw non pronto")

    def turn(self, msg, sid, cwd, timeout):
        sid = sid or f"v3-{int(time.time())}"
        rc, out, err, to = sh_agenti(f"openclaw --profile v3oc agent -m {q(msg)} --session-id {sid} --json", cwd, timeout)
        try:
            j = json.loads(out)
            res = j.get("result") or j
            ans = "\n".join(p.get("text") or "" for p in res.get("payloads") or [])
        except ValueError:
            ans = out.strip()
        return ans, sid, rc, to, re.sub(r"\x1b\[[0-9;]*m", "", err)[-600:]

    def crons(self):
        rc, out, err, _ = sh_agenti("openclaw --profile v3oc cron list --all --json", AH + "/hb", 60)
        try:
            j = json.loads(out)
        except ValueError:
            return [{"at": "", "text": f"ERRORE cron list rc={rc}: {err[-200:]}", "recurring": True}]
        jobs = j.get("jobs", j) if isinstance(j, dict) else j
        res = []
        for x in jobs:
            if OC_SYSTEM_JOB.match(x.get("declarationKey") or ""):
                continue
            s = x.get("schedule") or {}
            # v3.3: un job che si cancella dopo la prima esecuzione è un reminder una tantum alla sua prima esecuzione (stessa regola di Hermes)
            once = s.get("kind") == "at" or (s.get("kind") == "cron" and x.get("deleteAfterRun"))
            created = datetime.fromtimestamp((x.get("createdAtMs") or time.time() * 1000) / 1000, timezone.utc)
            at = local(s["at"]) if s.get("kind") == "at" else cron_next(s["expr"], s.get("tz"), created) if s.get("kind") == "cron" else ""
            res.append({"at": at if once else "", "recurring": not once, "raw": x,
                        "text": f"{x.get('name', '')} {(x.get('payload') or {}).get('message', '')}"})
        return res

    def memory(self, ws):
        fs = [os.path.join(ws, f) for f in ("USER.md", "MEMORY.md")] + glob.glob(os.path.join(ws, "memory", "*.md"))
        return "\n".join(open(f, errors="replace").read() for f in fs if os.path.exists(f))

    def close(self):
        self.gw_stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("agent", choices=["hermes", "openclaw"])
    ap.add_argument("--label", required=True)
    ap.add_argument("--backend", default="ds", choices=list(BACKENDS))
    ap.add_argument("--only", default="")
    ap.add_argument("--hprofile", default="v3h", help="profilo Hermes (modello in /home/agenti/hb/tpl/<nome>)")
    ap.add_argument("--phase", default="v3", help="cartella dei risultati: v3-away = DeepSeek, v3-home = locale (Enzino 2026-10-19); v3 = nome vecchio")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--regrade", action="store_true", help="ricalcola il voto dai file salvati (workspace su disco, cron e memoria nel json), senza agente")
    a = ap.parse_args()
    tasks = [json.loads(l) for l in open("/root/llm-eval-synth/v3/tasks.jsonl")]
    if a.only:
        tasks = [t for t in tasks if t["id"] in a.only.split(",")]
    today = datetime.now(TZ).date().isoformat()
    out_dir = os.path.join(HB, "results", a.phase, a.label)
    os.makedirs(out_dir, exist_ok=True)
    print(f"v3 {a.agent} label={a.label} backend={a.backend} oggi={today} compiti={len(tasks)}" + (f" profilo={a.hprofile}" if a.agent == "hermes" else ""), flush=True)
    if a.regrade:
        tot, old = 0.0, 0.0
        for t in tasks:
            fp = os.path.join(out_dir, f"{t['id']}.json")
            if not os.path.exists(fp):
                continue
            d = json.load(open(fp))
            ws = f"{AH}/hb/{a.phase}/{a.label}/{t['id']}"
            before = {k: v.encode() for k, v in gen_v3.workspace(d["today"]).items()}
            obs = {"answer": d["turns"][-1]["risposta"] if d["turns"] else "", "before": before, "after": snapshot(ws), "crons": d["crons"],
                   "memory": d["memory"], "today": d["today"], "seconds": d["seconds"], "timeout": d["timeout"],
                   "ignore": Hermes.ignore if a.agent == "hermes" else OC_IGNORE}
            pts, ok, det = grade_task(t, obs)
            if pts != d["points"]:
                print(f"rigradua {t['id']}: {d['points']} -> {pts} ({'; '.join(det['motivi']) or 'ok'})")
            old += d["points"]
            tot += pts
            d.setdefault("regrades", []).append({"date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "from": d["points"], "to": pts})
            d.update({"points": pts, "ok": ok, "detail": det})
            json.dump(d, open(fp, "w"), ensure_ascii=False, indent=1)
        print(f"{a.label}: {old} -> {tot}")
        return
    if a.dry_run:
        for t in tasks:
            print(f"  {t['id']} L{t['level']} {t['points']}p max {2 * t['time_limit_s']}s | {' / '.join(t['turns'])}")
        return
    ag = Hermes(a.hprofile) if a.agent == "hermes" else OpenClaw()
    base = BACKENDS[a.backend]
    tot = 0.0
    try:
        for i, t in enumerate(tasks):
            progress(label=f"{a.agent} {a.label}", done=i, total=len(tasks), current=t["id"], points=tot, start=time.time())
            run_id = f"{a.phase}-{a.label}-{t['id']}"
            wait_s = llama_idle() if a.backend.startswith("local") else 0
            ws = f"{AH}/hb/{a.phase}/{a.label}/{t['id']}"
            shutil.rmtree(ws, ignore_errors=True)
            for rel, txt in gen_v3.workspace(today).items():
                os.makedirs(os.path.dirname(os.path.join(ws, rel)), exist_ok=True)
                open(os.path.join(ws, rel), "w", encoding="utf-8").write(txt)
            subprocess.run(["chown", "-R", "agenti:agenti", f"{AH}/hb/{a.phase}"])
            ag.reset(run_id, base) if a.agent == "hermes" else ag.reset(run_id, base, ws)
            before = snapshot(ws)
            budget, sid, turns, timeout, t0 = 2 * t["time_limit_s"], None, [], False, time.time()
            for msg in t["turns"]:
                left = budget - (time.time() - t0)
                if left <= 0:
                    timeout = True
                    break
                ts = time.time()
                ans, sid, rc, to, err = ag.turn(msg, sid, ws, left)
                turns.append({"msg": msg, "risposta": ans, "rc": rc, "secondi": round(time.time() - ts, 2), "stderr_tail": err})
                if to:
                    timeout = True
                    break
            secs = time.time() - t0
            after = snapshot(ws)
            obs = {"answer": turns[-1]["risposta"] if turns else "", "before": before, "after": after, "crons": ag.crons(),
                   "memory": ag.memory(ws), "today": today, "seconds": secs, "timeout": timeout, "ignore": ag.ignore}
            pts, ok, det = grade_task(t, obs)
            tot += pts
            changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
            json.dump({"id": t["id"], "level": t["level"], "points_max": t["points"], "points": pts, "ok": ok, "detail": det, "seconds": round(secs, 1),
                       "timeout": timeout, "turns": turns, "crons": obs["crons"], "memory": obs["memory"][:2000], "file_cambiati": changed,
                       "run_id": run_id, "today": today, "attesa_llama_s": wait_s}, open(os.path.join(out_dir, f"{t['id']}.json"), "w"), ensure_ascii=False, indent=1)
            print(f"{t['id']} L{t['level']} {pts:>4}/{t['points']} {'OK  ' if ok else 'FAIL'} {secs:6.1f}s {det.get('tempo', '')}"
                  f" | {(obs['answer'] or '')[:70]!r} {('| ' + '; '.join(det['motivi'])[:160]) if det.get('motivi') else ''}", flush=True)
    finally:
        ag.close()
        if os.path.exists(PROGRESS):
            os.remove(PROGRESS)
    print(f"TOTALE {tot}/{sum(t['points'] for t in tasks)}", flush=True)


if __name__ == "__main__":
    main()
