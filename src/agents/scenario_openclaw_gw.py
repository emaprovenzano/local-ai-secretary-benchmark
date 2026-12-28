#!/usr/bin/env python3
"""Scenario fisso da 6 turni su OpenClaw CON Gateway (uso previsto), eseguito come utente non privilegiato `agenti`.
Uso: scenario_openclaw_gw.py [--reps 3] [--timeout 300] [--tag oc] [--profile oc]
Per ogni ripetizione: Gateway fermato, stato del profilo (/home/agenti/.openclaw-<profilo>) cancellato tranne openclaw.json,
config riscritta da profili/oc-gw.openclaw.json5 (baseUrl -> /<tag>-r<k>/v1, workspace -> /home/agenti/hb/cwd/<tag>-r<k>, token invariato),
Gateway riavviato; 6 turni con `openclaw agent` (via Gateway) nella stessa sessione; poi elenco cron via CLI, rimozione, memoria del workspace.
Scrive results/<tag>/turns-r<k>.json. Motivo del Gateway e dell'utente: INCIDENTI.md (2026-10-19)."""
import argparse, glob, json, os, re, shutil, signal, subprocess, time

from scenario_hermes import TURNI

HB = os.path.expanduser("~/hermes-bench")
AH = "/home/agenti"
ENV = f"HOME={AH} TZ=Europe/Rome DO_NOT_TRACK=1"


def as_agenti(cmd, timeout=120):
    return subprocess.run(["runuser", "-u", "agenti", "--", "bash", "-lc", f"cd {AH}/hb && env {ENV} {cmd}"],
                          capture_output=True, text=True, timeout=timeout)


def q(s):
    return "'" + s.replace("'", "'\\''") + "'"


def gw_pids():
    r = subprocess.run(["pgrep", "-u", "agenti", "-f", "openclaw-gateway|openclaw.*gateway run"], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def gw_stop():
    for p in gw_pids():
        os.kill(p, signal.SIGTERM)
    for _ in range(30):
        if not gw_pids():
            return
        time.sleep(1)
    for p in gw_pids():
        os.kill(p, signal.SIGKILL)


def gw_start(prof, log):
    subprocess.run(["runuser", "-u", "agenti", "--", "bash", "-lc",
                    f"cd {AH}/hb && env {ENV} setsid nohup openclaw --profile {prof} gateway run > {log} 2>&1 < /dev/null &"])
    for _ in range(90):
        if subprocess.run(["bash", "-c", "ss -ltn | grep -q '127.0.0.1:59111 '"]).returncode == 0:
            time.sleep(3)
            return True
        time.sleep(1)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--tag", default="oc")
    ap.add_argument("--profile", default="oc")
    a = ap.parse_args()
    state = f"{AH}/.openclaw-{a.profile}"
    cfgp = os.path.join(state, "openclaw.json")
    tok = re.search(r'token: "([0-9a-f]{48})"', open(cfgp).read()).group(1)
    tpl = open(os.path.join(HB, "profili", "oc-gw.openclaw.json5")).read()
    out_dir = os.path.join(HB, "results", a.tag)
    os.makedirs(out_dir, exist_ok=True)
    for k in range(1, a.reps + 1):
        run_id = f"{a.tag}-r{k}"
        gw_stop()
        for x in os.listdir(state):
            if x != "openclaw.json":
                p = os.path.join(state, x)
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        cwd = f"{AH}/hb/cwd/{run_id}"
        shutil.rmtree(cwd, ignore_errors=True)
        os.makedirs(cwd)
        shutil.chown(cwd, "agenti", "agenti")
        cfg = tpl.replace("__TOKEN__", tok)
        cfg = re.sub(r'baseUrl: "http://127\.0\.0\.1:8089/[^/"]+/v1"', f'baseUrl: "http://127.0.0.1:8089/{run_id}/v1"', cfg)
        cfg = re.sub(r'workspace: "[^"]*"', f'workspace: "{cwd}"', cfg)
        open(cfgp, "w").write(cfg)
        shutil.chown(cfgp, "agenti", "agenti")
        os.chmod(cfgp, 0o600)
        log = f"{AH}/hb/gateway-{run_id}.log"
        ok = gw_start(a.profile, log)
        print(f"== {run_id} (workspace {cwd}, gateway {'pronto' if ok else 'NON PRONTO'})", flush=True)
        if not ok:
            break
        sid, turns = f"scen-{run_id}", []
        for n, msg in enumerate(TURNI, 1):
            t0 = time.time()
            try:
                r = as_agenti(f"openclaw --profile {a.profile} agent -m {q(msg)} --session-id {sid} --json", timeout=a.timeout)
                rc, out, err = r.returncode, r.stdout, r.stderr
            except subprocess.TimeoutExpired:
                rc, out, err = "timeout", "", ""
            t1 = time.time()
            try:
                j = json.loads(out)
                res = j.get("result") or j
                answer = "\n".join(p.get("text") or "" for p in res.get("payloads") or [])
                usage = ((res.get("meta") or {}).get("agentMeta") or {}).get("usage")
            except ValueError:
                answer, usage = out.strip(), None
            turns.append({"turno": n, "msg": msg, "t_start": t0, "t_end": t1, "secondi": round(t1 - t0, 2), "rc": rc, "risposta": answer,
                          "usage_openclaw": usage, "stdout_tail": out[-1500:] if not answer else "", "stderr_tail": re.sub(r"\x1b\[[0-9;]*m", "", err)[-800:]})
            print(f"  t{n} {t1 - t0:5.1f}s rc={rc} | {msg} -> {answer[:110]!r}", flush=True)
        cl = as_agenti(f"openclaw --profile {a.profile} cron list --all --json")
        try:
            jobs = json.loads(cl.stdout)
            jobs = jobs.get("jobs", jobs) if isinstance(jobs, dict) else jobs
        except ValueError:
            jobs = None
        removed = []
        for jb in jobs or []:
            jid = jb.get("id") or jb.get("jobId")
            if jid:
                rr = as_agenti(f"openclaw --profile {a.profile} cron rm {q(jid)}")
                removed.append((jid, rr.returncode))
        mem = {os.path.relpath(p, cwd): open(p, errors="replace").read()[:2000]
               for p in glob.glob(os.path.join(cwd, "**", "*"), recursive=True) if os.path.isfile(p) and "/.git/" not in p and re.search(r"(?i)memory|user\.md", p)}
        json.dump({"run_id": run_id, "profile": a.profile, "session_id": sid, "turns": turns,
                   "cron_cli": {"rc": cl.returncode, "out": cl.stdout[-6000:], "err": re.sub(r"\x1b\[[0-9;]*m", "", cl.stderr)[-1500:]},
                   "cron_rimossi": removed, "memoria_workspace": mem}, open(os.path.join(out_dir, f"turns-r{k}.json"), "w"), ensure_ascii=False, indent=1)
        print(f"  cron: rc={cl.returncode} job={len(jobs) if jobs is not None else '?'} rimossi={removed}; memoria workspace: {list(mem)}", flush=True)
    gw_stop()
    print("gateway fermato", flush=True)


if __name__ == "__main__":
    main()
