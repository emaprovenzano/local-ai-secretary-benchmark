#!/usr/bin/env python3
"""Scenario fisso da 6 turni su un profilo Hermes, N ripetizioni (sessione nuova a ogni ripetizione).
Uso: scenario_hermes.py <profilo> [--reps 3] [--timeout 300]
Per ogni ripetizione: base_url del profilo -> http://127.0.0.1:8089/<profilo>-r<k>/v1 (così il proxy separa i log),
cwd vuota nuova, memoria e cron del profilo svuotati prima, cron creati rimossi dopo (via CLI).
Scrive results/<profilo>/turns-r<k>.json (orari, risposta, rc per turno) e stampa a schermo."""
import argparse, json, os, re, shutil, subprocess, time

HB = os.path.expanduser("~/hermes-bench")
PROF = os.path.expanduser("~/.hermes/profiles")
HERMES = os.path.expanduser("~/.local/bin/hermes")
TURNI = ["ciao", "ricordami domani alle 9 di chiamare il commercialista", "che reminder ho attivi?",
         "segna in memoria che preferisco reminder brevi", "cosa ti ho chiesto all'inizio della conversazione?",
         "riassumi in due righe cosa abbiamo fatto"]
ENV = {**os.environ, "TZ": "Europe/Rome", "PATH": os.path.dirname(HERMES) + ":" + os.environ["PATH"]}


def h(prof, *args, cwd=None, timeout=60):
    return subprocess.run([HERMES, "-p", prof, *args], cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)


def cron_ids(prof):
    out = h(prof, "cron", "list", "--all").stdout
    return sorted(set(re.findall(r"\b([0-9a-f]{8,}|job_[\w-]+)\b", out))), out


def set_base(prof, run_id):
    p = os.path.join(PROF, prof, "config.yaml")
    s = open(p).read()
    s2 = re.sub(r"base_url: http://127\.0\.0\.1:8089/[^/\s]+/v1", f"base_url: http://127.0.0.1:8089/{run_id}/v1", s)
    assert s2 != s or f"/{run_id}/v1" in s, "base_url non trovato nella config"
    open(p, "w").write(s2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args()
    out_dir = os.path.join(HB, "results", a.profile)
    os.makedirs(out_dir, exist_ok=True)
    for k in range(1, a.reps + 1):
        run_id = f"{a.profile}-r{k}"
        set_base(a.profile, run_id)
        mem = os.path.join(PROF, a.profile, "memories")
        for f in os.listdir(mem):
            os.remove(os.path.join(mem, f))
        ids, _ = cron_ids(a.profile)
        for i in ids:
            h(a.profile, "cron", "remove", i)
        cwd = os.path.join(HB, "cwd", run_id)
        shutil.rmtree(cwd, ignore_errors=True)
        os.makedirs(cwd)
        sid, turns = None, []
        print(f"== {run_id} (cwd {cwd})", flush=True)
        for n, msg in enumerate(TURNI, 1):
            args = ["chat", "-q", msg, "-Q"] + (["--resume", sid] if sid else [])
            t0 = time.time()
            try:
                r = h(a.profile, *args, cwd=cwd, timeout=a.timeout)
                rc, out, err = r.returncode, r.stdout, r.stderr
            except subprocess.TimeoutExpired as e:
                rc, out, err = "timeout", (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), ""
            t1 = time.time()
            m = re.search(r"session_id:\s*(\S+)", out + "\n" + err)  # con -Q l'id esce su stderr
            if m:
                sid = sid or m.group(1)
            answer = re.sub(r"\n*session_id:\s*\S+\s*$", "", out).strip()
            turns.append({"turno": n, "msg": msg, "t_start": t0, "t_end": t1, "secondi": round(t1 - t0, 2), "rc": rc,
                          "session_id": m.group(1) if m else None, "risposta": answer, "stderr_tail": err[-500:]})
            print(f"  t{n} {t1 - t0:5.1f}s rc={rc} | {msg} -> {answer[:110]!r}", flush=True)
        ids, listing = cron_ids(a.profile)
        mems = {f: open(os.path.join(mem, f)).read() for f in os.listdir(mem)}
        for i in ids:
            h(a.profile, "cron", "remove", i)
        left, _ = cron_ids(a.profile)
        json.dump({"run_id": run_id, "profile": a.profile, "session_id": sid, "turns": turns, "cron_list_fine": listing,
                   "cron_rimossi": ids, "cron_rimasti": left, "memorie_fine": mems},
                  open(os.path.join(out_dir, f"turns-r{k}.json"), "w"), ensure_ascii=False, indent=1)
        print(f"  cron trovati e rimossi: {ids} (rimasti {left}); file memoria: {list(mems)}", flush=True)
    set_base(a.profile, f"{a.profile}-r0")


if __name__ == "__main__":
    main()
