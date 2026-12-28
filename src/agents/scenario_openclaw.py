#!/usr/bin/env python3
"""Scenario fisso da 6 turni su un profilo OpenClaw (agent --local), N ripetizioni; stessi turni di scenario_hermes.py.
Uso: scenario_openclaw.py <profilo> [--reps 3] [--timeout 300] [--tag oc]
Per ogni ripetizione: stato del profilo (~/.openclaw-<profilo>) cancellato tranne openclaw.json, workspace nuovo vuoto,
baseUrl -> http://127.0.0.1:8089/<tag>-r<k>/v1 e workspace -> cwd/<tag>-r<k> nella config. Alla fine: elenco cron (CLI e file di stato),
memoria del workspace. Scrive results/<tag>/turns-r<k>.json."""
import argparse, glob, json, os, re, shutil, subprocess, time

from scenario_hermes import TURNI

HB = os.path.expanduser("~/hermes-bench")
ENV = {**os.environ, "TZ": "Europe/Rome", "DO_NOT_TRACK": "1"}


def oc(prof, *args, cwd=None, timeout=120):
    return subprocess.run(["openclaw", "--profile", prof, *args], cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--tag", default="oc")
    a = ap.parse_args()
    state = os.path.expanduser(f"~/.openclaw-{a.profile}")
    cfgp = os.path.join(state, "openclaw.json")
    out_dir = os.path.join(HB, "results", a.tag)
    os.makedirs(out_dir, exist_ok=True)
    for k in range(1, a.reps + 1):
        run_id = f"{a.tag}-r{k}"
        cfg = open(os.path.join(HB, "profili", f"{a.profile}.openclaw.json5")).read()  # sempre dall'originale: l'agente può modificare la sua config
        for x in os.listdir(state):
            if x != "openclaw.json":
                p = os.path.join(state, x)
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        cwd = os.path.join(HB, "cwd", run_id)
        shutil.rmtree(cwd, ignore_errors=True)
        os.makedirs(cwd)
        cfg = re.sub(r'baseUrl: "http://127\.0\.0\.1:8089/[^/"]+/v1"', f'baseUrl: "http://127.0.0.1:8089/{run_id}/v1"', cfg)
        cfg = re.sub(r'workspace: "[^"]*"', f'workspace: "{cwd}"', cfg)
        open(cfgp, "w").write(cfg)
        sid, turns = f"scen-{run_id}", []
        print(f"== {run_id} (workspace {cwd})", flush=True)
        for n, msg in enumerate(TURNI, 1):
            t0 = time.time()
            try:
                r = oc(a.profile, "agent", "--local", "-m", msg, "--session-id", sid, "--json", cwd=cwd, timeout=a.timeout)
                rc, out, err = r.returncode, r.stdout, r.stderr
            except subprocess.TimeoutExpired:
                rc, out, err = "timeout", "", ""
            t1 = time.time()
            try:
                j = json.loads(out)
                answer = "\n".join(p.get("text") or "" for p in j.get("payloads") or [])
                usage = (j.get("meta") or {}).get("agentMeta", {}).get("usage")
            except ValueError:
                answer, usage = out.strip(), None
            turns.append({"turno": n, "msg": msg, "t_start": t0, "t_end": t1, "secondi": round(t1 - t0, 2), "rc": rc, "risposta": answer,
                          "usage_openclaw": usage, "stderr_tail": re.sub(r"\x1b\[[0-9;]*m", "", err)[-800:]})
            print(f"  t{n} {t1 - t0:5.1f}s rc={rc} | {msg} -> {answer[:110]!r}", flush=True)
        cl = oc(a.profile, "cron", "list", "--json")
        cron_files = {os.path.relpath(p, state): open(p, errors="replace").read()[:4000]
                      for p in glob.glob(os.path.join(state, "**", "*cron*"), recursive=True) if os.path.isfile(p)}
        mem = {os.path.relpath(p, cwd): open(p, errors="replace").read()[:2000]
               for p in glob.glob(os.path.join(cwd, "**", "*"), recursive=True) if os.path.isfile(p) and "/.git/" not in p and re.search(r"(?i)memory|user\.md", p)}
        json.dump({"run_id": run_id, "profile": a.profile, "session_id": sid, "turns": turns, "cron_cli": {"rc": cl.returncode, "out": cl.stdout[-4000:],
                   "err": re.sub(r"\x1b\[[0-9;]*m", "", cl.stderr)[-1500:]}, "cron_file_stato": cron_files, "memoria_workspace": mem},
                  open(os.path.join(out_dir, f"turns-r{k}.json"), "w"), ensure_ascii=False, indent=1)
        print(f"  cron CLI rc={cl.returncode}: {cl.stdout.strip()[:200]!r} {cl.stderr.strip()[-200:]!r}", flush=True)
        print(f"  file cron nello stato: {list(cron_files)}; memoria workspace: {list(mem)}", flush=True)


if __name__ == "__main__":
    main()
