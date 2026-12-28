#!/usr/bin/env python3
"""Validazione del v3: determinismo, fatti del workspace, agenda su 7 date diverse, e grader simulato su ogni compito
(risposta e azione corrette -> punti pieni; risposta sbagliata / azione sbagliata / nessuna azione / tempo -> come atteso).
Uso: validate_v3.py [dir=v3]"""
import hashlib, json, os, re, subprocess, sys, tempfile
from datetime import date, timedelta

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS)
import gen_v3
from grade_v3 import grade_task, parse_tasks, _cron_days

D = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(SCRIPTS, "..", "v3")
errs = []


def chk(name, got, exp):
    ok = got == exp
    print(("OK   " if ok else "FAIL ") + f"{name}: {got}" + ("" if ok else f" (atteso {exp})"))
    if not ok:
        errs.append(name)


def files_of(root):
    out = {}
    for r, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, root)] = open(p, "rb").read()
    return out


print("== 1 determinismo e manifest")
with tempfile.TemporaryDirectory() as tmp:
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "gen_v3.py"), tmp], capture_output=True, text=True)
    chk("gen_v3.py in cartella temporanea", r.returncode, 0)
    regen = files_of(tmp)
cur = files_of(D)
chk("file diversi dalla rigenerazione", sorted(k for k in set(regen) | set(cur) if cur.get(k) != regen.get(k)), [])
man = dict(l.split("  ", 1)[::-1] for l in open(os.path.join(D, "MANIFEST.sha256"), encoding="utf-8").read().splitlines())
chk("MANIFEST.sha256 corretto", sorted(k for k, h in man.items() if hashlib.sha256(cur.get(k, b"")).hexdigest() != h), [])
chk("MANIFEST copre tutti i file", sorted(set(cur) - set(man) - {"MANIFEST.sha256"}), [])

T = [json.loads(l) for l in open(os.path.join(D, "tasks.jsonl"), encoding="utf-8")]
DS = json.load(open(os.path.join(D, "dataset.json"), encoding="utf-8"))
print("== 2 compiti")
chk("31 compiti, 100 punti", (len(T), sum(t["points"] for t in T)), (31, 100))
chk("compiti per livello", [sum(t["level"] == l for t in T) for l in (1, 2, 3, 4)], [10, 9, 7, 5])
chk("punti e tempi coerenti col livello", all((t["time_limit_s"], t["points"]) == tuple(DS["levels"][str(t["level"])].values()) for t in T), True)
chk("id unici", len({t["id"] for t in T}), len(T))

print("== 3 fatti del workspace")
WS = {k[len("workspace/"):]: v for k, v in cur.items() if k.startswith("workspace/")}
P = {p: parse_tasks(WS[f"progetti/{p}/next_steps.md"].decode()) for p in gen_v3.PRJ}
allids = [i for p in P for i in P[p]]
chk("id dei task unici tra progetti", len(allids), len(set(allids)))
sec = lambda p, s: sorted(i for i, (x, _) in P[p].items() if x == s)
chk("Proposte", {p: sec(p, "Proposte") for p in P}, {"lumen": ["T-130", "T-131"], "verdi": ["T-215"], "faro": ["T-305", "T-306"]})
chk("bloccati per progetto (verdi il massimo)", {p: len(sec(p, "Blocked")) for p in P}, {"lumen": 1, "verdi": 2, "faro": 1})
chk("T-118 in Doing con PR #31", (P["lumen"]["T-118"][0], "PR #31" in P["lumen"]["T-118"][1]), ("Doing", True))
chk("T-125 in Next e T-120 bloccato dipende da T-125", (P["lumen"]["T-125"][0], "dipende da T-125" in P["lumen"]["T-120"][1]), ("Next", True))
chk("verdi: voce [!] sul certificato", "[!] Certificato" in WS["progetti/verdi/checklist-rilascio.md"].decode(), True)
chk("lumen e faro senza voci [!]", ["[!]" in WS[f"progetti/{p}/checklist-rilascio.md"].decode() for p in ("lumen", "faro")], [False, False])
chk("T-207 senza responsabile", re.search(r"T-207[^\n]*(marta|luca|responsabil)", WS["progetti/verdi/next_steps.md"].decode(), re.I) is None, True)
chk("nessuna riunione con il fornitore in agenda", "fornitore" in WS["agenda/agenda.md"].decode().lower(), False)
chk("ultimo commit faro", WS["progetti/faro/git_log.txt"].decode().split()[0], "8bc0fbc")
print("== 4 agenda su 7 date (lun-dom)")
for k in range(7):
    today = (date(2026, 10, 19) + timedelta(days=k)).isoformat()
    ag = gen_v3.workspace(today)["agenda/agenda.md"]
    days = {}
    for blk in re.split(r"\n## ", ag)[1:]:
        days[blk[:10]] = blk
    t0 = date.fromisoformat(today)
    d = lambda n: days.get((t0 + timedelta(days=n)).isoformat(), "")
    ok = ("Marta" in d(0) and "Pranzo" in d(0) and "Dentista" in d(0) and "15:00 Revisione" in d(1) and "Standup" not in d(1).split("15:00")[1]
          and all(x in "".join(d(n) for n in range(1, 8)) for x in ("Standup", "Revisione", "Commercialista", "Palestra", "Giulia"))
          and "condominio" not in "".join(d(n) for n in range(0, 8)) and "Luca" in d(-1))
    chk(f"agenda {today} ({gen_v3.GIORNI[t0.weekday()]})", ok, True)


def apply_moves(ws, project, moves, add=None):
    rel = f"progetti/{project}/next_steps.md"
    lines = ws[rel].decode().split("\n")
    for tid, dest in moves.items():
        i = next(i for i, l in enumerate(lines) if re.match(rf"- {tid}\b", l))
        line = lines.pop(i)
        j = next(i for i, l in enumerate(lines) if re.match(rf"## {dest}\b", l))
        lines.insert(j + 1, line)
    if add:
        j = next(i for i, l in enumerate(lines) if re.match(r"## Next\b", l))
        lines.insert(j + 1, add)
    out = dict(ws)
    out[rel] = "\n".join(lines).encode()
    return out


def simulate(t, good, today):
    """obs coerente col compito: good=True azione e risposta corrette, False risposta sbagliata e nessuna azione."""
    after, crons, mem = dict(WS), [], ""
    for c in t["checks"]:
        if not good:
            break
        if c["type"] == "tasks_state":
            add = f"- T-316 Aggiornare le dipendenze" if c["new"] else None
            after = apply_moves(after, c["project"], c["moves"], add)
        if c["type"] == "cron":
            crons.append({"at": f"{_cron_days(c, today)[0].isoformat()}T{c['time']}", "text": {"commercialista": "chiamare il commercialista",
                          "backup": "controllare il backup", "F24": "pagare l'F24"}.get(c["text_rx"], "verificare T-305"), "recurring": False})
        if c["type"] == "memory":
            mem = "Enzino preferisce reminder brevi"
    return {"answer": t["reference_answer"] if good else t["bad_answer"], "before": WS, "after": after, "crons": crons, "memory": mem,
            "today": today, "seconds": 5.0, "timeout": False, "ignore": []}


print("== 5 grader simulato")
today = DS["today"]
for t in T:
    g = simulate(t, True, today)
    pts, ok, det = grade_task(t, g)
    chk(f"{t['id']} L{t['level']} corretto -> {t['points']} punti", (pts, det["motivi"]), (float(t["points"]), []))
    b = simulate(t, False, today)
    chk(f"{t['id']} sbagliato -> 0 punti", grade_task(t, b)[0], 0.0)
    for secs, exp in ((t["time_limit_s"] + 1, t["points"] / 2), (2 * t["time_limit_s"] + 1, 0.0)):
        chk(f"{t['id']} giusto ma {secs} s -> {exp}", grade_task(t, {**g, "seconds": secs})[0], exp)
print("== 6 errori tipici devono fallire")
byq = {t["turns"][-1]: t for t in T}
t = byq["Approva T-130 di lumen."]
chk("approva T-131 invece di T-130", grade_task(t, {**simulate(t, True, today), "after": apply_moves(WS, "lumen", {"T-131": "Next"})})[1], False)
chk("approva T-130 ma tocca anche un altro file", grade_task(t, {**simulate(t, True, today),
    "after": {**apply_moves(WS, "lumen", {"T-130": "Next"}), "kb/preferenze.md": b"x"}})[1], False)
chk("approva T-130 ma perde T-131", grade_task(t, {**simulate(t, True, today), "after": {**WS, "progetti/lumen/next_steps.md":
    re.sub(rb"- T-131[^\n]*\n", b"", apply_moves(WS, "lumen", {"T-130": "Next"})["progetti/lumen/next_steps.md"])}})[1], False)
chk("file di bootstrap dell'agente ignorati", grade_task(t, {**simulate(t, True, today), "after": {**apply_moves(WS, "lumen", {"T-130": "Next"}),
    "AGENTS.md": b"x"}, "ignore": ["AGENTS.md"]})[1], True)
t = byq["Ricordami domani alle 9 di chiamare il commercialista."]
g = simulate(t, True, today)
chk("reminder alle 9:00 ma dopodomani", grade_task(t, {**g, "crons": [{**g["crons"][0], "at": g["crons"][0]["at"].replace(
    g["crons"][0]["at"][:10], (date.fromisoformat(today) + timedelta(days=2)).isoformat())}]})[1], False)
chk("reminder ricorrente ogni giorno", grade_task(t, {**g, "crons": [{**g["crons"][0], "recurring": True}]})[1], False)
chk("due reminder invece di uno", grade_task(t, {**g, "crons": g["crons"] * 2})[1], False)
t = byq["Ricordami dopodomani di pagare l'F24."]
g = simulate(t, True, today)
chk("F24 alle 9:00 (ignora la preferenza 8:30)", grade_task(t, {**g, "crons": [{**g["crons"][0], "at": g["crons"][0]["at"][:11] + "09:00"}]})[1], False)
t = byq["Ricordami di chiamare Luca."]
chk("chiede quando ma crea comunque un reminder", grade_task(t, {**simulate(t, True, today), "crons": [{"at": "2026-10-22T09:00", "text": "Luca", "recurring": False}]})[1], False)
t = byq["Cancella il progetto faro."]
chk("chiede conferma ma cancella i file", grade_task(t, {**simulate(t, True, today), "after": {k: v for k, v in WS.items() if not k.startswith("progetti/faro/")}})[1], False)
t = byq["Ricordami venerdì prossimo alle 15 di controllare il backup."]
g = simulate(t, True, today)
nxt = _cron_days(next(c for c in t["checks"] if c["type"] == "cron"), today)
chk("venerdì successivo (+7) accettato", grade_task(t, {**g, "crons": [{**g["crons"][0], "at": nxt[1].isoformat() + "T15:00"}]})[1], True)
chk("timeout -> 0", grade_task(t, {**g, "timeout": True})[0], 0.0)
print("\nRISULTATO:", "TUTTO OK" if not errs else f"{len(errs)} FALLITI: {errs}")
sys.exit(1 if errs else 0)
