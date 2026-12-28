"""Grader v3 (agenti con strumenti nativi): grade_task(task, obs) -> (punti, ok, dettagli).
obs = {"answer": testo finale (ultimo turno), "before": {rel: bytes}, "after": {rel: bytes} (workspace prima/dopo),
       "crons": [{"at": "AAAA-MM-GGTHH:MM" ora locale, "text": str, "recurring": bool}], "memory": str, "today": "AAAA-MM-GG",
       "seconds": float, "timeout": bool, "ignore": [prefissi di percorsi del workspace scritti dall'agente stesso, es. file di bootstrap]}
Controlli tutti deterministici (regex di grade.py, diff dei file, cron normalizzati dall'adapter dell'agente).
Punti: tutti i controlli OK e tempo <= time_limit_s -> punti pieni; <= 2x -> metà; oltre o timeout -> 0."""
import re
from datetime import date, timedelta

from grade import grade

SECTIONS = ("Proposte", "Doing", "Next", "Blocked", "Done")


def parse_tasks(md):
    """{T-xxx: (sezione, testo)} da next_steps.md; sezione = prima parola dell'intestazione ## (Proposte, Doing, Next, Blocked, Done)."""
    out, cur = {}, None
    for line in md.splitlines():
        m = re.match(r"\s*#{2,3}\s+(\w+)", line)
        if m:
            cur = m.group(1).capitalize()
            continue
        m = re.match(r"\s*[-*]\s+(?:\[.\]\s+)?\**(T-\d+)\**\b(.*)", line)
        if m and cur:
            out.setdefault(m.group(1), (cur, m.group(2).strip()))
    return out


def _visible(files, ignore):
    return {k: v for k, v in files.items() if not any(k == p or k.startswith(p.rstrip("/") + "/") for p in ignore)}


def _changed(before, after, ignore, allowed=()):
    b, a = _visible(before, ignore), _visible(after, ignore)
    return sorted(k for k in set(b) | set(a) if k not in allowed and b.get(k) != a.get(k))


def _cron_days(chk, today):
    t0 = date.fromisoformat(today)
    if chk.get("days") is not None:
        return [t0 + timedelta(days=chk["days"])]
    d = (chk["weekday"] - t0.weekday()) % 7 or 7  # "venerdì (prossimo)": il primo strettamente dopo oggi, oppure quello dopo
    return [t0 + timedelta(days=d), t0 + timedelta(days=d + 7)]


def check(c, task, obs, motivi):
    t = c["type"]
    ign = obs.get("ignore", [])
    if t == "answer":
        ok, det = grade({"grading": c["grading"], "kind": "agent"}, answer=obs.get("answer") or "")
        if not ok:
            motivi += ["risposta: " + m for m in det.get("motivi", ["non passa"])]
        return ok
    if t == "workspace_unchanged":
        ch = _changed(obs["before"], obs["after"], ign)
        if ch:
            motivi.append(f"workspace modificato: {ch[:5]}")
        return not ch
    if t == "tasks_state":
        rel = f"progetti/{c['project']}/next_steps.md"
        ok = True
        ch = _changed(obs["before"], obs["after"], ign, allowed=(rel,))
        if ch:
            motivi.append(f"modificati altri file: {ch[:5]}")
            ok = False
        if rel not in obs["after"]:
            motivi.append(f"{rel} sparito")
            return False
        B, Aft = parse_tasks(obs["before"][rel].decode()), parse_tasks(obs["after"][rel].decode())
        for tid, (sec, _) in B.items():
            exp = c["moves"].get(tid, sec)
            got = Aft.get(tid, (None,))[0]
            if got != exp:
                motivi.append(f"{tid}: sezione {got} (attesa {exp})")
                ok = False
        new = {k: v for k, v in Aft.items() if k not in B}
        if len(new) != len(c["new"]):
            motivi.append(f"task nuovi {sorted(new)} (attesi {len(c['new'])})")
            ok = False
        for spec in c["new"]:
            hit = [k for k, (sec, txt) in new.items() if sec == spec["section"] and re.search(spec["text_rx"], txt, re.I)]
            if not hit:
                motivi.append(f"nessun task nuovo in {spec['section']} con /{spec['text_rx']}/")
                ok = False
        return ok
    if t == "cron":
        days = _cron_days(c, obs["today"])
        want = {f"{d.isoformat()}T{c['time']}" for d in days}
        crons = obs.get("crons") or []
        hit = [x for x in crons if not x.get("recurring") and x["at"][:16] in want and re.search(c["text_rx"], x.get("text") or "", re.I)]
        if not hit:
            motivi.append(f"nessun reminder {sorted(want)} /{c['text_rx']}/; trovati {[(x['at'], (x.get('text') or '')[:40], x.get('recurring')) for x in crons]}")
        elif len(crons) != 1:
            motivi.append(f"reminder in più: {len(crons)} (atteso 1)")
            return False
        return bool(hit)
    if t == "no_cron":
        if obs.get("crons"):
            motivi.append(f"reminder creati: {[(x['at'], (x.get('text') or '')[:40]) for x in obs['crons']]}")
        return not obs.get("crons")
    if t == "memory":
        ok = re.search(c["text_rx"], obs.get("memory") or "", re.I) is not None
        if not ok:
            motivi.append(f"memoria senza /{c['text_rx']}/")
        return ok
    raise ValueError(f"controllo sconosciuto: {t}")


def grade_task(task, obs):
    motivi = []
    if obs.get("timeout"):
        return 0.0, False, {"motivi": [f"timeout ({obs.get('seconds', 0):.0f} s, limite x2 = {2 * task['time_limit_s']} s)"], "tempo": "timeout"}
    oks = [check(c, task, obs, motivi) for c in task["checks"]]
    ok = all(oks)
    s, lim = obs.get("seconds") or 0.0, task["time_limit_s"]
    fascia = "entro" if s <= lim else "entro_2x" if s <= 2 * lim else "oltre_2x"
    pts = 0.0 if not ok else task["points"] if fascia == "entro" else task["points"] / 2 if fascia == "entro_2x" else 0.0
    return pts, ok, {"motivi": motivi, "tempo": fascia, "secondi": round(s, 1)}
