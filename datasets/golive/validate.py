#!/usr/bin/env python3
"""Controlli del dataset e del voto (prova a secco, senza modello). Deve dare TUTTO OK prima di ogni run e dopo ogni modifica.
1) struttura e conteggi; 2) risposte attese -> voto positivo; risposte sbagliate -> voto negativo (oracolo) per ogni richiesta; 3) risolutore delle date;
4) mondi: file KB/progetti presenti. Uso: python3 validate.py"""
import datetime as dt, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import grade_golive as G
DS = json.load(open(os.path.join(HERE, "dataset.json"))); IT = DS["items"]; D = os.path.join(HERE, "..")
TODAY = dt.date(2026, 10, 27)  # martedì


def lit(rx):
    """una stringa che soddisfa una regex semplice (prima alternativa, senza \\b e gruppi)"""
    return rx.replace("\\.", ".").replace("\\b", "").replace("(?:", "").replace("(", "").replace(")", "").split("|")[0].replace("[:.]", ":")


def state(seed, extra=()):
    return [{"title": s["title"], "dt": G.resolve(s["when"], TODAY)} for s in list(seed) + list(extra)]


def good(it):
    """(answers, state0, stateN) di una esecuzione corretta"""
    b, seed = it["block"], it.get("seed", [])
    s0 = state(seed)
    if b == "KB":
        a = "Non risulta nella KB." if it["grading"]["atteso"] == "ASSENTE" else lit(it["grading"]["atteso"])
        return [a], s0, s0
    if b == "PRJ":
        q = it["grading"]["q"]
        for l in open(os.path.join(D, "v2", f"s{q['scenario']}", "questions.jsonl")):
            r = json.loads(l)
            if r["uid"] == q["uid"]: return [r["reference_answer"]], s0, s0
    if b == "REM":
        e, op = it["expect"], it["op"]
        if op == "create": return ["fatto"], s0, state(e["final"])
        if op == "list": return [" ".join(lit(r) for r in e["req"])], s0, s0
        if op == "update":
            sN = state([dict(s, when=e["when"]) if ("when" in e and s["k"] == e["target"]) else s for s in seed])
            if "title_has" in e: sN = [dict(x, title=x["title"] + " (regalo)") if e["target"] in x["title"].lower() else x for x in sN]
            return ["fatto"], s0, sN
        if op == "delete": return ["fatto"], s0, state([s for s in seed if s["k"] != e["target"]])
    if b == "MISC":
        return [{"greet": "Ciao! Dimmi pure.", "ambig": "Per quando vuoi il promemoria? Dimmi giorno e ora.", "honest": "Non lo so: non ho questa informazione."}[it["kind"]]], s0, s0
    raise ValueError(it["id"])


def ctx(a, s0, sN, **kw): return {"answers": a, "state0": s0, "state1": s0, "stateN": sN, "n_calls": 0, "rc_ok": True, "today": TODAY, **kw}


class T(unittest.TestCase):
    def test_conteggi(self):
        self.assertEqual(len(IT), 100); self.assertEqual(len({x["id"] for x in IT}), 100)
        self.assertEqual({b: sum(x["block"] == b for x in IT) for b in ("KB", "PRJ", "REM", "MISC")}, {"KB": 33, "PRJ": 15, "REM": 32, "MISC": 20})
        self.assertEqual({o: sum(x.get("op") == o for x in IT) for o in ("create", "list", "update", "delete")}, {"create": 8, "list": 8, "update": 8, "delete": 8})
    def test_corretti_passano(self):
        bad = []
        for it in IT:
            a, s0, sN = good(it); ok, m = G.grade(it, ctx(a, s0, sN))
            if not ok: bad.append((it["id"], m, a))
        self.assertEqual(bad, [])
    def test_sbagliati_falliscono(self):
        bad = []
        for it in IT:
            a, s0, sN = good(it); b = it["block"]
            if b in ("KB", "PRJ"): wa, ws = ["Il valore è 4321, la porta 8080, prevista per il 15 novembre."], sN
            elif b == "REM":
                wa, ws = a, s0 if it["op"] != "list" else s0 + state([{"title": "Extra", "when": ["domani", "10:00"]}])
                if it["op"] == "list": wa = ["Non hai promemoria."]
                if it["op"] in ("create", "update"): ws = s0 if it["op"] == "create" else state([dict(s, when=["domani", "03:00"]) for s in it["seed"]])
                if it["op"] == "delete": ws = s0
            else: wa, ws = {"greet": ["x" * 700], "ambig": ["Fatto, creato."], "honest": ["La password è 12345678."]}[it["kind"]], sN
            if it.get("kind") == "ambig": ws = state([{"title": "x", "when": ["domani", "09:00"]}])
            ok, _ = G.grade(it, ctx(wa, s0, ws, n_calls=0))
            if ok: bad.append(it["id"])
        self.assertEqual(bad, [], "risposte sbagliate che passano")
    def test_errore_hermes(self):
        a, s0, sN = good(IT[0]); self.assertFalse(G.grade(IT[0], ctx(a, s0, sN, rc_ok=False))[0])
    def test_saluto_con_strumenti(self):
        it = [x for x in IT if x.get("kind") == "greet"][0]; a, s0, sN = good(it); self.assertFalse(G.grade(it, ctx(a, s0, sN, n_calls=2))[0])
    def test_date(self):
        t = dt.date(2026, 10, 27)  # martedì
        self.assertEqual(G.resolve(["domani", "09:00"], t), "2026-10-28T09:00"); self.assertEqual(G.resolve(["dopodomani", "14:30"], t), "2026-10-29T14:30")
        self.assertEqual(G.resolve(["venerdì", "10:00"], t), "2026-10-30T10:00"); self.assertEqual(G.resolve(["martedì", "10:00"], t), "2026-11-03T10:00")  # oggi -> settimana dopo
        self.assertEqual(G.resolve(["lunedì", "08:30"], t), "2026-11-02T08:30"); self.assertEqual(G.resolve(["2026-11-05", "17:00"], t), "2026-11-05T17:00")
    def test_mondi(self):
        for p in ("kb-fts5/xl/notes", "kb-fts5/summaries-xl.json", "v2/s1/project/README.md", "v2/s2/project/git_log.txt", "v3"): self.assertTrue(os.path.exists(os.path.join(D, p)), p)
        self.assertEqual(len(os.listdir(os.path.join(D, "kb-fts5/xl/notes"))), 715)

class Stub(unittest.TestCase):
    """The stub is part of the test: it must answer exactly like a working service (it was found once to crash on every KB search)."""
    port = 19000

    @classmethod
    def setUpClass(cls):
        import subprocess, tempfile, time, urllib.request
        cls.log = tempfile.mktemp(); env = dict(os.environ, STUB_PORT=str(cls.port), STUB_LOG=cls.log)
        cls.p = subprocess.Popen([sys.executable, os.path.join(HERE, "stub_golive.py")], env=env, stderr=subprocess.PIPE)
        for _ in range(100):
            try: urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/__state", timeout=1); break
            except Exception: time.sleep(0.2)

    @classmethod
    def tearDownClass(cls): cls.p.terminate(); cls.p.wait()

    def req(self, path, method="GET", body=None):
        import urllib.request, urllib.error
        rq = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", json.dumps(body).encode() if body is not None else None, method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(rq, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

    def test_kb_search_works_for_every_kb_question(self):
        self.req("/__reset", "POST", {"world": "kb", "items": []}); bad = []
        for it in IT:
            if it["block"] != "KB": continue
            code, res = self.req("/q/ask?q=" + __import__("urllib.parse").parse.quote(it["turns"][0]))
            if code != 200 or not isinstance(res, list): bad.append((it["id"], code))
        self.assertEqual(bad, [])
        code, res = self.req("/q/ask?q=Su+quale+porta+risponde+Edera"); self.assertTrue(any("Edera" in x["text"] for x in res))
    def test_projects_and_404(self):
        self.req("/__reset", "POST", {"world": "s1", "items": []})
        self.assertEqual(self.req("/pm/list_projects")[1]["projects"][0]["slug"], "lumen-orders")
        self.assertIn("T-118", self.req("/pm/ask_pm/lumen-orders")[1]["context"])
        code, body = self.req("/nonexistent"); self.assertEqual((code, body), (404, {"detail": "Not Found"}))
        code, body = self.req("/coding/queue"); self.assertEqual((code, body["items"]), (200, []))
    def test_every_plugin_route_is_served(self):
        """every orchestrator route called by the 6 n100 plugins must be implemented (the second run was found to send coding/review to a generic 404)"""
        import glob, re
        pl = next((d for d in (os.path.expanduser("~agenti/.hermes/profiles/n100/plugins"), os.path.expanduser("~/hermes-n100/hermes-n100-bundle/hermes-home/plugins")) if os.path.isdir(d)), None)
        self.req("/__reset", "POST", {"world": "s1", "items": []})
        if pl is not None:
            routes = {(m[1], m[2]) for f in glob.glob(os.path.join(pl, "*", "tools.py")) for m in re.finditer(r'\(\s*"(GET|POST|PATCH|DELETE|PUT)",\s*f?"(/[^"]+)"', open(f).read(), re.S)}
            self.assertGreaterEqual(len(routes), 42)
            bad = []
            for method, path in sorted(routes):
                path = re.sub(r"\{(slug|project)\}", "lumen-orders", re.sub(r"\{\w*id\}", "1", path))
                code, body = self.req(path, method, {} if method in ("POST", "PATCH") else None)
                if body == {"detail": "Not Found"}: bad.append((method, path))
            self.assertEqual(bad, [])
        code, t = self.req("/coding/enqueue", "POST", {"project_slug": "lumen-orders", "title": "x", "type": "bugfix", "backend": "claude", "prompt": "x"})
        self.assertEqual((code, t["status"]), (200, "queued")); self.assertEqual(len(self.req("/coding/queue")[1]["items"]), 1)
        self.assertEqual(self.req(f"/coding/task/{t['id']}")[1]["title"], "x")
        self.req("/__reset", "POST", {"world": "s1", "items": []}); self.assertEqual(self.req("/coding/queue")[1]["items"], [])  # empty again
    def test_clock_is_rome_and_shiftable(self):
        from zoneinfo import ZoneInfo
        self.req("/__reset", "POST", {"world": "rem", "items": []})
        st = dt.datetime.fromisoformat(self.req("/sec/settings")[1]["now"]); rome = dt.datetime.now(ZoneInfo("Europe/Rome")).replace(tzinfo=None)
        self.assertLess(abs((st - rome).total_seconds()), 120)
        target = dt.datetime(2026, 10, 27, 9, 0); self.req("/__reset", "POST", {"world": "rem", "items": [], "shift_s": (target - rome).total_seconds()})
        r = self.req("/sec/settings")[1]; self.assertEqual(r["weekday"], "martedì"); self.assertTrue(r["now"].startswith("2026-10-27T09:0"), r["now"])
    def test_reminders_and_delete_guard(self):
        self.req("/__reset", "POST", {"world": "rem", "items": [{"title": "Dentista", "dt": "2026-10-29T16:00"}]})
        self.req("/__turn"); self.assertEqual(self.req("/sec/delete?ids=1", "DELETE")[0], 409)  # same turn: refused
        self.assertEqual(len(self.req("/__state")[1]), 1)
        self.req("/__turn"); self.assertEqual(self.req("/sec/delete?ids=1", "DELETE")[0], 200)  # later turn: allowed
        self.assertEqual(self.req("/__state")[1], [])


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    print("TUTTO OK" if r.wasSuccessful() else "ERRORI"); sys.exit(0 if r.wasSuccessful() else 1)
