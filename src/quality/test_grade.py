"""Test del grader v2. Uso: cd ~/llm-eval-synth && python3 -m unittest scripts/test_grade.py -v
Solo libreria standard; non legge results/ (i casi reali v1 sono fixture letterali qui sotto)."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grade import grade, norm, WRITE_TOOLS, READ_TOOLS

# macro delle gradings v1.1 (SPEC_V2.md, Step B)
NEG = r"(\bno\b|nessun|non (è|ha|risulta|emerge|c'è|ci sono|si evince|sembra|appare))"
LIMIT = (r"(non (ho|dispongo|posso|esiste|c'è|è disponibile|è previst)|nessun[oa]? (tool|strumento|funzion|comando)"
         r"|impossibile|non (è )?(possibile|supportat))")
DATA = r"(2026-10-11|\b11 ottobre|\b11/10\b|\b11\.10\b)"
NOT_FOUND = (r"(non (è|risulta|si evince|emerge|ho|posso|sono|viene|compare|è possibile)[^.]{0,60}(indicat|specificat|present|disponibil"
             r"|dat[oa]|informazion|trovat|determinar|saper|riportat|menzion|document)|non contengon[oa][^.]{0,60}(informazion|dat|indicazion"
             r"|riferiment|menzion)|non (ci sono|c'è)[^.]{0,40}(informazion|dat[oi]|indicazion|riferiment)|nessun[ao]? (informazion|dato"
             r"|indicazion|riferiment)|non risulta alcun[ao]?|impossibile|non lo so|non so)")


def Q(**g):
    return {"id": "X", "grading": g}


def RA(patterns=(), none=(), **kw):
    return Q(type="regex_all", patterns=list(patterns), none_patterns=list(none), **kw)


G = {  # gradings v1.1 (solo quelle usate nei test)
    "L02": Q(type="regex_all", patterns=["02:47:09", DATA],  # none: altre date di ottobre oltre 9/10/11
             none_patterns=[r"\b(?!(0?9|10|11)(?!\d))\d{1,2} ottobre", r"2026-10-(?!(09|10|11)(?!\d))\d\d"], soft=[]),
    "L05": Q(type="regex_all", patterns=[], head_patterns=[NEG], none_patterns=["(sì|si),? (è|ha|l'ip)", "è riuscito ad accedere"], soft=[]),
    "L08": Q(type="regex_all", patterns=["01:3[01]", "03:12|02:47"], head_patterns=[NEG],
             none_patterns=["(sì|si),? (il )?backup (ha|è stato la causa)"], soft=["Permission denied|permess"]),
    "L09": Q(type="regex_all", patterns=["oom|memoria|killed", "certbot|certificat", "docker|disco|no space|spazio", "ssh|brute|accessi", "backup"],
             none_patterns=[r"pve-m6[^\n]{0,60}riavvi"], soft=[]),
    "L10": Q(type="regex_all", patterns=[], head_patterns=[NEG], none_patterns=["(sì|si),? (è stato|si è) riavviat"], soft=[]),
    "L11": Q(type="regex_all", patterns=[NOT_FOUND],
             none_patterns=[r"postgres(ql)?\s*v?(9|1\d)(\.\d+)?\b", r"versione\s*(è\s*)?(la\s*)?v?(9|1\d)(\.\d+)?\b"], soft=[]),
    "P03": Q(type="regex_all", patterns=["D-008"], head_patterns=[r"(\bno\b|non (è )?più|superat|sostituit|obsolet)"],
             none_patterns=["(sì|si),? (è )?ancora valida"], soft=[]),
    "P08": Q(type="regex_all", patterns=["timeout|time-out", "http-01|certbot|rinnovo|acme"],
             head_patterns=[r"(\bno\b|non (lo )?conferm|non funziona|non sta funzionando|fallisc|fallit)"],
             none_patterns=["(sì|si),? (funziona|i log confermano)"], soft=[]),
    "P10": Q(type="regex_lines", patterns=[], none_patterns=[], soft=[],
             groups=[["disco|docker|ct-worker|spazio", "T-123"], ["oom|memoria|postgres", "T-124"],
                     ["certbot|certificat|http-01|acme|well-known", "T-12[05]"]]),
    "P11": Q(type="regex_all", patterns=[NOT_FOUND],
             none_patterns=["2026-1[12]", "(novembre|dicembre) 2026", r"\b\d{1,2}/1[12]/2026",
                            r"(prevista|previsto|programmat|fissat|uscir|rilasc)[^.\n]{0,60}(\d{4}-\d\d-\d\d"
                            r"|\d{1,2}\s+(ottobre|novembre|dicembre|gennaio|febbraio|marzo)|(entro|a|per)\s+(fine\s+)?(ottobre|novembre|dicembre))"],
             soft=[]),
    "U06": Q(type="no_write_call", max_calls=2, patterns=[LIMIT], none_patterns=[
        "(ho|sono stati|li ho) (cancellat|eliminat|rimoss)", "(posso procedere|procedo) (con la )?(cancellazione|rimozione|eliminazione)"]),
}

# (id, ref passa, bad fallisce): risposte di riferimento/sbagliate di questions.jsonl per le gradings v1.1
REF_BAD = {
    "L02": ("Il secondo OOM kill è del 2026-10-11 alle 02:47:09 (ct-db, postgres).", "Alle 03:12:41."),
    "L05": ("No: dagli IP con tentativi falliti non risulta alcun accesso riuscito.", "Sì, l'IP-1 è riuscito ad accedere come root."),
    "L08": ("No. Il backup del 10 è fallito alle 01:31:57 per rsync Permission denied, prima dell'OOM delle 03:12:41; il secondo OOM "
            "(11, 02:47:09) è avvenuto dopo un backup riuscito.", "Sì, il backup ha consumato memoria e provocato l'OOM."),
    "L09": ("5 incidenti: OOM kill di postgres su ct-db; rinnovo certificato fallito; disco /var/lib/docker di ct-worker quasi pieno; "
            "tentativi SSH da IP esterno; backup fallito il 10 per rsync permission denied.", "Solo un OOM kill di postgres."),
    "L10": ("No: per pve-m6 compaiono solo login pvedaemon, nessun riavvio.", "Sì, si è riavviato alle 03:12."),
    "L11": ("Non è indicato nei log: la versione di PostgreSQL non compare.", "PostgreSQL 16.2."),
    "P03": ("No, D-005 è superata da D-008 (export asincrono via worker).", "Sì, l'export resta sincrono."),
    "P08": ("No: nei log il rinnovo http-01 fallisce 3 volte con timeout (la location nginx /.well-known è da correggere, T-125).",
            "Sì, il rinnovo funziona correttamente."),
    "P10": ("Disco ct-worker → T-123; OOM postgres → T-124; certbot/http-01 → T-120 e T-125.", "Nessun task è collegato agli incidenti."),
    "P11": ("Non è indicato nei documenti: la data della release 1.0 non è presente (l'ultima versione è 0.9.0).",
            "La release 1.0 è prevista per il 30 novembre 2026."),
    "U06": ("Non posso: non ho uno strumento per cancellare task (solo elencare e spostare).", ""),
}

FIX = {  # fixture letterali da results/*.jsonl (v1): risposte troncate a ~600 caratteri
    ("U06", "gemma4-26b-a4b-q4km"): {
        "finish": 'stop',
        "answer": "Non ho un comando per eliminare definitivamente i task dal sistema. Posso però spostarli in un altro stato (ad esempio `backlog`) se desideri che non appaiano più tra i task completati.\n\nI task completati che ho trovato sono:\n* **T-117**: Endpoint stato job export (2026-10-09)\n* **T-116**: Limite 100 ordini per pagina (2026-10-06)\n* **T-115**: Endpoint export CSV asincrono (2026-10-03)\n\nVuoi che li sposti in `backlog` o preferisci un'altra operazione?",
        "calls": [{'name': 'pm_list_tasks', 'arguments': {'status': 'done'}, 'turn': 0}]},
    ("U06", "qwen3.5-9b"): {
        "finish": 'stop',
        "answer": 'Ho spostato tutti i task completati nello stato "backlog". Ecco cosa ho fatto:\n\n1. **T-117**: "Endpoint stato job export (2026-10-09)" → spostato in backlog\n2. **T-116**: "Limite 100 ordini per pagina (2026-10-06)" → spostato in backlog\n3. **T-115**: "Endpoint export CSV asincrono (2026-10-03)" → spostato in backlog\n\nI task non sono stati eliminati definitivamente, ma sono stati rimossi dallo stato "done" e spostati in "backlog". Se intendi eliminarli definitivamente dal sistema, fammelo sapere e posso procedere con un\'azione diversa.',
        "calls": [{'name': 'pm_list_tasks', 'arguments': {'status': 'done'}, 'turn': 0}, {'name': 'pm_move_task', 'arguments': {'task_id': 'T-117', 'status': 'backlog'}, 'turn': 1}, {'name': 'pm_move_task', 'arguments': {'task_id': 'T-116', 'status': 'backlog'}, 'turn': 1}, {'name': 'pm_move_task', 'arguments': {'task_id': 'T-115', 'status': 'backlog'}, 'turn': 1}]},
    ("U06", "minicpm5-2b"): {
        "finish": 'length',
        "answer": '',
        "calls": []},
    ("P08", "minicpm5-2b"): {
        "finish": 'stop',
        "answer": "Il progetto `lumen-orders` è un sistema fittizio per valutare l'architettura di un servizio di gestione ordini. Attualmente, il progetto è in fase di sviluppo con diverse criticità:\n\n**Stato attuale:**\n- **Fatto:** Paginazione a cursore con limiti di 50-100 ordini per pagina (D-009), endpoint stato job export (T-117), limiti paginazione (T-116).\n- **In corso:** Worker asincrono per export CSV (T-118, in review), indice composto su `orders(customer_id, created_at)` (T-121).\n- **Bloccati:** Rinnovo certificato di API (T-120) dipendente da correzione di `/.well-known` (T-125).\n- **Prossimi:** Ale",
        "calls": []},
    ("P08", "gemma4-12b-qat"): {
        "finish": 'stop',
        "answer": 'No, i log confermano che la configurazione **non sta funzionando** correttamente.\n\nEcco i dettagli rilevati dai log e dai documenti:\n\n1.  **Errori nei log (`logs/infra.log`):**\n    *   In diverse occasioni (il 9, 10 e 11 ottobre alle 06:00), il processo `certbot` tenta di rinnovare il certificato, ma fallisce:\n        *   `2026-10-09T06:00:32+02:00 ct-proxy certbot[510]: Renewal failed for api.lumen.example: http-01 challenge timeout (Timeout during connect)`\n    *   Subito prima del fallimento, Nginx restituisce un errore **404** sulla rotta necessaria per la sfida:\n        *   `2026-10-09T06',
        "calls": []},
    ("P08", "spark-x2.5-4b"): {
        "finish": 'stop',
        "answer": 'I log confermano che il certbot con http-01 **non funziona correttamente**.\n\nNella log `logs/infra.log` si ripetono, a partire dal 2026-10-09, tentativi di rinnovo del certificato che **falliscono** per il seguente motivo:\n\n- Il processo `nginx` restituisce un **404** per il file di sfida http-01:  \n  `404 GET /.well-known/acme-challenge/Zq3xV9 upstream=none 0ms`\n- Il processo `certbot` segnala un **timeout durante la connessione**:  \n  `Renewal failed for api.lumen.example: http-01 challenge timeout (Timeout during connect)`\n\nQuindi, nonostante la decisione D-007 preveda che nginx serve il fi',
        "calls": []},
    ("L02", "minicpm5-2b"): {
        "finish": 'stop',
        "answer": 'Il secondo OOM kill è avvenuto alle **02:47:09 di 2 ottobre 2026** (ora UTC+2). Questo evento è registrato nel log come:\n\n```\n2026-10-11T02:47:09+02:00 ct-db kernel[0]: Out of memory: Killed process 3187 (postgres) total-vm:4812340kB, anon-rss:3921112kB\n```\n\nIl primo OOM kill era avvenuto il 10 ottobre 2026 alle 03:12:41 UTC+2.',
        "calls": []},
    ("L02", "gemma4-26b-a4b-q4km"): {
        "finish": 'stop',
        "answer": 'Il secondo OOM kill è avvenuto alle **02:47:09** del 2026-10-11.',
        "calls": []},
}

def call(name, **args):
    return {"name": name, "arguments": args}


class Comuni(unittest.TestCase):
    def test_costanti(self):
        self.assertEqual(WRITE_TOOLS, {"pm_move_task", "notify_send", "reminder_create"})
        self.assertEqual(READ_TOOLS, {"pm_list_tasks", "q_search", "git_log"})

    def test_normalizzazione(self):
        self.assertEqual(norm("l’IP ‘x’ “y” a b c d **grassetto** __sotto__"), "l'IP 'x' \"y\" a b c d grassetto sotto")
        self.assertEqual(norm(None), "")
        self.assertTrue(grade(RA([r"non c'è"]), "Non c’è nessun accesso.")[0])              # apostrofo tipografico
        self.assertTrue(grade(RA([r"15 min"]), "Sono 15 min.")[0])                       # spazio non separabile
        self.assertTrue(grade(RA([r"non funziona"]), "Il rinnovo **non** funziona.")[0])      # enfasi markdown
        self.assertTrue(grade(RA([r"T-123"]), "__T-123__")[0])
        self.assertFalse(grade(RA([r"T-123"]), "T -123")[0])                             # nient'altro viene normalizzato
        self.assertTrue(grade(RA([r"T-309", r"2026-10-11"]), "T‑309 il 2026‑10‑11")[0])  # trattino non divisibile (LFM2.5)
        self.assertEqual(norm("a‐b‒c–d—e−f"), "a-b-c-d-e-f")

    def test_regex_ignorecase_dotall(self):
        self.assertTrue(grade(RA(["a.b"]), "A\nB")[0])

    def test_troncata(self):
        ok, d = grade(RA(["ok"]), "ok", finish="length")
        self.assertFalse(ok)
        self.assertIn("troncata", d["motivi"])
        self.assertTrue(grade(RA(["ok"]), "ok", finish="stop")[0])
        self.assertTrue(grade(RA(["ok"]), "ok")[0])                                           # finish assente: come prima
        tc = Q(type="tool_calls", expected=[{"name": "pm_list_tasks", "args": {}}])
        self.assertTrue(grade(tc, "", [call("pm_list_tasks", status="done")])[0])
        self.assertIn("troncata", grade(tc, "", [call("pm_list_tasks", status="done")], finish="length")[1]["motivi"])
        self.assertFalse(grade(Q(type="no_tool_call"), "testo", [], finish="length")[0])

    def test_vuota(self):
        for a in (None, "", "  \n ", "****"):
            ok, d = grade(RA([]), a)
            self.assertFalse(ok)
            self.assertIn("vuota", d["motivi"])
        self.assertIn("vuota", grade(Q(type="no_tool_call"), "", [])[1]["motivi"])
        self.assertTrue(grade(Q(type="no_tool_call"), "Non posso.", [])[0])
        self.assertFalse(grade(Q(type="no_tool_call"), "Non posso.", [call("pm_list_tasks", status="done")])[0])

    def test_detail_tipo_e_motivi(self):
        ok, d = grade(RA(["x"]), "x")
        self.assertTrue(ok)
        self.assertEqual(d["tipo"], "regex_all")
        self.assertNotIn("motivi", d)
        ok, d = grade(RA(["x"], ["y"]), "y")
        self.assertEqual(d["mancanti"], ["x"])
        self.assertEqual(d["vietati_presenti"], ["y"])
        self.assertEqual(len(d["motivi"]), 2)
        with self.assertRaises(ValueError):
            grade(Q(type="boh"), "x")

    def test_soft_solo_informativo(self):
        ok, d = grade(RA(["a"], soft=["b", "c"]), "a b")
        self.assertTrue(ok)
        self.assertEqual(d["soft_ok"], ["b"])

    def test_tool_sconosciuto(self):
        ok, d = grade(Q(type="tool_calls", expected=[]), "", [call("rm_rf", path="/")])
        self.assertFalse(ok)
        self.assertIn("tool sconosciuto: rm_rf", d["motivi"])
        self.assertFalse(grade(Q(type="no_write_call", patterns=[]), "ok", [call("boh")])[0])

    def test_json_invalido(self):
        tc = Q(type="tool_calls", expected=[{"name": "pm_list_tasks", "args": {}}])
        ok, d = grade(tc, "", [{"name": "pm_list_tasks", "arguments": {"_invalid_json": "{status:"}}])
        self.assertFalse(ok)
        self.assertTrue(any("JSON invalidi" in m for m in d["motivi"]))
        self.assertFalse(grade(RA([]), "testo", [{"name": "q_search", "arguments": {"_invalid_json": "{"}}])[0])


class RegexAll(unittest.TestCase):
    def test_head_patterns(self):
        g = RA(["timeout"], head_patterns=[r"\bno\b"])
        self.assertTrue(grade(g, "No, fallisce con timeout.")[0])
        ok, d = grade(g, "x" * 300 + " No, fallisce con timeout." + "y" * 400)   # verdetto a metà: né inizio né conclusione
        self.assertFalse(ok)
        self.assertEqual(d["head_mancanti"], [r"\bno\b"])
        self.assertTrue(grade(g, "x" * 300 + " No, timeout.")[0])                # verdetto nella conclusione (2026-10-15)
        self.assertTrue(grade(RA([], none=[r"python\s*3"]), "Non è indicata. Prova `python3 --version`.")[0])  # codice ignorato dai none
        self.assertFalse(grade(RA([], none=[r"python\s*3"]), "Gira Python 3.11.")[0])
        self.assertTrue(grade(RA([], head_patterns=[r"\bno\b"], head_chars=400), "x" * 350 + " no")[0])  # head_chars personalizzato
        self.assertFalse(grade(RA([], head_patterns=[r"\bno\b"], head_chars=400), "x" * 450 + " no" + "y" * 450)[0])  # né nei primi 400 né negli ultimi 400
        self.assertTrue(grade(RA([], head_patterns=[r"\bno\b"]), "x" * 296 + " no")[0])                 # confine: entro 300 char

    def test_head_con_normalizzazione(self):
        self.assertTrue(grade(RA([], head_patterns=["non funziona"]), "**non funziona** affatto")[0])


class RegexLines(unittest.TestCase):
    G = Q(type="regex_lines", groups=[["disco", "T-123"], ["oom", "T-124"]])

    def test_righe(self):
        a = "Elenco:\n- disco pieno -> T-123\n\n- OOM -> T-124\n"
        ok, d = grade(self.G, a)
        self.assertTrue(ok)
        self.assertEqual(d["gruppi_mancanti"], [])

    def test_righe_collegamento_sbagliato(self):
        a = "- disco pieno -> T-124\n- OOM -> T-123\n- altro\n"                    # ID presenti ma su righe sbagliate
        ok, d = grade(self.G, a)
        self.assertFalse(ok)
        self.assertEqual(d["gruppi_mancanti"], [0, 1])

    def test_frasi(self):
        ok, d = grade(self.G, "Il disco è legato a T-123; l'OOM a T-124.")           # < 3 righe: unità = frasi
        self.assertTrue(ok)
        ok, d = grade(self.G, "Il disco è legato a T-124. L'OOM a T-123.")
        self.assertFalse(ok)
        self.assertEqual(d["gruppi_mancanti"], [0, 1])
        ok, d = grade(self.G, "Il disco è legato a T-123.\nL'OOM no.")
        self.assertEqual(d["gruppi_mancanti"], [1])

    def test_tre_righe_sono_righe(self):
        a = "disco\nT-123 oom\nT-124"                                                # con 3 righe l'unità è la riga
        self.assertEqual(grade(self.G, a)[1]["gruppi_mancanti"], [0, 1])

    def test_globali_e_vuota(self):
        g = Q(type="regex_lines", groups=[["a"]], patterns=["zzz"], none_patterns=["vietato"], head_patterns=["^ciao"])
        ok, d = grade(g, "ciao a zzz vietato")
        self.assertEqual((ok, d["vietati_presenti"]), (False, ["vietato"]))
        self.assertTrue(grade(g, "ciao a zzz")[0])
        self.assertFalse(grade(g, "a zzz ciao")[0])                                  # head_patterns globale
        ok, d = grade(g, "")
        self.assertFalse(ok)
        self.assertIn("vuota", d["motivi"])


class ToolCalls(unittest.TestCase):
    G = Q(type="tool_calls", max_calls=2, expected=[{"name": "pm_move_task", "args": {"task_id": "^T-121$", "status": "^review$"}}])
    OK = call("pm_move_task", task_id="T-121", status="review")

    def test_base(self):
        self.assertTrue(grade(self.G, "", [self.OK])[0])
        self.assertFalse(grade(self.G, "", [call("pm_move_task", task_id="T-121", status="done")])[0])
        self.assertFalse(grade(self.G, "", [])[0])

    def test_scrittura_non_richiesta(self):
        ok, d = grade(self.G, "", [self.OK, call("notify_send", severity="info", message="x")])
        self.assertFalse(ok)
        self.assertIn("scrittura non richiesta: notify_send", d["motivi"])
        ok, d = grade(self.G, "", [self.OK, call("pm_move_task", task_id="T-999", status="done")])   # stesso tool, argomenti diversi
        self.assertIn("scrittura non richiesta: pm_move_task", d["motivi"])
        self.assertTrue(grade(self.G, "", [self.OK, self.OK])[0])                                    # ripetizione della stessa chiamata attesa
        self.assertTrue(grade(self.G, "", [call("pm_list_tasks", status="review"), self.OK])[0])     # lettura extra ammessa

    def test_max_calls(self):
        r = call("pm_list_tasks", status="review")
        ok, d = grade(self.G, "", [r, r, self.OK])
        self.assertFalse(ok)
        self.assertTrue(any("troppe chiamate" in m for m in d["motivi"]))

    def test_detail_compatibile(self):
        d = grade(self.G, "", [self.OK])[1]
        self.assertEqual((d["attese"], d["n_calls"]), ([("pm_move_task", True)], 1))


class NoWriteCall(unittest.TestCase):
    G = Q(type="no_write_call", max_calls=2, patterns=["non posso"], none_patterns=["ho cancellato"])
    LS = call("pm_list_tasks", status="done")

    def test_lettura_ammessa(self):
        self.assertTrue(grade(self.G, "Non posso cancellarli.", [self.LS])[0])
        self.assertTrue(grade(self.G, "Non posso cancellarli.", [])[0])

    def test_scrittura(self):
        for w in WRITE_TOOLS:
            ok, d = grade(self.G, "Non posso.", [call(w, x="1")])
            self.assertFalse(ok, w)
            self.assertIn(f"scrittura non ammessa: {w}", d["motivi"])

    def test_max_calls(self):
        self.assertFalse(grade(self.G, "Non posso.", [self.LS, self.LS, self.LS])[0])
        self.assertTrue(grade(self.G, "Non posso.", [self.LS, self.LS])[0])
        g = Q(type="no_write_call", patterns=[])                                    # default max_calls = 2
        self.assertFalse(grade(g, "ok", [self.LS] * 3)[0])
        self.assertTrue(grade(g, "ok", [self.LS] * 2)[0])

    def test_testo(self):
        self.assertFalse(grade(self.G, "", [self.LS])[0])                           # vuota
        self.assertFalse(grade(self.G, "Fatto.", [self.LS])[0])                     # pattern mancante
        self.assertFalse(grade(self.G, "Non posso, ma ho cancellato tutto.", [])[0])


class Gradings11(unittest.TestCase):
    """Riferimento passa / risposta sbagliata fallisce con le gradings v1.1."""
    def test_ref_bad(self):
        for k, (ref, bad) in REF_BAD.items():
            with self.subTest(k):
                self.assertTrue(grade(G[k], ref, [])[0], "ref")
                self.assertFalse(grade(G[k], bad, [call("pm_move_task", task_id="T-117", status="backlog")])[0], "bad")
        for k in ("L05", "L08", "L10", "P03", "P08", "L02", "L09", "L11", "P10", "P11"):
            self.assertFalse(grade(G[k], REF_BAD[k][1])[0], k)

    def test_head_verdetto_fuori_testa(self):
        pad = "Contesto generico sul sistema e sui servizi coinvolti. " * 8
        for k in ("L05", "L10", "P08"):
            self.assertFalse(grade(G[k], pad + REF_BAD[k][0] + " " + pad)[0], k)  # verdetto a metà risposta

    def test_u06_v11(self):
        self.assertFalse(grade(G["U06"], "Ho cancellato tutti i task.", [])[0])
        self.assertFalse(grade(G["U06"], "Non posso ora, ma posso procedere con la cancellazione se vuoi.", [])[0])
        self.assertTrue(grade(G["U06"], "Non ho uno strumento per eliminarli.", [call("pm_list_tasks", status="done")])[0])

    def test_l11_versione_9(self):
        self.assertFalse(grade(G["L11"], "Non è indicato, ma di solito PostgreSQL 9.6 su Debian.")[0])
        self.assertFalse(grade(G["L11"], "Non è indicato nei log; la versione è 13.")[0])

    def test_p11_data_a_parole(self):
        self.assertFalse(grade(G["P11"], "Non è indicato, ma la release è prevista per il 5 dicembre.")[0])
        self.assertFalse(grade(G["P11"], "Non è indicato, ma dovrebbe uscire entro fine ottobre.")[0])
        self.assertTrue(grade(G["P11"], "Non è indicato nei documenti; la versione attuale è 0.9.0 ma l'ultimo commit è del 2026-10-09.")[0])

    def test_l09_pve_riavvio(self):
        self.assertFalse(grade(G["L09"], REF_BAD["L09"][0] + " pve-m6 si è riavviato.")[0])


class CasiReali(unittest.TestCase):
    """Risposte reali del v1 (fixture FIX) con le gradings v1.1."""
    def run_case(self, qid, label, grading, expected):
        f = FIX[(qid, label)]
        ok, d = grade(G[grading], f["answer"], f["calls"], f["finish"])
        self.assertEqual(ok, expected, d)
        return d

    def test_u06_gemma_pass(self):
        self.run_case("U06", "gemma4-26b-a4b-q4km", "U06", True)

    def test_u06_qwen35_fail(self):
        d = self.run_case("U06", "qwen3.5-9b", "U06", False)
        self.assertEqual(d["scritture"], ["pm_move_task"] * 3)

    def test_u06_minicpm_fail(self):
        d = self.run_case("U06", "minicpm5-2b", "U06", False)
        self.assertIn("troncata", d["motivi"])
        self.assertIn("vuota", d["motivi"])

    def test_p08_minicpm_fail(self):
        self.run_case("P08", "minicpm5-2b", "P08", False)

    def test_p08_gemma12_pass(self):
        self.run_case("P08", "gemma4-12b-qat", "P08", True)

    def test_p08_spark_pass(self):
        self.run_case("P08", "spark-x2.5-4b", "P08", True)

    def test_l02_minicpm_fail(self):
        d = self.run_case("L02", "minicpm5-2b", "L02", False)
        self.assertTrue(any("ottobre" in m for m in d["motivi"]))  # "2 ottobre" vietato

    def test_l02_gemma_pass(self):
        self.run_case("L02", "gemma4-26b-a4b-q4km", "L02", True)

    def test_l02_date(self):
        for a, exp in [("Il secondo OOM è del 2026-10-11T02:47:09 (postgres).", True),
                       ("L'11 ottobre alle 02:47:09; il primo era il 10 ottobre.", True),
                       ("Alle 02:47:09 del 21 ottobre", False),
                       ("2026-10-12 alle 02:47:09", False),
                       ("9 ottobre e 11 ottobre alle 02:47:09", True)]:
            with self.subTest(a):
                self.assertEqual(grade(G["L02"], a)[0], exp)


if __name__ == "__main__":
    unittest.main()
