"""Test di conteggi_tools2.py: filtro dal/al, file_gruppi, ORACOLO P05 (numero atteso dal dataset con dal=data della domanda), L09 (le 5 categorie
attese compaiono tra i gruppi). Uso: python3 scripts/test_conteggi2.py"""
import json, os, re, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import conteggi_tools2 as T
GIT, LOG = "project/git_log.txt", "logs/infra.log"
def sc(ds, n): return os.path.join(D, ds, f"s{n}")
def qa(ds, n, tpl):
    for l in open(os.path.join(sc(ds, n), "questions.jsonl")):
        q = json.loads(l)
        if q["template"] == tpl: return q

class Tool(unittest.TestCase):
    d = sc("v2", 1)
    def test_schema(self):
        self.assertEqual(T.NAMES, ["file_grep", "file_count_by", "file_gruppi"])
        for t in T.TOOLS: self.assertTrue(set(t["function"]["parameters"]["required"]) <= set(t["function"]["parameters"]["properties"]))
    def test_senza_date_uguale_all_originale(self):
        import conteggi_tools as C
        a = {"file": LOG, "pattern": "renewal failed"}
        self.assertEqual(T.conteggi_result("file_grep", a, self.d, {LOG}), C.conteggi_result("file_grep", a, self.d, {LOG}))
    def test_dal_al(self):
        r = T.conteggi_result("file_grep", {"file": GIT, "pattern": ".", "dal": "2026-10-11", "al": "2026-10-11"}, self.d, {GIT})
        self.assertEqual(r["count"], sum(1 for l in open(os.path.join(self.d, GIT)) if "2026-10-11" in l))
    def test_data_errata(self):
        self.assertIn("error", T.conteggi_result("file_grep", {"file": GIT, "pattern": ".", "dal": "11/10"}, self.d, {GIT}))
    def test_gruppi_totale(self):
        r = T.conteggi_result("file_gruppi", {"file": LOG, "top": 60}, self.d, {LOG})
        self.assertEqual(sum(g["conteggio"] for g in r["gruppi"]), r["righe_considerate"])
    def test_gruppi_filtri(self):
        r = T.conteggi_result("file_gruppi", {"file": LOG, "pattern": "sshd", "ordine": "rari"}, self.d, {LOG})
        self.assertTrue(all("sshd" in g["forma"] for g in r["gruppi"])); self.assertEqual(r["gruppi"][0]["conteggio"], min(g["conteggio"] for g in r["gruppi"]))
    def test_file_non_consentito(self):
        self.assertIn("error", T.conteggi_result("file_gruppi", {"file": "/etc/passwd"}, self.d, {LOG}))
    def test_chiave(self):
        self.assertEqual(T.chiave("a", {"x": 1, "y": 2}), T.chiave("a", {"y": 2, "x": 1}))

class Oracolo(unittest.TestCase):
    def test_p05(self):
        for n in (1, 2, 3):
            q = qa("v2", n, "P05"); d = re.search(r"(\d{4}-\d{2}-\d{2})", q["question"]).group(1)
            atteso = int(re.search(r"\d+", q["reference_answer"]).group())
            r = T.conteggi_result("file_grep", {"file": GIT, "pattern": ".", "dal": d}, sc("v2", n), {GIT})
            self.assertEqual(r["count"], atteso, f"s{n}")
    def test_l09_categorie_visibili(self):
        for ds in ("v2", "v2-64k"):
            for n in (1, 2, 3):
                q = qa(ds, n, "L09")
                if not q: continue
                r = T.conteggi_result("file_gruppi", {"file": LOG, "ordine": "rari", "top": 60}, sc(ds, n), {LOG})
                testo = " ".join(g["forma"] + g["esempio"] for g in r["gruppi"]).lower()
                for pat in q["grading"]["patterns"]:
                    self.assertRegex(testo, pat, f"{ds} s{n} {pat}")
if __name__ == "__main__":
    unittest.main(verbosity=1)
