#!/usr/bin/env python3
"""Validazione del dataset v2-64k contro il v2 congelato (i fatti del v2 li controlla validate.py).
Uso: validate_64k.py [dir=v2-64k] [v2dir=v2]
Il v2-64k è valido se: si rigenera uguale, ha MANIFEST corretto, e per ogni scenario è il v2 con il solo log allungato:
stessi file di progetto/system_prompt/expected_facts, stesse domande (solo dataset.json "ids"), log v2 = sottosequenza del log lungo,
righe aggiunte solo di rumore già presente nel v2 (healthcheck nginx, richieste API 200), prompt entro il contesto."""
import hashlib, json, os, re, subprocess, sys, tempfile
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS)
from grade import grade

ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
D = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "v2-64k")
V2 = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(ROOT, "v2")
CAR_TOK, MAX_TOKENS = 1.935, 8192  # come validate.py (car/token sui log) e run_v2.py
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


def is_subseq(small, big):
    it = iter(big)
    return all(any(x == y for y in it) for x in small)


NOISE = re.compile(r": (200 GET /healthz upstream=\S+ \d+ms|(GET|POST) \S+ 200 \d+ms)$")
# senza timestamp (25 car.), durata e metodo: nel v2 metodo e path si scelgono a caso in modo indipendente
norm = lambda l: re.sub(r": (GET|POST) ", ": M ", re.sub(r"\d+ms$", "Nms", l[25:]))

print("== 1 determinismo e manifest")
with tempfile.TemporaryDirectory() as tmp:
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "gen.py"), "--v2-64k", tmp], capture_output=True, text=True)
    chk("gen.py --v2-64k in cartella temporanea", r.returncode, 0)
    regen = files_of(tmp)
cur = files_of(D)
chk("file diversi dalla rigenerazione", sorted(k for k in set(regen) | set(cur) if cur.get(k) != regen.get(k)), [])
man = dict(l.split("  ", 1)[::-1] for l in open(os.path.join(D, "MANIFEST.sha256"), encoding="utf-8").read().splitlines())
chk("MANIFEST.sha256: hash corretti", sorted(k for k, h in man.items() if hashlib.sha256(cur.get(k, b"")).hexdigest() != h), [])
chk("MANIFEST.sha256: copre tutti i file", sorted(set(cur) - set(man) - {"MANIFEST.sha256"}), [])
for f in ("tools.json", "question_types.json"):
    chk(f"{f} = v2", cur.get(f) == open(os.path.join(V2, f), "rb").read(), True)
DS = json.loads(cur["dataset.json"])
CTX, IDS = DS["ctx"], DS["ids"]
print(f"     ctx {CTX}, domande per scenario {len(IDS)}: {' '.join(IDS)}")

uids = []
for n in (1, 2, 3):
    print(f"== scenario s{n}")
    p, p2, pre = os.path.join(D, f"s{n}"), os.path.join(V2, f"s{n}"), f"s{n} "
    rd = lambda base, rel: open(os.path.join(base, rel), encoding="utf-8").read()
    same = ["system_prompt.txt", "expected_facts.json"] + ["project/" + f for f in sorted(os.listdir(os.path.join(p2, "project")))]
    chk(pre + "file uguali al v2 (progetto, system_prompt, expected_facts)", [x for x in same if rd(p, x) != rd(p2, x)], [])
    chk(pre + "nessun file in più o in meno", sorted(os.listdir(os.path.join(p, "project"))), sorted(os.listdir(os.path.join(p2, "project"))))
    q2 = [l for l in rd(p2, "questions.jsonl").splitlines() if json.loads(l)["id"] in IDS]
    q64 = rd(p, "questions.jsonl").splitlines()
    chk(pre + "domande = righe v2 di dataset.ids (byte per byte)", q64 == q2, True)
    qs = [json.loads(l) for l in q64]
    chk(pre + "id domande", [q["id"] for q in qs], IDS)
    uids += [q["uid"] for q in qs]
    # --- log
    log, log2 = rd(p, "logs/infra.log"), rd(p2, "logs/infra.log")
    L, L2 = log.splitlines(), log2.splitlines()
    chk(pre + "log v2 = sottosequenza del log lungo", is_subseq(L2, L), True)
    chk(pre + "righe aggiunte = righe lunghe - righe v2", len(L) - len(L2) > 0, True)
    known = {norm(l) for l in L2 if NOISE.search(l)}
    c2 = {}
    for l in L2:
        c2[l] = c2.get(l, 0) + 1
    added = []
    for l in L:
        if c2.get(l, 0):
            c2[l] -= 1
        else:
            added.append(l)
    bad = [l for l in added if not (NOISE.search(l) and norm(l) in known)]
    chk(pre + f"righe aggiunte ({len(added)}) solo rumore già presente nel v2", bad[:3], [])
    fmt = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+02:00 \S+ \S+\[\d+\]: .+")
    chk(pre + "formato_righe", all(fmt.match(l) for l in L), True)
    chk(pre + "log_ordinato", [l[:19] for l in L] == sorted(l[:19] for l in L), True)
    chk(pre + "giorni del log lungo = giorni del v2", {l[:10] for l in L}, {l[:10] for l in L2})
    chk(pre + "ultimo evento non oltre il v2", max(l[:19] for l in L) <= max(l[:19] for l in L2), True)
    # --- leakage e dimensioni
    F = json.loads(rd(p, "expected_facts.json"))
    proj = "".join(rd(p, "project/" + f) for f in sorted(os.listdir(os.path.join(p, "project"))))
    for k, rx in F["leak"].items():
        chk(pre + f"no_leak_{k}", [m.group(0) for m in re.finditer(rx, log + proj, re.I)], [])
    print(f"     {pre}caratteri: log {len(log)} (v2 {len(log2)}), righe {len(L)} (v2 {len(L2)}), stima log {len(log) / CAR_TOK:.0f} token")
    chk(pre + "log tra 30k e 45k token (stima)", 30000 <= len(log) / CAR_TOK <= 45000, True)
    big = max(sum(len(rd(p, f)) for f in q["context_files"]) + len(q["question"]) for q in qs)
    chk(pre + f"prompt max ({big / CAR_TOK:.0f} token) + {MAX_TOKENS} risposta < ctx {CTX}", big / CAR_TOK + MAX_TOKENS < CTX * 0.95, True)
    # --- grading: riferimento passa, risposta sbagliata no
    badq = [q["id"] for q in qs if (grade(q, answer=q["reference_answer"])[0], grade(q, answer=q["bad_answer"])[0]) != (True, False)]
    chk(pre + "ref passa / bad fallisce", badq, [])
chk("uid unici", (len(uids), len(set(uids))), (3 * len(IDS), 3 * len(IDS)))
print("\nRISULTATO:", "TUTTO OK" if not errs else f"{len(errs)} FALLITI: {errs}")
sys.exit(1 if errs else 0)
