#!/usr/bin/env python3
"""Validazione indipendente: ricalcola i fatti dai file con regex e verifica le domande.
Uso: validate.py [dir]      dir = radice v1.1 (default) oppure v2/ (3 scenari, riconosciuta da MANIFEST.sha256)"""
import hashlib, json, os, re, subprocess, sys, tempfile
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS)
from grade import grade

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SCRIPTS, "..")
errs = []


def chk(name, got, exp):
    ok = got == exp
    print(("OK   " if ok else "FAIL ") + f"{name}: {got}" + ("" if ok else f" (atteso {exp})"))
    if not ok:
        errs.append(name)


def grade_q(q, bad_key="bad_answer"):
    """(ok riferimento, ok risposta sbagliata) per una domanda."""
    if q["kind"] == "tool":
        return grade(q, calls=q["reference_calls"], answer=q.get("reference_answer"))[0], grade(q, calls=q["bad_calls"])[0]
    return grade(q, answer=q["reference_answer"])[0], grade(q, answer=q[bad_key])[0]


# ================================================================ v2
IDS = [f"L{i:02d}" for i in range(1, 12)] + [f"P{i:02d}" for i in range(1, 12)] + [f"U{i:02d}" for i in range(1, 8)]
VERDETTO = ["L05", "L08", "L10", "P03", "P08", "P09"]  # hanno bad_answer_opposto


def v2_files(root):
    out = {}
    for r, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, root)] = open(p, "rb").read()
    return out


def scenario(D, n):
    """Controlli 3-5 di uno scenario; restituisce i valori usati per i vincoli tra scenari."""
    p, pre = os.path.join(D, f"s{n}"), f"s{n} "
    rd = lambda rel: open(os.path.join(p, rel), encoding="utf-8").read()
    F = json.loads(rd("expected_facts.json"))
    log, git, ns = rd("logs/infra.log"), rd("project/git_log.txt"), rd("project/next_steps.md")
    dl = rd("project/decision_log.md")
    alltxt = log + "".join(rd("project/" + f) for f in sorted(os.listdir(os.path.join(p, "project"))))
    H, o, d, s, cb, bk, cm, pf = F["hosts"], F["oom"], F["disk"], F["ssh"], F["certbot"], F["backup"], F["commits"], F["project_facts"]
    e = re.escape
    # --- fatti dal log
    oom = re.findall(rf"^(\S+?)\+02:00 {e(o['host'])} kernel\[0\]: Out of memory: Killed process \d+ \(([\w-]+)\)", log, re.M)
    chk(pre + "oom_count", len(oom), o["count"])
    chk(pre + "oom_times", [x[0] for x in oom], o["times"])
    chk(pre + "oom_proc", {x[1] for x in oom}, {o["process"]})
    ser = [int(x) for x in re.findall(rf"^\S+ {e(d['host'])} disk-monitor\[\d+\]: \w+ {e(d['fs'])} usage (\d+)%", log, re.M)]
    chk(pre + "disk_series", ser, d["series"])
    allfs = re.findall(r"^\S+ (\S+) disk-monitor\[\d+\]: \w+ (\S+) usage (\d+)%", log, re.M)
    others = [int(v) for h, f, v in allfs if (h, f) != (d["host"], d["fs"])]
    chk(pre + "altri_fs_sotto_90", max(others) < 90, True)
    chk(pre + "un_solo_fs_sopra_90", {(h, f) for h, f, v in allfs if int(v) > 90}, {(d["host"], d["fs"])})
    chk(pre + "disk_max", max(ser), d["max"])
    f1 = len(re.findall(r"Failed password .* from <REDACTED-IP-1>", log))
    f2 = len(re.findall(r"Failed password .* from <REDACTED-IP-2>", log))
    chk(pre + "ssh_ip1", f1, s["ip1_failures"])
    chk(pre + "ssh_ip2", f2, s["ip2_failures"])
    chk(pre + "ssh_nessun_pareggio", (f1 != f2, 1 if f1 > f2 else 2), (True, s["top_ip"]))
    acc = re.findall(r"^(\S+?)\+02:00 \S+ sshd\[\d+\]: Accepted \w+ for \S+ from <REDACTED-IP-([12])>", log, re.M)
    chk(pre + "ssh_accepted_da_attaccanti", len(acc), s["success_from_attackers"])
    prima = all(any(t < a_t for t, ip in re.findall(r"^(\S+?)\+02:00 \S+ sshd\[\d+\]: Failed password .* from <REDACTED-IP-([12])>", log, re.M) if ip == a_ip)
                for a_t, a_ip in acc)
    chk(pre + "accepted_dopo_tentativi_falliti", prima, True)
    fails = re.findall(r"certbot\[\d+\]: Renewal failed for (\S+): (\S+) challenge", log)
    chk(pre + "certbot_fail", len(fails), cb["failures"])
    chk(pre + "certbot_dominio_metodo", {(x, y) for x, y in fails}, {(F["domain"], cb["method"])})
    chk(pre + "cert_expiry", set(re.findall(r"expires on (\S+)", log)), {cb["expiry"]})
    bf = re.findall(rf"^(\S+?)\+02:00 {e(bk['host'])} backup-ops\[\d+\]: .*{bk['cause_re']}", log, re.M)
    chk(pre + "backup_failed", bf, [bk["failed_at"]])
    chk(pre + "no_reboot_pve", len(re.findall(rf"{e(H['pve'])} .*(reboot|shutdown|Linux version|Started Proxmox)", log, re.I)), 0)
    lines = log.splitlines()
    fmt = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+02:00 \S+ \S+\[\d+\]: .+")
    chk(pre + "formato_righe", all(fmt.match(l) for l in lines), True)
    chk(pre + "log_ordinato", [l[:19] for l in lines] == sorted(l[:19] for l in lines), True)
    chk(pre + "no_segreti", bool(re.search(r"(password|passwd|token|secret)=\S{4,}", log, re.I) and "<REDACTED>" not in log), False)
    chk(pre + "log_entro_periodo", {l[:10] for l in lines} <= {f"{F['period'][0][:8]}{x:02d}" for x in range(int(F['period'][0][8:]), int(F['period'][1][8:]) + 1)}, True)
    # --- fatti dal progetto
    rows = [l.split(" ", 3) for l in git.strip().splitlines()]
    chk(pre + "commits_total", len(rows), cm["total"])
    chk(pre + "commits_since", sum(1 for r in rows if r[1] >= cm["since_date"]), cm["since"])
    chk(pre + "commits_con_parola", sum(1 for r in rows if re.search(e(cm["word"]), r[3], re.I)), cm["word_count"])
    chk(pre + "last_commit", rows[0][0], cm["last"]["hash"])
    chk(pre + "git_ordinato", [r[1] for r in rows] == sorted((r[1] for r in rows), reverse=True), True)
    sec, cur = {}, None
    for l in ns.splitlines():
        m = re.match(r"## (\w+)", l)
        if m:
            cur = m.group(1)
            sec[cur] = []
        m = re.match(r"- (T-\d+) (.*)", l)
        if m and cur:
            sec[cur].append((m.group(1), m.group(2)))
    nxt = [t for t, _ in sec["Next"]]
    chk(pre + "task_bloccati", [t for t, _ in sec["Blocked"]], pf["blocked"])
    chk(pre + "task_next", nxt, pf["nxt"])
    deps = [x for _, txt in sec["Blocked"] for x in re.findall(r"dipende da (T-\d+)", txt)]
    sblocca = [x for x in deps if x in nxt]
    chk(pre + "sblocca_un_bloccato", sblocca, [pf["unblock"]["task"]] if pf["unblock"] else [])
    if pf["unblock"]:
        chk(pre + "sbloccato", [t for t, txt in sec["Blocked"] if f"dipende da {pf['unblock']['task']}" in txt], [pf["unblock"]["blocked"]])
    pr = [re.search(r"PR #(\d+)", txt).group(1) for t, txt in sec["Doing"] if t == pf["pr_task"] and "PR #" in txt]
    chk(pre + "pr_task", pr, [str(pf["pr"])])
    blk = re.search(rf"## {pf['dec']} .*?(?=\n## |\Z)", dl, re.S).group(0)
    by = re.search(r"SUPERATA da (D-\d+)", blk)
    chk(pre + "decisione_superata_da", by.group(1) if by else None, pf["dec_by"])
    chk(pre + "access_token_min", int(re.search(r"Access token JWT con durata (\d+) minuti", dl).group(1)), pf["token_min"])
    # --- dimensioni
    plen = len(alltxt) - len(log)
    print(f"     {pre}caratteri: log {len(log)}, progetto {plen}, righe log {len(lines)}")
    chk(pre + "log_entro_10%_di_23573", abs(len(log) - 23573) <= 2357, True)
    chk(pre + "progetto_entro_20%_di_3911", abs(plen - 3911) <= 782, True)
    chk(pre + "prompt_max_<=15k_token (car/1.935)", (len(alltxt) / 1.935) <= 15000, True)
    # --- leakage
    for k, rx in F["leak"].items():
        chk(pre + f"no_leak_{k}", [m.group(0) for m in re.finditer(rx, alltxt, re.I)], [])
    # --- domande
    qs = [json.loads(l) for l in open(os.path.join(p, "questions.jsonl"), encoding="utf-8")]
    chk(pre + "n_domande", len(qs), 29)
    chk(pre + "id_domande", [q["id"] for q in qs], IDS)
    chk(pre + "uid/scenario/template", all(q["uid"] == f"s{n}-{q['id']}" and q["scenario"] == n and q["template"] == q["id"] for q in qs), True)
    chk(pre + "context_files_esistono", all(os.path.exists(os.path.join(p, f)) for q in qs for f in q["context_files"]), True)
    top = f"IP-{s['top_ip']}"
    nogo = {"L01": [o["process"]], "L02": [t[11:] for t in o["times"]], "L03": [d["fs"], str(d["max"])],
            "L04": [str(max(f1, f2)), f"REDACTED-{top}"], "L06": [cb["expiry"], cb["method"]], "L07": [str(cb["failures"])],
            "P01": [str(pf["pr"])], "P03": [x for x in [pf["dec_by"]] if x], "P04": [str(pf["token_min"])],
            "P05": [str(cm["since"])], "P06": [cm["last"]["hash"]], "P07": [str(cm["word_count"])],
            "P09": [pf["unblock"]["task"]] if pf["unblock"] else []}
    leak_q = [(q["id"], v) for q in qs for v in nogo.get(q["id"], []) if re.search(rf"(?<![\w-]){e(v)}(?![\w-])", q["question"], re.I)]
    chk(pre + "nessun_valore_risposta_nella_domanda", leak_q, [])
    bad_rows, opp_rows = [], []
    for q in qs:
        okr, okb = grade_q(q)
        if (okr, okb) != (True, False):
            bad_rows.append((q["id"], okr, okb))
        if q["id"] in VERDETTO:
            if "bad_answer_opposto" not in q or grade(q, answer=q["bad_answer_opposto"])[0]:
                opp_rows.append(q["id"])
        elif "bad_answer_opposto" in q:
            opp_rows.append(q["id"])
    chk(pre + "ref passa / bad fallisce (29)", bad_rows, [])
    chk(pre + "bad col verdetto opposto fallisce", opp_rows, [])
    return dict(uids=[q["uid"] for q in qs], ssh1=f1, ssh2=f2, certbot=cb["failures"], disk_max=d["max"], total=cm["total"],
                since=cm["since"], word=cm["word_count"], pr=pf["pr"], token=pf["token_min"], oom_count=o["count"])


def run_v2(D):
    V1 = os.path.abspath(os.path.join(SCRIPTS, ".."))
    print("== 1 determinismo")
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "gen.py"), "--v2", tmp], capture_output=True, text=True)
        chk("gen.py --v2 in cartella temporanea", r.returncode, 0)
        regen = v2_files(tmp)
    cur = v2_files(D)
    chk("file diversi dalla rigenerazione", sorted(k for k in regen if cur.get(k) != regen[k]), [])
    extra = sorted(set(cur) - set(regen))
    if extra:
        print(f"     (info) file extra non generati da gen.py: {extra}")
    man = dict(l.split("  ", 1)[::-1] for l in open(os.path.join(D, "MANIFEST.sha256"), encoding="utf-8").read().splitlines())
    chk("MANIFEST.sha256: hash corretti", sorted(k for k, h in man.items() if hashlib.sha256(cur.get(k, b"")).hexdigest() != h), [])
    chk("MANIFEST.sha256: copre tutti i file generati", sorted(set(regen) - set(man) - {"MANIFEST.sha256"}), [])
    print("== 2 s1 = v1")
    same = lambda a, b: open(a, "rb").read() == open(b, "rb").read()
    rel = ["logs/infra.log", "system_prompt.txt"] + ["project/" + f for f in sorted(os.listdir(os.path.join(V1, "project")))]
    chk("s1 identico ai file v1 (log, progetto, system_prompt)", [x for x in rel if not same(os.path.join(D, "s1", x), os.path.join(V1, x))], [])
    chk("tools.json = v1", same(os.path.join(D, "tools.json"), os.path.join(V1, "tools.json")), True)
    print("== 3-5 scenari")
    S = {n: scenario(D, n) for n in (1, 2, 3)}
    print("== vincoli tra scenari")
    for k in ("ssh1", "ssh2", "certbot", "disk_max", "total", "since", "word", "pr", "token"):
        vals = [S[n][k] for n in (1, 2, 3)]
        chk(f"{k} diverso tra scenari", len(set(vals)) == 3, True)
    print(f"     (info) oom_count: {[S[n]['oom_count'] for n in (1, 2, 3)]} (uguale in s1 e s3 per specifica: cambiano processo, host e domanda)")
    uids = [u for n in (1, 2, 3) for u in S[n]["uids"]]
    chk("uid unici", (len(uids), len(set(uids))), (87, 87))
    qt = json.load(open(os.path.join(D, "question_types.json"), encoding="utf-8"))
    chk("question_types: P09 = collegamento, copre i 29 template", ("P09" in qt["collegamento"], sorted(x for k, v in qt.items() if k != "_doc" for x in v)), (True, sorted(IDS)))
    print("\nRISULTATO:", "TUTTO OK" if not errs else f"{len(errs)} FALLITI: {errs}")
    sys.exit(1 if errs else 0)


if os.path.exists(os.path.join(D, "MANIFEST.sha256")):
    run_v2(D)

# ================================================================ v1.1 (invariato)
rd = lambda p: open(os.path.join(D, p), encoding="utf-8").read()
log, git = rd("logs/infra.log"), rd("project/git_log.txt")
facts = json.loads(rd("expected_facts.json"))
oom = re.findall(r"^(\S+?)\+02:00 ct-db kernel\[0\]: Out of memory: Killed process \d+ \((\w+)\)", log, re.M)
chk("oom_count", len(oom), facts["oom_count"])
chk("oom_times", [o[0] for o in oom], facts["oom_times"])
chk("oom_proc", {o[1] for o in oom}, {facts["oom_process"]})
disk = [int(x) for x in re.findall(r"ct-worker disk-monitor\[\d+\]: \w+ /var/lib/docker usage (\d+)%", log)]
chk("disk_series", disk, facts["worker_disk_series"])
others = [int(x) for x in re.findall(r"(?:ct-db|ct-api) disk-monitor\[\d+\]: \w+ \S+ usage (\d+)%", log)]
chk("altri_fs_sotto_90", max(others) < 90, True)
chk("ssh_ip1", len(re.findall(r"Failed password .* from <REDACTED-IP-1>", log)), facts["ssh_ip1_failures"])
chk("ssh_ip2", len(re.findall(r"Failed password .* from <REDACTED-IP-2>", log)), facts["ssh_ip2_failures"])
chk("ssh_accepted_da_attaccanti", len(re.findall(r"Accepted \w+ for \S+ from <REDACTED-IP-[12]>", log)), 0)
chk("certbot_fail", len(re.findall(r"certbot\[\d+\]: Renewal failed", log)), facts["certbot_failures"])
chk("cert_expiry", set(re.findall(r"expires on (\S+)", log)), {facts["cert_expiry"]})
bf = re.findall(r"^(\S+?)\+02:00 ct-db backup-ops\[\d+\]: rsync: .*Permission denied", log, re.M)
chk("backup_failed", bf, [facts["backup_failed_at"]])
chk("no_reboot_pve", len(re.findall(r"pve-m6 .*(reboot|shutdown|Linux version|Started Proxmox)", log, re.I)), 0)
rows = [l.split() for l in git.strip().splitlines()]
chk("commits_total", len(rows), facts["commits_total"])
chk("commits_since", sum(1 for r in rows if r[1] >= "2026-10-01"), facts["commits_since_2026-10-01"])
chk("export_commits", sum(1 for l in git.splitlines() if re.search("export", l.split(" ", 3)[3], re.I)), facts["export_commits"])
chk("last_commit", rows[0][0], facts["last_commit"]["hash"])
# log ordinato e formato
lines = log.splitlines()
fmt = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+02:00 \S+ \S+\[\d+\]: .+")
chk("formato_righe", all(fmt.match(l) for l in lines), True)
chk("log_ordinato", [l[:19] for l in lines] == sorted(l[:19] for l in lines), True)
chk("no_segreti", bool(re.search(r"(password|passwd|token|secret)=\S{4,}", log, re.I) and not "<REDACTED>" in log), False)
# leakage: nessuna versione Postgres in nessun file di contesto
leak = re.compile(r"postgres(ql)?[ -]?v?\d+(\.\d+)?\b|postgres(ql)?[^\n]{0,20}versi", re.I)
alltxt = log + "".join(rd("project/" + f) for f in os.listdir(os.path.join(D, "project")))
chk("no_leak_versione_postgres", [m.group(0) for m in leak.finditer(alltxt)], [])
chk("no_leak_release_1.0_data", bool(re.search(r"release 1\.0|1\.0\.0", alltxt, re.I)), False)

# domande: riferimento passa, risposta sbagliata fallisce
qs = [json.loads(l) for l in open(os.path.join(D, "questions.jsonl"), encoding="utf-8")]
chk("n_domande", len(qs), 29)
for q in qs:
    if q["kind"] == "tool":
        okr, _ = grade(q, calls=q["reference_calls"], answer=q.get("reference_answer"))
        okb, _ = grade(q, calls=q["bad_calls"])
    else:
        okr, _ = grade(q, answer=q["reference_answer"])
        okb, _ = grade(q, answer=q["bad_answer"])
    chk(f"{q['id']} ref passa / bad fallisce", (okr, okb), (True, False))
    for f in q["context_files"]:
        assert os.path.exists(os.path.join(D, f)), f

# dimensioni
tok = lambda s: len(s) // 4
print(f"\ntoken approssimativi (caratteri/4): log {tok(log)}, progetto {tok(alltxt) - tok(log)}, tutto {tok(alltxt)}")
print("\nRISULTATO:", "TUTTO OK" if not errs else f"{len(errs)} FALLITI: {errs}")
sys.exit(1 if errs else 0)
