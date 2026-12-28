"""Test degli strumenti dei conteggi (scripts/conteggi_tools.py): 1) comportamento dei tool; 2) ORACOLO: con il pattern giusto
i tool danno il numero che il dataset si aspetta, per le domande di conteggio dei 3 scenari di v2 e di v2-64k.
Uso: python3 scripts/test_conteggi.py"""
import json, os, re, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from conteggi_tools import conteggi_result as T, TOOLS

LOG = "logs/infra.log"
GIT = "project/git_log.txt"
def sc(ds, n): return os.path.join(D, ds, f"s{n}")
def qa(ds, n, tpl):
    with open(os.path.join(sc(ds, n), "questions.jsonl")) as f:
        for l in f:
            q = json.loads(l)
            if q["template"] == tpl: return q
def ref(ds, n, tpl): return qa(ds, n, tpl)["reference_answer"]
def first_int(s): return int(re.search(r"\d+", s).group())

class Tool(unittest.TestCase):
    d = sc("v2", 1)
    def test_schema(self):
        self.assertEqual([t["function"]["name"] for t in TOOLS], ["file_grep", "file_count_by"])
        for t in TOOLS: self.assertTrue(set(t["function"]["parameters"]["required"]) <= set(t["function"]["parameters"]["properties"]))
    def test_grep_count_e_righe(self):
        r = T("file_grep", {"file": LOG, "pattern": "renewal failed", "max_lines": 2}, self.d, {LOG})
        self.assertEqual((r["count"], r["mostrate"], len(r["righe"])), (3, 2, 2))
    def test_ignore_case_false(self):
        r = T("file_grep", {"file": LOG, "pattern": "renewal failed", "ignore_case": False}, self.d, {LOG})
        self.assertEqual(r["count"], 0)
    def test_file_non_consentito(self):
        r = T("file_grep", {"file": "/etc/passwd", "pattern": "root"}, self.d, {LOG})
        self.assertIn("error", r)
        r = T("file_grep", {"file": "../s2/logs/infra.log", "pattern": "x"}, self.d, {LOG})
        self.assertIn("error", r)
    def test_pattern_errori(self):
        for a in ({"file": LOG}, {"file": LOG, "pattern": "("}, {"file": LOG, "pattern": "a" * 301}):
            self.assertIn("error", T("file_grep", a, self.d, {LOG}))
        self.assertIn("error", T("file_count_by", {"file": LOG, "pattern": "Failed"}, self.d, {LOG}))  # senza gruppo
        self.assertIn("error", T("boh", {}, self.d, {LOG}))
    def test_argomenti_strani(self):
        self.assertIn("error", T("file_grep", None, self.d, {LOG}))
        r = T("file_grep", {"file": LOG, "pattern": "sshd", "max_lines": "abc"}, self.d, {LOG})
        self.assertEqual(r["mostrate"], 20)
    def test_regex_lenta(self):
        import conteggi_tools as c
        old = c.REGEX_SECONDS; c.REGEX_SECONDS = 1
        try:
            r = T("file_grep", {"file": LOG, "pattern": "(a+)+$", "ignore_case": False}, self.d, {LOG})
        finally: c.REGEX_SECONDS = old
        self.assertTrue("error" in r or r["count"] >= 0)  # termina comunque

class Oracolo(unittest.TestCase):
    """Pattern 'giusto' scritto da me guardando i formati: dimostra che i tool BASTANO a rispondere, non che il modello li usi bene."""
    def check(self, ds):
        for n in (1, 2, 3):
            d = sc(ds, n)
            top = T("file_count_by", {"file": LOG, "pattern": r"Failed password.* from (\S+) port"}, d, {LOG})["top"][0]
            self.assertEqual(top["conteggio"], first_int(ref(ds, n, "L04").split(",")[1]), (ds, n, "L04"))
            self.assertIn(top["valore"], ref(ds, n, "L04"))
            self.assertEqual(T("file_grep", {"file": LOG, "pattern": r"certbot.*Renewal failed"}, d, {LOG})["count"], first_int(ref(ds, n, "L07")), (ds, n, "L07"))
            self.assertEqual(T("file_grep", {"file": LOG, "pattern": r"Out of memory: Killed process"}, d, {LOG})["count"], first_int(ref(ds, n, "L01")), (ds, n, "L01"))
    def test_v2(self): self.check("v2")
    def test_v2_64k(self): self.check("v2-64k")
    def test_git(self):
        for n in (1, 2, 3):
            d = sc("v2", n)
            word = re.search(r"'(\w+)'", qa("v2", n, "P07")["question"]).group(1)
            self.assertEqual(T("file_grep", {"file": GIT, "pattern": word}, d, {GIT})["count"], first_int(ref("v2", n, "P07")), ("P07", n))
            since = re.search(r"dal (\d{4}-\d\d-\d\d)", qa("v2", n, "P05")["question"]).group(1)
            n05 = sum(1 for l in open(os.path.join(d, GIT)) if len(l.split()) > 1 and l.split()[1] >= since)
            self.assertEqual(n05, first_int(ref("v2", n, "P05")), ("P05", n))

if __name__ == "__main__":
    unittest.main(verbosity=2)
