#!/usr/bin/env python3
"""Test di run_v2.py con un finto server OpenAI (http.server in un thread, porta scelta dal sistema, MAI 8080).
Il runner gira in subprocess con --no-server --url, una voce models.json di test (--models) e una cartella risultati
temporanea (--results-dir): non si tocca results/ né v2/. Solo libreria standard.
Uso: python3 -m unittest scripts/test_run_v2.py -v"""
import contextlib, copy, hashlib, io, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, textwrap, threading, time, unittest, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.abspath(os.path.join(HERE, ".."))
RUN_V2 = os.path.join(HERE, "run_v2.py")
sys.path.insert(0, HERE)
import run_v2
import toolsim

ENTRY = {"label": "tm", "gguf": "fake.gguf", "sha256": "0" * 64, "server_args": [], "reasoning": "default",
         "sampling": {"temperature": 0.3, "top_p": 0.9, "top_k": 40, "min_p": 0.05}, "sampling_source": "test",
         "request_extra": {"chat_template_kwargs": {"enable_thinking": False}}, "reps": [0, 1], "group": "A"}
QS, _ = run_v2.load_dataset()
UIDS = [q["uid"] for q in QS]


class Fake(ThreadingHTTPServer):
    """Finto llama-server: risposte deterministiche (dipendono solo dal testo della domanda) + guasti iniettabili."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)  # porta 0 = la sceglie il sistema
        self.lock = threading.Lock()
        self.reset()
        self.n_ctx, self.slots = 24576, 1
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def reset(self):
        self.requests, self.tool_msgs, self.count = [], [], 0
        self.die_after, self.http500, self.close_at, self.delay, self.truncate = None, set(), set(), 0, None

    def handle_error(self, request, client_address):  # client chiuso/ucciso a metà: atteso nei test
        pass

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        s = self.server
        if self.path == "/health":
            return self._send(200, {"status": "ok"})
        if self.path == "/props":
            return self._send(200, {"default_generation_settings": {"n_ctx": s.n_ctx}, "total_slots": s.slots,
                                    "model_path": "/fake/fake.gguf", "build_info": "fake-1"})
        self._send(404, {})

    def do_POST(self):
        s = self.server
        p = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with s.lock:
            s.count += 1
            n = s.count
            s.requests.append(p)
        if s.delay:
            time.sleep(s.delay)
        if (s.die_after is not None and n > s.die_after) or n in s.close_at:  # connessione chiusa senza risposta
            self.close_connection = True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return
        if n in s.http500:
            return self._send(500, {"error": {"message": "boom"}})
        msgs = p["messages"]
        user = next(m["content"] for m in reversed(msgs) if m["role"] == "user")
        h = int(hashlib.sha1(user.encode()).hexdigest()[:8], 16)
        tm = {"prompt_n": 90, "cache_n": 10, "predicted_n": 10, "prompt_ms": 100.0, "predicted_ms": 50.0,
              "prompt_per_second": 900.0, "predicted_per_second": 200.0}
        msg, fin = {"role": "assistant", "content": f"Risposta di prova {h}"}, "stop"
        if "tools" in p:
            tools = [m for m in msgs if m["role"] == "tool"]
            if not tools:  # turno 1: una tool call (lettura)
                msg = {"role": "assistant", "content": "", "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "pm_list_tasks", "arguments": json.dumps({"status": "blocked"})}}]}
                fin = "tool_calls"
            else:  # turno 2: registra cosa ha visto
                with s.lock:
                    s.tool_msgs.append((msgs[0]["content"], tools[-1]["content"]))
                msg["content"] = "Fatto."
        elif s.truncate and s.truncate in user:
            msg["content"], fin = "tagliato a metà", "length"
        elif h % 5 == 0:
            msg["content"] = f"<think>ragiono {h}</think>Risposta di prova {h}"
        elif h % 7 == 0:
            msg["reasoning_content"] = f"ragionamento separato {h}"
        self._send(200, {"choices": [{"index": 0, "message": msg, "finish_reason": fin}],
                         "usage": {"prompt_tokens": 100, "completion_tokens": 10}, "timings": tm, "model": "fake"})


def rb(path):
    with open(path, "rb") as f:
        return f.read()


def rt(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def jl(path):
    return [json.loads(l) for l in rt(path).split("\n") if l]


def jf(path):
    return json.loads(rt(path))


VOLATILE = ("seconds", "timings", "timings_turns")


def norm_rows(rows):
    return [{k: v for k, v in r.items() if k not in VOLATILE} for r in rows]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = Fake()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.srv.reset()
        self.tmp = tempfile.mkdtemp(prefix="test_run_v2_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.rdir = os.path.join(self.tmp, "results", "v2")
        self.models = os.path.join(self.tmp, "models.json")
        self.entry = copy.deepcopy(ENTRY)
        self.save_entry()

    def save_entry(self):
        with open(self.models, "w") as f:
            json.dump([self.entry], f)

    def args(self, *extra, rdir=None, label="tm"):
        return [label, "--no-server", "--url", self.srv.url, "--models", self.models, "--results-dir", rdir or self.rdir, *extra]

    def run_cli(self, *extra, rdir=None, label="tm", timeout=300):
        r = subprocess.run([sys.executable, RUN_V2, *self.args(*extra, rdir=rdir, label=label)], capture_output=True, text=True, timeout=timeout)
        self.out = r.stdout + r.stderr
        return r.returncode

    def path(self, suffix, rdir=None, label="tm", rep=0):
        return os.path.join(rdir or self.rdir, f"{label}.r{rep}{suffix}")

    def reference(self):
        """Run completo senza interruzioni in una cartella a parte (per i confronti)."""
        ref = os.path.join(self.tmp, "ref", "v2")
        n0 = len(self.srv.requests)
        self.assertEqual(self.run_cli(rdir=ref), 0, self.out)
        del self.srv.requests[n0:]
        self.srv.count = n0
        return norm_rows(jl(self.path(".jsonl", rdir=ref)))


class T1RunCompleto(Base):
    def test1_87_righe_ordine_payload_meta(self):
        self.assertEqual(self.run_cli(), 0, self.out)
        rows = jl(self.path(".jsonl"))
        self.assertEqual(len(rows), 87)
        self.assertEqual([r["uid"] for r in rows], UIDS)  # s1, s2, s3; per id
        self.assertEqual(UIDS[0], "s1-L01")
        self.assertEqual(UIDS[29], "s2-L01")
        self.assertEqual(UIDS[-1], "s3-U07")
        # payload ricevuto dal server: sampling, seed, max_tokens, request_extra
        self.assertGreaterEqual(len(self.srv.requests), 87)
        for p in self.srv.requests:
            self.assertEqual((p["temperature"], p["top_p"], p["top_k"], p["min_p"]), (0.3, 0.9, 40, 0.05))
            self.assertEqual(p["seed"], 1000)
            self.assertEqual(p["max_tokens"], 8192)
            self.assertEqual(p["chat_template_kwargs"], {"enable_thinking": False})
            self.assertNotIn("cache_prompt", p)  # default del server
        n_tool = sum(1 for r in rows if r["kind"] == "tool")
        self.assertEqual(n_tool, 21)
        self.assertEqual(sum(1 for p in self.srv.requests if "tools" in p), 2 * n_tool)  # 2 turni per le tool task
        self.assertEqual(sum(1 for p in self.srv.requests if "tools" not in p), 87 - n_tool)
        # campi della riga
        need = {"uid", "scenario", "template", "rep", "ok", "detail", "answer", "calls", "finish", "raw_turns", "reasoning_content",
                "usage", "timings", "seconds", "error", "params_hash"}
        for r in rows:
            self.assertTrue(need <= set(r), need - set(r))
            self.assertEqual(r["error"], "")
            self.assertEqual(r["timings"]["prompt_n"] + r["timings"]["cache_n"] > 0, True)
        self.assertEqual(len({r["params_hash"] for r in rows}), 1)
        # tool task: 2 turni, una chiamata
        u = next(r for r in rows if r["uid"] == "s2-U01")
        self.assertEqual((u["turns"], len(u["calls"]), u["calls"][0]["name"]), (2, 1, "pm_list_tasks"))
        # <think> tolto dalla risposta, reasoning_content separato conservato
        th = [r for r in rows if "<think>" in "".join(m.get("content") or "" for m in r["raw_turns"])]
        self.assertTrue(th)
        for r in th:
            self.assertNotIn("<think>", r["answer"])
            self.assertTrue(r["answer"].startswith("Risposta di prova"))
        rc = [r for r in rows if r["reasoning_content"]]
        self.assertTrue(rc)
        # meta e file di contorno
        m = jf(self.path(".meta.json"))
        self.assertIs(m["complete"], True)
        self.assertIs(m["managed_server"], False)
        self.assertIs(m["official"], False)  # --no-server: mai ufficiale
        self.assertIn("--no-server", m["not_official_because"])
        self.assertEqual(m["params_hash"], rows[0]["params_hash"])
        self.assertEqual(m["server"]["n_ctx"], 24576)
        self.assertEqual(m["server"]["props"]["total_slots"], 1)
        self.assertEqual(m["totals"]["n"], 87)
        self.assertEqual(m["models_entry"]["label"], "tm")
        for k in ("v2/MANIFEST.sha256", "grade.py", "run_v2.py", "toolsim.py", "models.json", "gguf"):
            self.assertRegex(m["sha256"][k], r"^[0-9a-f]{64}$")
        if os.path.isdir(os.path.join(run_v2.LLAMA_DIR, ".git")):
            self.assertTrue(m["llama_cpp"]["commit"])
        else:
            self.assertIn("commit", m["llama_cpp"])
        self.assertIn("RUN NON ufficiale", self.out)
        con = rt(self.path(".console.log"))
        self.assertIn("TOTALE", con)
        self.assertIn("s1-L01", con)
        csvl = rt(os.path.join(self.rdir, "summary.csv")).splitlines()
        self.assertEqual(len(csvl), 2)
        self.assertTrue(csvl[1].startswith("tm,0,"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results", ".progress.json")))
        # un secondo lancio senza --resume rifiuta e non tocca il file
        before = rb(self.path(".jsonl"))
        self.assertEqual(self.run_cli(), 2, self.out)
        self.assertIn("GIÀ PRESENTE", self.out)
        self.assertEqual(rb(self.path(".jsonl")), before)
        # --resume su un run completo: niente da fare
        self.assertEqual(self.run_cli("--resume"), 0, self.out)
        self.assertIn("niente da fare", self.out)

    def test1b_rep1_seed(self):
        self.assertEqual(self.run_cli("--rep", "1", "--only", "s1-L01"), 0, self.out)
        self.assertEqual(self.srv.requests[0]["seed"], 1001)
        self.assertEqual(self.run_cli("--rep", "5", "--only", "s1-L01"), 2, self.out)  # rep non prevista
        self.assertIn("ripetizioni previste", self.out)


class T2ErroriEResume(Base):
    def test2_tre_errori_di_fila_stop_e_resume(self):
        ref = self.reference()
        self.srv.die_after = 10  # dalla 11a richiesta il server "muore" (connessione chiusa)
        self.assertEqual(self.run_cli(), 3, self.out)
        rows = jl(self.path(".jsonl"))
        self.assertEqual(len(rows), 13)
        self.assertEqual([bool(r["error"]) for r in rows], [False] * 10 + [True] * 3)
        self.assertTrue(all(r["ok"] == 0 for r in rows[10:]))
        self.assertIn("3 errori di fila", self.out)
        self.assertIn("--resume", self.out)  # stampa il comando per riprendere
        m = jf(self.path(".meta.json"))
        self.assertIs(m["complete"], False)
        self.assertIs(m["official"], False)
        self.assertFalse(os.path.exists(os.path.join(self.rdir, "summary.csv")))  # solo run completi
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results", ".progress.json")))
        # ripresa: server di nuovo sano; rifà solo le 3 righe in errore + le mancanti
        self.srv.die_after = None
        self.srv.requests.clear()
        self.assertEqual(self.run_cli("--resume"), 0, self.out)
        rows2 = jl(self.path(".jsonl"))
        self.assertEqual(len(rows2), 87)
        self.assertEqual([r["uid"] for r in rows2], UIDS)
        self.assertEqual(norm_rows(rows2), ref)  # = run senza interruzioni, a parte i tempi
        # le prime 10 righe sono quelle originali (non rifatte): numero di richieste = domande rimaste
        n_tool_left = sum(1 for q in QS[10:] if q["kind"] == "tool")
        self.assertEqual(len(self.srv.requests), (87 - 10) + n_tool_left)
        m = jf(self.path(".meta.json"))
        self.assertIs(m["complete"], True)
        self.assertEqual(len(m["resumes"]), 1)
        self.assertEqual(len(m["resumes"][0]["previous_errors"]), 3)
        self.assertIn("summary.csv", os.listdir(self.rdir))

    def test2b_errori_isolati_http500_e_chiusura(self):
        ref = self.reference()
        self.srv.http500, self.srv.close_at = {3}, {20}
        self.assertEqual(self.run_cli(), 0, self.out)  # nessuno stop: mai 3 di fila
        rows = jl(self.path(".jsonl"))
        self.assertEqual(len(rows), 87)
        errs = [r for r in rows if r["error"]]
        self.assertEqual(len(errs), 2)
        self.assertTrue(any("HTTP 500" in r["error"] and "boom" in r["error"] for r in errs))
        m = jf(self.path(".meta.json"))
        self.assertIs(m["complete"], True)
        self.assertIs(m["official"], False)
        self.assertEqual(m["totals"]["errors"], 2)
        self.srv.http500, self.srv.close_at = set(), set()
        self.srv.requests.clear()
        self.assertEqual(self.run_cli("--resume"), 0, self.out)
        self.assertEqual(norm_rows(jl(self.path(".jsonl"))), ref)  # riga rifatta rimessa al suo posto
        self.assertEqual(len(self.srv.requests), 2)  # rifatte solo le due righe in errore

    def test3_resume_con_sampling_cambiato_rifiutato(self):
        self.srv.die_after = 5
        self.assertEqual(self.run_cli(), 3, self.out)
        before = rb(self.path(".jsonl"))
        self.srv.die_after = None
        self.entry["sampling"]["temperature"] = 0.9
        self.save_entry()
        n = len(self.srv.requests)
        self.assertEqual(self.run_cli("--resume"), 2, self.out)
        self.assertIn("params_hash", self.out)
        self.assertIn("sampling", self.out)  # dice quale componente è cambiata
        self.assertEqual(rb(self.path(".jsonl")), before)
        self.assertEqual(len(self.srv.requests), n)  # nessuna richiesta
        # seed diverso (rep diversa) = altro run: nessun file di quella rep, --resume rifiutato
        self.assertEqual(self.run_cli("--resume", "--rep", "1"), 2, self.out)
        # ripristinato il sampling originale, la ripresa funziona
        self.entry["sampling"]["temperature"] = 0.3
        self.save_entry()
        self.assertEqual(self.run_cli("--resume"), 0, self.out)
        self.assertEqual(len(jl(self.path(".jsonl"))), 87)


class T4Kill(Base):
    def test4_sigterm_a_meta_run_righe_integre(self):
        ref = self.reference()
        self.srv.delay = 0.08
        p = subprocess.Popen([sys.executable, RUN_V2, *self.args()], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                if len(rt(self.path(".jsonl")).splitlines()) >= 12:
                    break
            except FileNotFoundError:
                pass
            time.sleep(0.05)
        p.send_signal(signal.SIGTERM)
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 143, out)
        with self.assertRaises(ProcessLookupError):
            os.kill(p.pid, 0)  # nessun processo rimasto
        lines = rt(self.path(".jsonl")).split("\n")
        self.assertEqual(lines[-1], "")  # l'ultima riga è completa
        rows = [json.loads(l) for l in lines[:-1]]  # ogni riga è JSON valido
        self.assertTrue(12 <= len(rows) < 87, len(rows))
        self.assertEqual([r["uid"] for r in rows], UIDS[:len(rows)])
        m = jf(self.path(".meta.json"))
        self.assertIs(m["complete"], False)
        self.assertIn("SIGTERM", m["stop_reason"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results", ".progress.json")))
        # la ripresa completa il run e il risultato è quello senza interruzioni
        self.srv.delay = 0
        self.assertEqual(self.run_cli("--resume"), 0, self.out)
        self.assertEqual(norm_rows(jl(self.path(".jsonl"))), ref)

    def test4b_progress_durante_il_run(self):
        self.srv.delay = 0.08
        p = subprocess.Popen([sys.executable, RUN_V2, *self.args()], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        prog = os.path.join(self.tmp, "results", ".progress.json")
        st, t0 = None, time.time()
        while time.time() - t0 < 60 and not st:
            try:
                st = jf(prog)
                if st["done"] < 3:
                    st = None
            except (FileNotFoundError, ValueError):
                pass
            time.sleep(0.05)
        p.send_signal(signal.SIGINT)
        p.communicate(timeout=60)
        self.assertEqual(p.returncode, 130)
        self.assertTrue(st)
        self.assertEqual(st["total"], 87)
        self.assertEqual(st["pid"], p.pid)
        for k in ("label", "done", "current", "ok", "start", "now", "max_tokens", "only"):  # formato di run_eval.py
            self.assertIn(k, st)


class T5Troncata(Base):
    def test5_troncata_fail_e_toolsim_per_scenario(self):
        self.srv.truncate = "ct-proxy"  # nome host presente solo nel log di s1
        self.assertEqual(self.run_cli("--only", "s1-L01,s2-L01"), 0, self.out)
        f = [x for x in os.listdir(self.rdir) if ".only-" in x and x.endswith(".jsonl")]
        self.assertEqual(len(f), 1)
        rows = jl(os.path.join(self.rdir, f[0]))
        self.assertEqual([r["uid"] for r in rows], ["s1-L01", "s2-L01"])
        self.assertEqual((rows[0]["finish"], rows[0]["ok"]), ("length", 0))
        self.assertIn("troncata", rows[0]["detail"]["motivi"])
        self.assertEqual(rows[1]["finish"], "stop")
        m = jf(os.path.join(self.rdir, f[0].replace(".jsonl", ".meta.json")))
        self.assertEqual(m["totals"]["truncated"], 1)

    def test5b_toolsim_coerente_con_i_file_dello_scenario(self):
        def blocked(n):  # task bloccati letti direttamente dal markdown dello scenario
            t = rt(os.path.join(D, "v2", f"s{n}", "project", "next_steps.md"))
            sec = re.search(r"## Blocked\n(.*?)(?=\n## |\Z)", t, re.S).group(1)
            return re.findall(r"^- (T-\d+)", sec, re.M)
        want = {n: blocked(n) for n in (1, 2, 3)}
        self.assertEqual(want[1], ["T-120"])
        self.assertEqual(want[2], ["T-208", "T-211"])
        self.assertEqual(want[3], ["T-309"])
        for n in (1, 2, 3):  # modulo diretto
            r = toolsim.tool_result("pm_list_tasks", {"status": "blocked"}, os.path.join(D, "v2", f"s{n}"))
            self.assertEqual([t["id"] for t in r["tasks"]], want[n])
        self.assertEqual(toolsim.tool_result("zzz", {}, os.path.join(D, "v2", "s1"))["error"], "tool sconosciuto: zzz")
        # end to end: cosa ha visto il finto server nel turno 2 di ogni scenario
        self.assertEqual(self.run_cli("--only", "s1-U01,s2-U01,s3-U01"), 0, self.out)
        self.assertEqual(len(self.srv.tool_msgs), 3)
        sysp = {n: rt(os.path.join(D, "v2", f"s{n}", "system_prompt.txt")).strip() for n in (1, 2, 3)}
        for n in (1, 2, 3):
            seen = [json.loads(c) for s, c in self.srv.tool_msgs if s == sysp[n]]
            self.assertEqual(len(seen), 1)
            self.assertEqual([t["id"] for t in seen[0]["tasks"]], want[n])


class T6Only(Base):
    def test6_only_non_tocca_il_run_ufficiale(self):
        self.assertEqual(self.run_cli(), 0, self.out)
        off = self.path(".jsonl")
        before, mt = rb(off), os.stat(off).st_mtime_ns
        meta_before = rb(self.path(".meta.json"))
        summ_before = rb(os.path.join(self.rdir, "summary.csv"))
        self.assertEqual(self.run_cli("--only", "s2-L05,s3-P09"), 0, self.out)
        self.assertEqual(rb(off), before)
        self.assertEqual(os.stat(off).st_mtime_ns, mt)
        self.assertEqual(rb(self.path(".meta.json")), meta_before)
        self.assertEqual(rb(os.path.join(self.rdir, "summary.csv")), summ_before)  # niente summary per --only
        only = [x for x in os.listdir(self.rdir) if re.fullmatch(r"tm\.r0\.only-\d{8}-\d{6}\.jsonl", x)]
        self.assertEqual(len(only), 1)
        self.assertEqual([r["uid"] for r in jl(os.path.join(self.rdir, only[0]))], ["s2-L05", "s3-P09"])
        self.assertEqual(self.run_cli("--only", "s9-X01"), 2, self.out)  # uid inesistente
        self.assertEqual(self.run_cli("--only", "s1-L01", "--resume"), 2, self.out)  # incompatibili (argparse)


class T7DryRun(Base):
    def test7_dry_run_nessun_file_e_sampling_null_rifiutato(self):
        self.assertEqual(self.run_cli("--dry-run"), 0, self.out)
        self.assertIn("POST", self.out)
        for u in ("s1-L01", "s2-L01", "s3-L01"):
            self.assertIn(u, self.out)
        self.assertIn('"seed": 1000', self.out)
        self.assertFalse(os.path.exists(self.rdir))  # nessun file scritto
        self.assertEqual(len(self.srv.requests), 0)  # nessuna richiesta
        # sampling null senza --no-server: rifiutato con messaggio chiaro, senza avviare nulla
        self.entry["sampling"] = None
        self.save_entry()
        r = subprocess.run([sys.executable, RUN_V2, "tm", "--dry-run", "--models", self.models, "--results-dir", self.rdir],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("sampling null", r.stdout)
        self.assertIn("models.json", r.stdout)
        self.assertFalse(os.path.exists(self.rdir))
        # ... ma con --no-server si può provare (run non ufficiale)
        self.assertEqual(self.run_cli("--dry-run"), 0, self.out)
        # --url senza --no-server (e viceversa) non ha senso
        self.assertNotEqual(subprocess.run([sys.executable, RUN_V2, "tm", "--url", self.srv.url, "--models", self.models],
                                           capture_output=True).returncode, 0)

    def test7b_voce_inesistente_e_chiavi_riservate(self):
        self.assertEqual(self.run_cli(label="nonesiste"), 2, self.out)
        self.assertIn("voce 'nonesiste'", self.out)
        self.entry["request_extra"] = {"seed": 5}
        self.save_entry()
        self.assertEqual(self.run_cli(), 2, self.out)
        self.assertIn("chiavi riservate", self.out)
        self.assertFalse(os.path.exists(self.rdir))


class T8Regrade(Base):
    def test8_regrade_dry_run_e_scrittura(self):
        self.assertEqual(self.run_cli(), 0, self.out)
        off, mp = self.path(".jsonl"), self.path(".meta.json")
        rows = jl(off)
        self.assertEqual(self.regrade("--dry-run"), 0, self.out)
        self.assertIn("0 righe cambiate", self.out)
        # falsifico un esito: il regrade deve ripristinarlo
        i = next(k for k, r in enumerate(rows) if r["ok"] == 0 and not r["error"])
        rows[i]["ok"] = 1
        with open(off, "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        tampered = rb(off)
        self.assertEqual(self.regrade("--dry-run"), 0, self.out)
        self.assertIn(f"rigradua {rows[i]['uid']}: 1 -> 0", self.out)
        self.assertIn("1 righe cambiate", self.out)
        self.assertEqual(rb(off), tampered)  # dry-run non scrive
        self.assertEqual(self.regrade(), 0, self.out)
        self.assertEqual(jl(off)[i]["ok"], 0)
        m = jf(mp)
        self.assertEqual(len(m["regrades"]), 1)
        self.assertEqual(m["regrades"][0]["changed"], [rows[i]["uid"]])
        self.assertEqual(m["totals"]["ok"], sum(r["ok"] for r in jl(off)))
        self.assertTrue(os.path.exists(self.path(".regrade.console.log")))
        self.assertEqual(self.run_cli("--resume"), 0, self.out)  # params_hash ancora coerente: niente da fare

    def regrade(self, *extra):
        r = subprocess.run([sys.executable, RUN_V2, "tm", "--regrade", *extra, "--results-dir", self.rdir], capture_output=True, text=True)
        self.out = r.stdout + r.stderr
        return r.returncode


class T9Props(Base):
    def test9_props_sbagliate_fermano_il_run(self):
        self.srv.n_ctx = 8192
        try:
            self.assertEqual(self.run_cli(), 1, self.out)
        finally:
            self.srv.n_ctx = 24576
        self.assertIn("n_ctx=8192", self.out)
        self.assertEqual(len(self.srv.requests), 0)
        self.assertFalse(os.path.exists(self.path(".jsonl")))
        self.assertIs(jf(self.path(".meta.json"))["complete"], False)
        self.srv.slots = 4
        try:
            self.assertEqual(self.run_cli(), 1, self.out)
        finally:
            self.srv.slots = 1
        self.assertIn("total_slots=4", self.out)


FAKE_LLAMA = textwrap.dedent("""
    import http.server, signal, sys, time, json
    port, mode = int(sys.argv[1]), sys.argv[2]
    if mode == "ignore-term":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    t0 = time.time()
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            ok = time.time() - t0 > 1.0  # 503 mentre "carica", poi 200
            b = b'{"status":"ok"}' if ok else b'{"error":"loading"}'
            self.send_response(200 if ok else 503); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
""")
FAKE_SERVE = textwrap.dedent("""
    #!/bin/bash
    # come serve.sh: llama-server in pipeline con tee
    d=$(dirname "$0")
    "$d/llama-server" "$d/fake_llama.py" "$1" "$2" 2>&1 | tee "$d/serve.log"
""").lstrip()


class T10CicloDiVitaServer(unittest.TestCase):
    """avvio/stop del server gestito con un finto serve.sh (processo di nome llama-server, porta libera, MAI 8080)."""

    def setUp(self):
        if run_v2.pgrep("llama-server") or run_v2.pgrep("llama-bench") or run_v2.pgrep("llama-cli"):
            self.skipTest("c'è già un llama-* attivo sul sistema")
        self.tmp = tempfile.mkdtemp(prefix="test_run_v2_srv_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.symlink(os.path.realpath(sys.executable), os.path.join(self.tmp, "llama-server"))  # comm = llama-server
        self.wr("fake_llama.py", FAKE_LLAMA)
        self.wr("fake_serve.sh", FAKE_SERVE)
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        self.url = f"http://127.0.0.1:{self.port}"
        self.con = os.path.join(self.tmp, "console.log")
        self.extra = []
        self.addCleanup(self.cleanup)

    def wr(self, name, text):
        with open(os.path.join(self.tmp, name), "w") as f:
            f.write(text)

    def cleanup(self):
        for pid in run_v2.pgrep("llama-server"):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for p in self.extra:
            p.kill()

    def start(self, mode="normal"):
        srv = run_v2.launch(["bash", os.path.join(self.tmp, "fake_serve.sh"), str(self.port), mode], self.con)
        with contextlib.redirect_stdout(io.StringIO()):
            run_v2.wait_ready(srv, self.url, self.con, timeout=30)
        return srv

    def stop(self, srv, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            return run_v2.stop_server(srv, **kw)

    def test10_avvio_pid_process_group_e_stop(self):
        # un "estraneo" di nome llama-server, in un altro gruppo: non va ucciso (si uccide solo il pid noto)
        decoy = subprocess.Popen([os.path.join(self.tmp, "llama-server"), "-c", "import time; time.sleep(120)"], start_new_session=True)
        self.extra.append(decoy)
        time.sleep(0.3)
        srv = self.start()
        self.assertEqual(srv.pgid, srv.proc.pid)
        self.assertNotEqual(srv.pgid, os.getpgid(0))  # gruppo diverso dal runner
        self.assertEqual(os.getpgid(srv.llama_pid), srv.pgid)
        self.assertNotEqual(srv.llama_pid, decoy.pid)  # trovato il NOSTRO pid, non l'estraneo
        self.assertTrue(any("llama-server" in c for c in (srv.cmdline or [""])[:1]))
        residual = self.stop(srv)
        self.assertFalse(run_v2.pid_alive(srv.llama_pid))
        self.assertIsNotNone(srv.proc.poll())  # serve.sh finito
        self.assertEqual(residual, [decoy.pid])  # l'estraneo resta e viene segnalato
        self.assertIsNone(decoy.poll())
        with self.assertRaises(OSError):
            urllib.request.urlopen(self.url + "/health", timeout=2)
        decoy.kill()
        decoy.wait()
        self.assertEqual(run_v2.pgrep("llama-server"), [])

    def test10b_sigterm_ignorato_poi_sigkill(self):
        srv = self.start("ignore-term")
        t0 = time.time()
        residual = self.stop(srv, grace=2)
        self.assertEqual(residual, [])
        self.assertFalse(run_v2.pid_alive(srv.llama_pid))
        self.assertGreaterEqual(time.time() - t0, 2)

    def test10c_serve_che_muore_subito(self):
        self.wr("bad_serve.sh", "#!/bin/bash\necho 'ERRORE finto'; exit 2\n")
        srv = run_v2.launch(["bash", os.path.join(self.tmp, "bad_serve.sh")], self.con)
        with self.assertRaises(RuntimeError) as cm:
            run_v2.wait_ready(srv, self.url, self.con, timeout=30)
        self.assertIn("codice 2", str(cm.exception))
        self.assertIn("ERRORE finto", str(cm.exception))
        self.assertEqual(self.stop(srv), [])


if __name__ == "__main__":
    unittest.main()
