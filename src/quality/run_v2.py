#!/usr/bin/env python3
"""Runner v2: UN run = una configurazione (modello + ragionamento + ripetizione) di v2/models.json su 87 domande (3 scenari).
Avvia e ferma da solo llama-server (~/bench/serve.sh, ctx 24576, 1 slot), manda le domande in ordine fisso s1,s2,s3,
scrive ogni risposta su disco appena arriva (append + flush + fsync). Solo libreria standard. Stampa tutto a schermo
(e lo copia in <label>.r<rep>.console.log). Il runner v1 (run_eval.py) non si tocca.

Uso: run_v2.py <label> [--rep N] [--resume] [--only s2-L05,s3-P09] [--no-server --url URL] [--dry-run]
     run_v2.py <label|all> [--rep N] --regrade [--dry-run]
--resume    rifà solo le righe mancanti o in errore, e solo se params_hash è identico (altrimenti rifiuta).
--only      prove: scrive in <label>.r<rep>.only-<data>.jsonl, non tocca mai il run ufficiale.
--no-server usa un server già avviato su --url (collaudo e prove): il run NON è ufficiale.
--dry-run   fa i controlli e stampa le richieste che manderebbe, senza server né file di risultati.
--regrade   senza server: ricalcola ok/detail con il grade.py attuale (dopo una correzione approvata), stampa le righe che cambiano.
--models / --results-dir servono ai test (default: v2/models.json e results/v2).
--dataset   cartella del dataset (default v2). Se contiene dataset.json (es. v2-64k) il contesto viene da lì, i controlli
            usano validate_64k.py e "dataset"/"n_ctx" entrano in params; per il v2 params resta identico a prima.
Errori: 3 di fila fermano il run (server morto/OOM); nessun retry silenzioso; troncata (finish=length) = FAIL.
Uscita: 0 ok, 1 errore, 2 controlli preliminari falliti, 3 stop per 3 errori di fila, 130/143 Ctrl-C/SIGTERM."""
import argparse, csv, glob, hashlib, io, json, os, platform, re, signal, subprocess, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.abspath(os.path.join(HERE, ".."))
V2 = os.path.join(D, "v2")
sys.path.insert(0, HERE)
from grade import grade
from toolsim import tool_result, TOOL_RESULT

HOME = os.path.expanduser("~")
SERVE = os.path.join(HOME, "bench", "serve.sh")
MANIFEST_LOG = os.path.join(HOME, "bench", "manifest.log")
MODELS_SHA = os.path.join(HOME, "bench", "models.sha256")
MODELS_DIR = os.path.join(HOME, "models")
LLAMA_DIR = os.path.join(HOME, "llama.cpp")
URL_DEFAULT = "http://127.0.0.1:8080"  # porta fissa di serve.sh
CTX, MAX_TOKENS, SEED_BASE, TOOL_TURNS = 24576, 8192, 1000, 4
DATASET = "v2"  # cambiano solo con --dataset (main)
REQ_TIMEOUT, HEALTH_TIMEOUT, MAX_ERR_STREAK = 1800, 300, 3
SKILLS = ["extract", "reason", "honesty", "tool"]
RESERVED = {"seed", "max_tokens", "messages", "tools", "stream"}  # non ammessi in sampling/request_extra
LLAMA_RX = "llama-(server|bench|cli)"


# ---------------------------------------------------------------- stampa e segnali
class Tee:
    """stdout -> schermo + file di console. Prima di attach() le righe restano in memoria (i controlli
    preliminari non scrivono nulla su disco se falliscono)."""
    def __init__(self):
        self.out, self.f, self.buf = sys.__stdout__, None, []

    def write(self, s):
        self.out.write(s)
        if self.f:
            self.f.write(s)
            self.f.flush()
        else:
            self.buf.append(s)

    def flush(self):
        self.out.flush()

    def attach(self, path):
        self.f = open(path, "a", encoding="utf-8")
        self.f.write("".join(self.buf))
        self.f.flush()
        self.buf = []

    def detach(self):
        if self.f:
            self.f.close()
        self.f = None


class Interrotto(BaseException):
    """Ctrl-C / SIGTERM / SIGHUP: BaseException, così nessun 'except Exception' lo inghiotte."""
    def __init__(self, sig):
        self.sig = sig


def _handler(sig, frm):
    raise Interrotto(sig)


def install_signals():
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, _handler)


def ignore_signals():  # durante la pulizia: un secondo Ctrl-C non deve lasciare il server acceso
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)


# ---------------------------------------------------------------- file e hash
def sha_file(p, progress=False):
    h, n, tot = hashlib.sha256(), 0, os.path.getsize(p)
    with open(p, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h.update(b)
            n += len(b)
            if progress and n % (2 << 30) < (8 << 20):
                print(f"   ... {n >> 20} / {tot >> 20} MiB", flush=True)
    return h.hexdigest()


def gguf_sha(path, cache_path):
    """sha256 del gguf con cache (path + size + mtime) accanto ai risultati: 17 GB richiedono minuti."""
    st = os.stat(path)
    key = {"size": st.st_size, "mtime_ns": st.st_mtime_ns}
    try:
        cache = json.loads(rd(cache_path))
    except Exception:
        cache = {}
    e = cache.get(path)
    if e and e.get("size") == key["size"] and e.get("mtime_ns") == key["mtime_ns"]:
        print(f"   sha256 del gguf dalla cache ({os.path.basename(cache_path)})")
        return e["sha256"]
    print(f"   calcolo sha256 di {os.path.basename(path)} ({st.st_size >> 20} MiB): ci vuole qualche minuto, poi resta in cache", flush=True)
    t0 = time.time()
    s = sha_file(path, progress=True)
    print(f"   fatto in {time.time() - t0:.0f}s")
    cache[path] = {**key, "sha256": s}
    atomic_write(cache_path, json.dumps(cache, indent=1))
    return s


def rd(path, mode="r"):
    """Contenuto di un file (chiuso subito)."""
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8", "errors": "replace"})) as f:
        return f.read()


def atomic_write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)  # results/v2 può non esistere ancora
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_rows(path):
    """Righe di un .jsonl. Una riga finale troncata (kill durante la scrittura) viene scartata e segnalata; altrove è un errore."""
    rows, lines = [], rd(path).split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for i, l in enumerate(lines):
        try:
            rows.append(json.loads(l))
        except ValueError:
            if i == len(lines) - 1:
                print(f"ATTENZIONE: ultima riga di {os.path.basename(path)} troncata, scartata")
                continue
            raise SystemExit(f"{path}: riga {i + 1} non è JSON valido; file corrotto, non lo tocco")
    return rows


def append_row(f, row):
    f.write(json.dumps(row, ensure_ascii=False) + "\n")
    f.flush()
    os.fsync(f.fileno())


def write_rows(path, rows):
    atomic_write(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


# ---------------------------------------------------------------- dataset, parametri, richieste
def load_dataset(v2dir=V2):
    """Domande ordinate s1, s2, s3 e per id; tools comuni."""
    qs = []
    for n in (1, 2, 3):
        sc = os.path.join(v2dir, f"s{n}")
        system = rd(os.path.join(sc, "system_prompt.txt")).strip()
        for l in rd(os.path.join(sc, "questions.jsonl")).split("\n"):
            if not l.strip():
                continue
            q = json.loads(l)
            q["_sc"], q["_sys"] = sc, system
            qs.append(q)
    qs.sort(key=lambda q: (q["scenario"], q["id"]))
    tools = json.loads(rd(os.path.join(v2dir, "tools.json")))
    return qs, tools


def build_payload(q, entry, rep, tools):
    """Sampling + seed + max_tokens + request_extra; cache_prompt resta quello di default del server."""
    ctx = ""
    for f in q["context_files"]:
        ctx += f"=== {f} ===\n{rd(os.path.join(q['_sc'], f))}\n"
    user = (ctx + "\n" if ctx else "") + q["question"]
    p = {"messages": [{"role": "system", "content": q["_sys"]}, {"role": "user", "content": user}]}
    p.update(entry.get("sampling") or {})
    p.update({"seed": SEED_BASE + rep, "max_tokens": MAX_TOKENS})
    p.update(entry.get("request_extra") or {})
    if q["kind"] == "tool":
        p["tools"] = tools
    return p


def params_components(entry, rep, gsha, v2dir=V2):
    """Tutto ciò che, se cambia, rende non confrontabili le righe di un run."""
    sh = lambda p: sha_file(p)
    comp = {"gguf_sha256": gsha, "sampling": entry.get("sampling"), "seed": SEED_BASE + rep, "max_tokens": MAX_TOKENS,
            "request_extra": entry.get("request_extra") or {}, "server_args": entry.get("server_args") or [],
            "manifest_sha256": sh(os.path.join(v2dir, "MANIFEST.sha256")), "grade_sha256": sh(os.path.join(HERE, "grade.py")),
            "run_v2_sha256": sh(os.path.abspath(__file__)), "toolsim_sha256": sh(os.path.join(HERE, "toolsim.py"))}
    if DATASET != "v2":
        comp.update({"dataset": DATASET, "n_ctx": CTX})
    return comp


def params_hash(comp):
    return hashlib.sha256(json.dumps(comp, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def http_err(e):
    """Testo completo dell'errore: per HTTPError include il corpo della risposta del server."""
    if isinstance(e, urllib.error.HTTPError):
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return f"HTTP {e.code}: {body[:2000]}"
    return f"{type(e).__name__}: {e}"


def post(url, payload):
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(payload).encode(), {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=REQ_TIMEOUT) as r:
        d = json.load(r)
    return d, time.time() - t0


def get_json(url, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


strip_think = lambda s: re.sub(r"<think>.*?</think>", "", s or "", flags=re.S).strip()


def run_q(q, payload, url):
    """Una domanda; per le tool task continua finché il modello smette di chiamare tool (max TOOL_TURNS turni)."""
    p = dict(payload)
    p["messages"] = list(payload["messages"])
    turns, calls, dt = [], [], 0.0
    for t in range(TOOL_TURNS if q["kind"] == "tool" else 1):
        d, x = post(url, p)
        dt += x
        turns.append(d)
        m = d["choices"][0]["message"]
        tcs = m.get("tool_calls") or []
        n0 = len(calls)
        for tc in tcs:
            a = tc["function"].get("arguments")
            try:
                args = a if isinstance(a, dict) else json.loads(a or "{}")
            except Exception:
                args = {"_invalid_json": a}
            calls.append({"name": tc["function"]["name"], "arguments": args, "turn": t})
        if not tcs:
            break
        p["messages"].append({"role": "assistant", "content": m.get("content") or "", "tool_calls": tcs})
        for i, tc in enumerate(tcs):
            res = tool_result(tc["function"]["name"], calls[n0 + i]["arguments"], q["_sc"])
            p["messages"].append({"role": "tool", "tool_call_id": tc.get("id") or f"call_{t}_{i}",
                                  "content": json.dumps(res, ensure_ascii=False)})
    return turns, calls, dt


TKEYS = ("prompt_n", "cache_n", "predicted_n", "prompt_ms", "predicted_ms")


def make_row(q, rep, phash, turns, calls, dt, err=""):
    base = {"uid": q["uid"], "scenario": q["scenario"], "template": q["template"], "id": q["id"], "kind": q["kind"],
            "skill": q["skill"], "rep": rep}
    if err:
        return {**base, "ok": 0, "detail": {}, "answer": "", "calls": [], "finish": "", "turns": 0, "raw_turns": [],
                "reasoning_content": "", "usage": {}, "timings": {}, "seconds": round(dt, 1), "error": err, "params_hash": phash}
    msgs = [x["choices"][0]["message"] for x in turns]
    text = strip_think(" ".join(strip_think(m.get("content")) for m in msgs))
    fins = [x["choices"][0].get("finish_reason") for x in turns]
    finish = "length" if "length" in fins else fins[-1]  # una qualunque troncata = troncata
    ok, det = grade(q, answer=text, calls=[{k: c[k] for k in ("name", "arguments")} for c in calls], finish=finish)
    usage = {k: sum((x.get("usage") or {}).get(k, 0) for x in turns) for k in ("prompt_tokens", "completion_tokens")}
    tms = [x.get("timings") or {} for x in turns]
    timings = {k: round(sum(t.get(k, 0) or 0 for t in tms), 3) for k in TKEYS}
    timings.update({"prompt_per_second": tms[-1].get("prompt_per_second", 0), "predicted_per_second": tms[-1].get("predicted_per_second", 0)})
    return {**base, "ok": int(ok), "detail": det, "answer": text, "calls": calls, "finish": finish, "turns": len(turns),
            "raw_turns": msgs, "reasoning_content": "\n".join(m.get("reasoning_content") or "" for m in msgs).strip(),
            "usage": usage, "timings": timings, "timings_turns": tms, "seconds": round(dt, 1), "error": "", "params_hash": phash}


# ---------------------------------------------------------------- totali e summary
def totals(rows):
    ok = sum(r["ok"] for r in rows)
    t = {"n": len(rows), "ok": ok, "errors": sum(1 for r in rows if r.get("error")),
         "truncated": sum(1 for r in rows if r.get("finish") == "length"),
         "seconds": round(sum(r.get("seconds") or 0 for r in rows)),
         "tok_in": sum((r.get("usage") or {}).get("prompt_tokens", 0) for r in rows),
         "tok_out": sum((r.get("usage") or {}).get("completion_tokens", 0) for r in rows)}
    t["by_skill"] = {s: [sum(r["ok"] for r in rows if r["skill"] == s), sum(1 for r in rows if r["skill"] == s)] for s in SKILLS}
    t["by_scenario"] = {str(n): [sum(r["ok"] for r in rows if r["scenario"] == n), sum(1 for r in rows if r["scenario"] == n)] for n in (1, 2, 3)}
    return t


def write_summary(rdir, label, rep, meta):
    """results/v2/summary.csv: una riga per (label, rep), solo run completi."""
    t = meta["totals"]
    sp = os.path.join(rdir, "summary.csv")
    cols = (["label", "rep", "ok", "n"] + [f"s{n}_{x}" for n in (1, 2, 3) for x in ("ok", "n")]
            + [f"{s}_{x}" for s in SKILLS for x in ("ok", "n")] + ["truncated", "errors", "seconds", "tok_in", "tok_out", "official", "n_ctx", "date"])
    row = ([label, rep, t["ok"], t["n"]] + [v for n in "123" for v in t["by_scenario"][n]] + [v for s in SKILLS for v in t["by_skill"][s]]
           + [t["truncated"], t["errors"], t["seconds"], t["tok_in"], t["tok_out"], str(bool(meta.get("official"))).lower(),
              (meta.get("server") or {}).get("n_ctx"), (meta.get("start") or "")[:10]])
    prev = []
    if os.path.exists(sp):
        prev = [r for r in csv.reader(rd(sp).splitlines())][1:]
    prev = [r for r in prev if r and not (r[0] == label and r[1] == str(rep))]
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(cols)
    wr.writerows(prev)
    wr.writerow(row)
    atomic_write(sp, buf.getvalue())
    print(f"scritto: summary.csv ({label} r{rep})")


# ---------------------------------------------------------------- server gestito
class Srv:
    def __init__(self, proc):
        self.proc, self.pgid, self.llama_pid, self.cmdline = proc, proc.pid, None, None  # start_new_session: pgid = pid


def pgrep(pattern="llama-server"):
    r = subprocess.run(["pgrep", "-x", pattern], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def find_llama(pgid):
    """pid del llama-server del NOSTRO process group (mai pkill -f: si uccide solo un pid noto)."""
    for pid in pgrep("llama-server"):
        try:
            if os.getpgid(pid) == pgid:
                return pid
        except ProcessLookupError:
            pass
    return None


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return rd(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()[0] != "Z"
    except (ProcessLookupError, FileNotFoundError):
        return False


def launch(cmd, console_path, env=None):
    """Avvia il comando in un NUOVO process group con stdout/stderr su un file di console."""
    f = open(console_path, "ab")
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True,
                                env=env if env is not None else os.environ.copy())
    finally:
        f.close()
    return Srv(proc)


def wait_ready(srv, url, console_path, timeout=HEALTH_TIMEOUT):
    """Attende /health 200; esce subito se serve.sh muore; poi legge il pid di llama-server."""
    t0, last = time.time(), ""
    while time.time() - t0 < timeout:
        if srv.proc.poll() is not None:
            tail = rd(console_path)[-1500:]
            raise RuntimeError(f"serve.sh uscito con codice {srv.proc.returncode} prima di /health. Console:\n{tail}")
        try:
            with urllib.request.urlopen(url + "/health", timeout=5) as r:
                if r.status == 200:
                    break
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(2)
    else:
        raise RuntimeError(f"/health non pronto dopo {timeout}s (ultimo errore: {last})")
    for _ in range(20):
        srv.llama_pid = find_llama(srv.pgid)
        if srv.llama_pid:
            break
        time.sleep(0.5)
    if not srv.llama_pid:
        raise RuntimeError("llama-server non trovato nel process group avviato (pgrep -x llama-server)")
    try:
        srv.cmdline = [x for x in rd(f"/proc/{srv.llama_pid}/cmdline", "rb").decode(errors="replace").split("\0") if x]
    except OSError:
        srv.cmdline = None
    print(f"server pronto in {time.time() - t0:.0f}s: pid llama-server {srv.llama_pid}, process group {srv.pgid}")


def stop_server(srv, grace=60):
    """kill <pid llama-server> (SIGTERM), attende l'uscita; solo se resta qualcosa, SIGTERM/SIGKILL al nostro process group.
    Poi controlla che non resti nessun llama-*. Restituisce la lista dei pid residui."""
    if srv is None:
        return []
    llama = srv.llama_pid or find_llama(srv.pgid)
    if llama and pid_alive(llama):
        print(f"stop server: kill {llama}")
        try:
            os.kill(llama, signal.SIGTERM)
        except ProcessLookupError:
            pass
        t0 = time.time()
        while pid_alive(llama) and time.time() - t0 < grace:
            time.sleep(0.5)
        if pid_alive(llama):
            print(f"llama-server {llama} non esce dopo {grace}s: SIGKILL")
            try:
                os.kill(llama, signal.SIGKILL)
            except ProcessLookupError:
                pass
    try:
        srv.proc.wait(timeout=30)  # serve.sh e tee finiscono da soli quando llama-server muore
    except subprocess.TimeoutExpired:
        for sig, w in ((signal.SIGTERM, 10), (signal.SIGKILL, 10)):
            try:
                os.killpg(srv.pgid, sig)
            except ProcessLookupError:
                break
            try:
                srv.proc.wait(timeout=w)
                break
            except subprocess.TimeoutExpired:
                continue
    # chi riceve SIGTERM dal gruppo può metterci qualche secondo a uscire: attendere prima di dichiarare residui
    t0 = time.time()
    while find_llama(srv.pgid) and time.time() - t0 < 30:
        time.sleep(0.5)
    left = []
    for _ in range(20):
        left = []
        for pat in ("llama-server", "llama-bench", "llama-cli"):
            left += pgrep(pat)
        if not left:
            break
        time.sleep(0.5)
    return left


# ---------------------------------------------------------------- controlli preliminari
def read_models_sha(p=MODELS_SHA):
    out = {}
    for l in rd(p).splitlines():
        parts = l.split()
        if len(parts) == 2:
            out[parts[1].lstrip("*")] = parts[0]
    return out


def check_args_entry(entry):
    errs = []
    for k in ("sampling", "request_extra"):
        bad = RESERVED & set((entry.get(k) or {}).keys())
        if bad:
            errs.append(f"{k} contiene chiavi riservate al runner: {sorted(bad)}")
    return errs


def prechecks(a, entry, models_path, outp, results_dir):
    """Tutti i controlli del punto 1 della specifica; restituisce (errori, gguf_sha_verificato|None). Non scrive nulla."""
    errs, gsha = [], None
    chk = lambda ok, msg: (print(("OK   " if ok else "FAIL ") + msg), None if ok else errs.append(msg))
    chk(entry is not None, f"voce '{a.label}' in {os.path.basename(models_path)}")
    if entry is None:
        return errs, None
    chk(a.rep in entry.get("reps", [0]), f"rep {a.rep} tra le ripetizioni previste {entry.get('reps')}")
    bad = check_args_entry(entry)
    chk(not bad, "sampling/request_extra senza chiavi riservate" + (f": {bad}" if bad else ""))
    if entry.get("sampling") is None:
        if a.no_server:
            print("ATTENZIONE: sampling null, con --no-server si usano i default del server (run non ufficiale)")
        else:
            chk(False, f"sampling null per '{a.label}': va compilato in models.json (con sampling_source) prima di lanciare il run; "
                       "usa --no-server per prove senza sampling")
            return errs, None  # inutile calcolare lo sha256 di 17 GB
    gguf = os.path.join(MODELS_DIR, entry["gguf"])
    if not a.no_server:
        if not os.path.exists(gguf):
            chk(False, f"gguf presente: {gguf}")
            return errs, None
        ref = read_models_sha().get(entry["gguf"])
        chk(ref is not None and ref == entry.get("sha256"), f"sha256 in models.json = models.sha256 per {entry['gguf']}")
        gsha = gguf_sha(gguf, os.path.join(results_dir, ".gguf_sha256.json"))
        chk(gsha == ref, f"sha256 del file gguf = models.sha256 ({gsha[:16]})")
        chk(os.path.exists(SERVE), f"serve.sh presente: {SERVE}")
        r = subprocess.run(["pgrep", "-a", "-x", LLAMA_RX], capture_output=True, text=True)
        chk(not r.stdout.strip(), "nessun llama-* attivo" + (f": {r.stdout.strip()}" if r.stdout.strip() else ""))
    val = ["validate.py", V2] if DATASET == "v2" else ["validate_64k.py", V2, os.path.join(D, "v2")]
    r = subprocess.run([sys.executable, os.path.join(HERE, val[0])] + val[1:], capture_output=True, text=True)
    chk(r.returncode == 0 and "TUTTO OK" in r.stdout, f"{val[0]} {DATASET}/ TUTTO OK" + ("" if r.returncode == 0 else "\n" + r.stdout[-1500:]))
    man = [l.split("  ", 1) for l in rd(os.path.join(V2, "MANIFEST.sha256")).splitlines() if l.strip()]
    badm = [p for h, p in man if not os.path.exists(os.path.join(V2, p)) or sha_file(os.path.join(V2, p)) != h]
    chk(not badm, f"{DATASET}/MANIFEST.sha256 corretto ({len(man)} file)" + (f": diversi {badm[:5]}" if badm else ""))
    return errs, gsha


# ---------------------------------------------------------------- regrade
def regrade_one(label, rep, rdir, qs, dry):
    base = os.path.join(rdir, f"{label}.r{rep}")
    jp, mp = base + ".jsonl", base + ".meta.json"
    if not (os.path.exists(jp) and os.path.exists(mp)):
        print(f"{label} r{rep}: manca jsonl o meta, salto")
        return 1
    byuid = {q["uid"]: q for q in qs}
    rows, meta = read_rows(jp), json.loads(rd(mp))
    old_tot, changed = sum(r["ok"] for r in rows), []
    for r in rows:
        if r.get("error"):
            continue
        ok, det = grade(byuid[r["uid"]], answer=r["answer"], calls=[{k: c[k] for k in ("name", "arguments")} for c in r["calls"]], finish=r.get("finish"))
        if int(ok) != r["ok"]:
            print(f"rigradua {r['uid']}: {r['ok']} -> {int(ok)}, {'; '.join(det.get('motivi', [])) or '-'}")
            changed.append(r["uid"])
        r["ok"], r["detail"] = int(ok), det
    new_tot = sum(r["ok"] for r in rows)
    print(f"{label} r{rep}: {old_tot} -> {new_tot} su {len(rows)} ({len(changed)} righe cambiate)")
    if dry:
        print("[dry-run] nessun file scritto")
        return 0
    comp = meta.get("params")
    if not comp:
        print("meta senza params: non posso ricalcolare params_hash, rifiuto")
        return 1
    if comp.get("dataset", "v2") != DATASET:
        print(f"run fatto sul dataset {comp.get('dataset', 'v2')}, non {DATASET}: usa --dataset {comp.get('dataset', 'v2')}, rifiuto")
        return 1
    old_hash = params_hash(comp)
    comp = {**comp, "manifest_sha256": sha_file(os.path.join(V2, "MANIFEST.sha256")), "grade_sha256": sha_file(os.path.join(HERE, "grade.py"))}
    ph = params_hash(comp)
    for r in rows:
        r["params_hash"] = ph
    write_rows(jp, rows)
    meta.setdefault("regrades", []).append({"date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "from_total": old_tot, "to_total": new_tot,
                                            "changed": changed, "params_hash_old": old_hash, "params_hash_new": ph})
    meta["params"], meta["params_hash"], meta["totals"] = comp, ph, totals(rows)
    atomic_write(mp, json.dumps(meta, ensure_ascii=False, indent=1))
    print(f"scritto: {os.path.basename(jp)}, {os.path.basename(mp)}")
    if meta.get("complete"):
        write_summary(rdir, label, rep, meta)
    return 0


# ---------------------------------------------------------------- main
def parse(argv):
    ap = argparse.ArgumentParser(description="Runner v2 (vedi docstring)")
    ap.add_argument("label")
    ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-server", action="store_true")
    ap.add_argument("--url", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--regrade", action="store_true")
    ap.add_argument("--models", default=os.path.join(V2, "models.json"))
    ap.add_argument("--results-dir", default=os.path.join(D, "results", "v2"))
    ap.add_argument("--dataset", default="v2")
    a = ap.parse_args(argv)
    if a.no_server != bool(a.url):
        ap.error("--no-server e --url vanno insieme (senza --no-server il server è quello avviato da serve.sh, porta 8080)")
    if a.only and a.resume:
        ap.error("--only e --resume sono incompatibili (--only scrive un file separato)")
    if a.regrade and (a.resume or a.only or a.no_server):
        ap.error("--regrade non si combina con --resume/--only/--no-server")
    return a


def main(argv=None):
    a = parse(argv)
    tee = Tee()
    sys.stdout = tee
    install_signals()
    rdir = os.path.abspath(a.results_dir)
    global V2, CTX, DATASET
    if a.dataset != "v2":
        DATASET, V2 = a.dataset, os.path.join(D, a.dataset)
        CTX = json.loads(rd(os.path.join(V2, "dataset.json")))["ctx"]
    qs, tools = load_dataset(V2)
    if a.regrade:
        if a.label == "all":
            todo = sorted(re.match(r"(.+)\.r(\d+)\.jsonl$", os.path.basename(p)).groups() for p in glob.glob(os.path.join(rdir, "*.r[0-9]*.jsonl"))
                          if ".only-" not in p)
        else:
            todo = [(a.label, str(a.rep))]
        rc = 0
        for label, rep in todo:
            if not a.dry_run:
                tee.attach(os.path.join(rdir, f"{label}.r{rep}.regrade.console.log"))
            rc |= regrade_one(label, int(rep), rdir, qs, a.dry_run)
            tee.detach()
        return rc

    # --- controlli preliminari (tutti, altrimenti esce senza fare nulla)
    models_path = os.path.abspath(a.models)
    entry = next((e for e in json.loads(rd(models_path)) if e["label"] == a.label), None)
    only = [u for u in a.only.split(",") if u] if a.only else []
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = os.path.join(rdir, f"{a.label}.r{a.rep}")
    run_base = base + (f".only-{stamp}" if only else "")
    outp = run_base + ".jsonl"
    print(f"== controlli preliminari: {a.label} rep {a.rep}")
    errs, gsha = prechecks(a, entry, models_path, outp, rdir)
    byuid = {q["uid"]: q for q in qs}
    if only and entry is not None:
        unk = [u for u in only if u not in byuid]
        if unk:
            errs.append(f"--only: uid sconosciuti {unk}")
            print(f"FAIL --only: uid sconosciuti {unk}")
    comp = ph = None
    old_rows, prev_err, meta_old = [], [], {}
    if entry is not None and not errs:
        comp = params_components(entry, a.rep, gsha if gsha else entry["sha256"], V2)
        ph = params_hash(comp)
        if a.resume:
            if not os.path.exists(outp):
                errs.append(f"--resume: {os.path.basename(outp)} non esiste")
                print(f"FAIL --resume: {os.path.basename(outp)} non esiste")
            else:
                old_rows = read_rows(outp)
                try:
                    meta_old = json.loads(rd(base + ".meta.json"))
                except Exception:
                    meta_old = {}
                foreign = [r["uid"] for r in old_rows if r.get("params_hash") != ph]
                if foreign:
                    diff = [k for k in comp if (meta_old.get("params") or {}).get(k) != comp[k]]
                    msg = (f"--resume rifiutato: params_hash diverso in {len(foreign)} righe; componenti cambiate: "
                           f"{diff or 'non determinabili (meta mancante)'}")
                    errs.append(msg)
                    print("FAIL " + msg)
                else:
                    print(f"OK   --resume: params_hash identico su {len(old_rows)} righe")
        elif not only:
            ok_new = not os.path.exists(outp)
            if not ok_new:
                errs.append("file di output già presente")
            print(("OK   " if ok_new else "FAIL ") + f"file di output {'assente' if ok_new else 'GIÀ PRESENTE: ' + outp + ' (usa --resume per completarlo)'}")
    if errs:
        print(f"\nCONTROLLI FALLITI ({len(errs)}): non faccio nulla.")
        return 2
    good = [r for r in old_rows if not r.get("error")]
    prev_err = [{"uid": r["uid"], "error": r["error"][:300]} for r in old_rows if r.get("error")]
    done_uids = {r["uid"] for r in good}
    todo = [q for q in qs if (not only or q["uid"] in only) and q["uid"] not in done_uids]
    total = len(only) if only else len(qs)
    url = a.url if a.no_server else URL_DEFAULT

    if a.dry_run:
        print(f"\n== dry-run: {len(todo)} domande da fare su {total}; ordine {todo[0]['uid']} ... {todo[-1]['uid']}" if todo else "\n== dry-run: niente da fare")
        print(f"params_hash {ph[:16]}  componenti: " + json.dumps({k: (v[:12] if isinstance(v, str) else v) for k, v in comp.items()}, ensure_ascii=False))
        if not a.no_server:
            print("server: bash " + " ".join([SERVE, entry["gguf"], str(CTX)] + entry.get("server_args", [])) + f"   (BIOS_UMA={os.environ.get('BIOS_UMA', 'non-dichiarato')})")
        print(f"output: {outp}")
        seen = set()
        for q in todo:
            if q["scenario"] in seen:
                continue
            seen.add(q["scenario"])
            p = build_payload(q, entry, a.rep, tools)
            shown = {**p, "messages": [{**m, "content": (m["content"][:150] + f"... [{len(m['content'])} caratteri]") if len(m["content"]) > 200 else m["content"]}
                                       for m in p["messages"]]}
            if "tools" in shown:
                shown["tools"] = f"[{len(p['tools'])} tool]"
            print(f"\nPOST {url}/v1/chat/completions  ({q['uid']}, {q['kind']})\n" + json.dumps(shown, ensure_ascii=False, indent=1))
        return 0

    if not todo:
        print(f"\nniente da fare: {total} righe già presenti e senza errori in {os.path.basename(outp)}")
        return 0

    # --- da qui si scrive su disco
    os.makedirs(rdir, exist_ok=True)
    tee.attach(run_base + ".console.log")
    print(f"\n== {time.strftime('%F %T')} avvio {a.label} rep {a.rep}  (managed_server={not a.no_server}, {len(todo)} domande da fare su {total})")
    if not a.no_server and not (os.environ.get("BIOS_UMA") and os.environ.get("BIOS_POWER")):
        print("ATTENZIONE: BIOS_UMA/BIOS_POWER non dichiarati nell'ambiente: finiranno nel manifest come 'non-dichiarato'")
    if a.resume:
        write_rows(outp, good)  # tolgo le righe in errore (restano in meta.resumes); le rifà il loop
        if len(good) != len(old_rows):
            print(f"resume: {len(old_rows) - len(good)} righe in errore da rifare, {len(good)} buone mantenute")
    rows = {r["uid"]: r for r in good}
    PROG = os.path.join(os.path.dirname(rdir), ".progress.json")  # letto dalla status line; rimosso a fine run
    t_start = time.time()

    def progress(cur):
        tmp = PROG + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"label": f"{a.label}.r{a.rep}", "done": len(rows), "total": total, "current": cur,
                       "ok": sum(r["ok"] for r in rows.values()), "start": t_start, "now": time.time(),
                       "max_tokens": MAX_TOKENS, "only": a.only, "pid": os.getpid()}, f)
        os.replace(tmp, PROG)

    mp = run_base + ".meta.json"
    if a.resume and meta_old:
        meta = meta_old
        meta.setdefault("servers_previous", []).append(meta.get("server"))
        meta.setdefault("resumes", []).append({"start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "redo": len(todo), "previous_errors": prev_err,
                                               "managed_server": not a.no_server})
    else:
        meta = {"label": a.label, "rep": a.rep, "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "only": only or None}
    git = lambda *x: subprocess.run(["git", "-C", LLAMA_DIR, *x], capture_output=True, text=True).stdout.strip() or None
    meta.update({
        "args": vars(a), "managed_server": not a.no_server, "complete": False, "official": False, "end": None, "stop_reason": None,
        "models_entry": entry, "params": comp, "params_hash": ph, "tool_result": TOOL_RESULT,
        "sha256": {"gguf": comp["gguf_sha256"], "gguf_verified": gsha is not None, "v2/MANIFEST.sha256": comp["manifest_sha256"],
                   "grade.py": comp["grade_sha256"], "run_v2.py": comp["run_v2_sha256"], "toolsim.py": comp["toolsim_sha256"],
                   "models.json": sha_file(models_path)},
        "llama_cpp": {"commit": git("log", "-1", "--format=%H"), "modified_files": len((git("status", "--porcelain") or "").splitlines())},
        "host": {"uname": " ".join(platform.uname()), "hostname": platform.node(), "BIOS_UMA": os.environ.get("BIOS_UMA", "non-dichiarato"),
                 "BIOS_POWER": os.environ.get("BIOS_POWER", "non-dichiarato")},
        "server": {"url": url}})
    write_meta = lambda: atomic_write(mp, json.dumps(meta, ensure_ascii=False, indent=1))
    write_meta()

    srv, rc, stop_reason, residual = None, 1, None, []
    f = None
    order = {q["uid"]: i for i, q in enumerate(qs)}
    try:
        if not a.no_server:
            progress("avvio server")
            mlen = os.path.getsize(MANIFEST_LOG) if os.path.exists(MANIFEST_LOG) else 0
            cmd = ["bash", SERVE, entry["gguf"], str(CTX)] + list(entry.get("server_args") or [])
            print("avvio: " + " ".join(cmd))
            srv = launch(cmd, run_base + ".server.console.log")
            meta["server"].update({"serve_command": cmd, "pid_serve": srv.proc.pid, "pgid": srv.pgid, "console_file": os.path.basename(run_base + ".server.console.log")})
            wait_ready(srv, url, run_base + ".server.console.log")
            meta["server"].update({"pid_llama_server": srv.llama_pid, "llama_cmdline": srv.cmdline})
            try:  # riga di manifest scritta da serve.sh e file env/log
                new = rd(MANIFEST_LOG, "rb")[mlen:].decode(errors="replace")
                line = next((l for l in new.splitlines() if "| serve |" in l and entry["gguf"] in l), None)
                meta["server"]["manifest_line"] = line
                m = re.search(r"env=(\S+)", line or "")
                if m:
                    ef = os.path.join(os.path.dirname(MANIFEST_LOG), m.group(1))
                    meta["server"].update({"serve_env_file": m.group(1), "serve_log_file": m.group(1).replace(".env.txt", ".log"),
                                           "serve_env": rd(ef) if os.path.exists(ef) else None})
                    c = re.search(r"cmd=(.*?) \| uma=", line)
                    meta["server"]["serve_cmd"] = c.group(1) if c else None
            except OSError as e:
                meta["server"]["manifest_line_error"] = str(e)
        props = get_json(url + "/props")
        n_ctx = (props.get("default_generation_settings") or {}).get("n_ctx", props.get("n_ctx"))
        slots = props.get("total_slots")
        meta["server"].update({"props": props, "n_ctx": n_ctx, "total_slots": slots})
        print(f"server: {props.get('model_path')}  n_ctx={n_ctx}  slots={slots}  build={props.get('build_info')}")
        if n_ctx != CTX or slots != 1:
            raise RuntimeError(f"/props: n_ctx={n_ctx} (atteso {CTX}), total_slots={slots} (atteso 1): run non valido")
        write_meta()

        f = open(outp, "a", encoding="utf-8")
        print(f"{'uid':7} {'skill':8} {'esito':6} {'s':>6} {'tok_in':>6} {'tok_out':>7} {'cache_n':>7} {'pp t/s':>7} {'tg t/s':>7}  risposta")
        streak = 0
        for q in todo:
            progress(q["uid"])
            payload = build_payload(q, entry, a.rep, tools)
            tq = time.time()
            try:
                turns, calls, dt = run_q(q, payload, url)
                row = make_row(q, a.rep, ph, turns, calls, dt)
            except Exception as e:  # trasporto/HTTP/risposta malformata: riga di errore, nessun retry
                row = make_row(q, a.rep, ph, None, None, time.time() - tq, err=http_err(e))
            append_row(f, row)
            rows[q["uid"]] = row
            if row["error"]:
                print(f"{q['uid']:7} {q['skill']:8} ERRORE {row['error'][:200]}")
                streak += 1
            else:
                streak = 0
                tm, u = row["timings"], row["usage"]
                shown = (json.dumps(row["calls"], ensure_ascii=False) if row["calls"] else row["answer"]).replace("\n", " ")[:90]
                print(f"{q['uid']:7} {q['skill']:8} {'OK' if row['ok'] else 'FAIL':6} {row['seconds']:6.1f} {u.get('prompt_tokens', 0):6} "
                      f"{u.get('completion_tokens', 0):7} {tm.get('cache_n', 0):7.0f} {tm.get('prompt_per_second', 0):7.1f} "
                      f"{tm.get('predicted_per_second', 0):7.1f}  {shown}")
            sys.stdout.flush()
            if streak >= MAX_ERR_STREAK:
                stop_reason = f"{MAX_ERR_STREAK} errori di fila (ultimo: {row['error'][:150]})"
                break
        rc = 3 if stop_reason else 0
    except Interrotto as e:
        stop_reason = f"interrotto da {signal.Signals(e.sig).name}"
        rc = 128 + e.sig
        print(f"\n{stop_reason}: ferma server e salva")
    except BaseException as e:
        stop_reason = f"errore: {http_err(e) if isinstance(e, urllib.error.URLError) else type(e).__name__ + ': ' + str(e)}"
        rc = 1
        print(f"\n{stop_reason}")
    finally:
        ignore_signals()
        if f:
            f.close()
        try:
            residual = stop_server(srv) if srv else []
        except BaseException as e:
            print(f"ERRORE nello stop del server: {type(e).__name__}: {e}")
            residual = ["?"]
        if srv:
            meta["server"]["stopped"] = not residual
            if residual:
                print(f"ATTENZIONE: restano processi llama-*: {residual} (da fermare a mano con kill <pid>)")
                rc = rc or 1
            else:
                print("server fermato, nessun llama-* residuo")
        try:  # file in ordine canonico (una ripresa aggiunge in coda le righe rifatte)
            cur = read_rows(outp) if os.path.exists(outp) else []
            srt = sorted(cur, key=lambda r: order[r["uid"]])
            if [r["uid"] for r in cur] != [r["uid"] for r in srt]:
                write_rows(outp, srt)
            rows_l = srt
        except BaseException as e:
            print(f"ATTENZIONE: riordino del file non riuscito: {e}")
            rows_l = sorted(rows.values(), key=lambda r: order.get(r["uid"], 0))
        t = totals(rows_l)
        complete = len(rows_l) == total and not stop_reason
        reasons = []
        if only:
            reasons.append("--only (prova)")
        if a.no_server:
            reasons.append("--no-server")
        if len(rows_l) != total:
            reasons.append(f"{len(rows_l)} righe su {total}")
        if t["errors"]:
            reasons.append(f"{t['errors']} errori")
        official = not reasons and complete
        meta.update({"end": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "totals": t, "complete": complete, "official": official,
                     "stop_reason": stop_reason, "not_official_because": reasons})
        if meta.get("resumes"):
            meta["resumes"][-1].update({"end": meta["end"], "stop_reason": stop_reason})
        try:
            write_meta()
            if complete and not only:
                write_summary(rdir, a.label, a.rep, meta)
        except BaseException as e:
            print(f"ATTENZIONE: scrittura meta/summary non riuscita: {e}")
        if os.path.exists(PROG):
            os.remove(PROG)
        print("\n" + "-" * 60)
        for s in SKILLS:
            if t["by_skill"][s][1]:
                print(f"{s:8} {t['by_skill'][s][0]}/{t['by_skill'][s][1]}")
        for n in "123":
            if t["by_scenario"][n][1]:
                print(f"scenario s{n}: {t['by_scenario'][n][0]}/{t['by_scenario'][n][1]}")
        print(f"{'TOTALE':8} {t['ok']}/{t['n']}   tempo {t['seconds']}s   troncate: {t['truncated']}   errori: {t['errors']}   "
              f"tok_in {t['tok_in']}  tok_out {t['tok_out']}")
        print(f"RUN {'UFFICIALE: sì' if official else 'NON ufficiale: ' + ('; '.join(reasons) or stop_reason or 'incompleto')}   completo: {'sì' if complete else 'no'}")
        if stop_reason and rc:
            more = f" --no-server --url {a.url}" if a.no_server else ""
            print(f"STOP: {stop_reason}\nPer riprendere: python3 scripts/run_v2.py {a.label} --rep {a.rep} --resume{more}")
        print(f"scritto: {os.path.basename(outp)}, {os.path.basename(mp)}, {os.path.basename(run_base + '.console.log')}")
        sys.stdout.flush()
        tee.detach()
    return rc


if __name__ == "__main__":
    sys.exit(main())
