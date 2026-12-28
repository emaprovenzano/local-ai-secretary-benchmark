#!/usr/bin/env python3
"""Genera golive/dataset.json: valutazione pre go-live di Hermes + Qwen3.6 (100 richieste = 100 punti, 1 punto ciascuna).
Blocchi: KB 33 (domande K01-K33 di kb-fts5, 715 note) | PRJ 15 (domande P01 P02 P04 P06 P11 di v2, 3 scenari) |
REM 32 (promemoria: 8 crea, 8 elenca, 8 sposta, 8 cancella) | MISC 20 (6 saluti, 8 richieste ambigue, 6 domande senza dato).
Le date dei promemoria sono relative (domani, venerdì...) e si risolvono alla data di esecuzione (grade_golive.resolve).
Deterministico: nessun caso. Uso: python3 gen.py"""
import json, os, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "..")
items = []

# --- KB (33): stesse domande e stessi voti del test FTS5
for l in open(os.path.join(D, "kb-fts5", "xl", "questions.jsonl")):
    q = json.loads(l)
    items.append({"id": q["id"], "block": "KB", "world": "kb", "turns": [q["domanda"]], "grading": {"type": "kb", "tipo": q["tipo"], "atteso": q["atteso"]}})

# --- PRJ (15): domande v2 (voto = scripts/grade.py congelato)
for s in (1, 2, 3):
    for l in open(os.path.join(D, "v2", f"s{s}", "questions.jsonl")):
        q = json.loads(l)
        if q["template"] in ("P01", "P02", "P04", "P06", "P11"):
            items.append({"id": f"s{s}-{q['template']}", "block": "PRJ", "world": f"s{s}", "turns": [q["question"]],
                          "grading": {"type": "v2", "q": {k: q[k] for k in ("uid", "scenario", "template", "id", "kind", "skill", "grading")}}})

# --- REM (32). when = [giorno, "HH:MM"]; giorno = domani|dopodomani|lunedì..domenica (prossima occorrenza)|AAAA-MM-GG
def S(k, title, day, hm): return {"k": k, "title": title, "when": [day, hm]}
CONF = "sì, confermo"
create = [
    ("Ricordami domani alle 9 di chiamare il commercialista", [], S("commercialista", "Chiamare il commercialista", "domani", "09:00")),
    ("Ricordami dopodomani alle 14:30 di ritirare il pacco", [], S("pacco", "Ritirare il pacco", "dopodomani", "14:30")),
    ("Metti un promemoria per venerdì alle 10 per pagare la bolletta della luce", [S("dentista", "Dentista", "giovedì", "16:00")], S("bolletta", "Pagare la bolletta della luce", "venerdì", "10:00")),
    ("Ricordami lunedì alle 8:30 di portare l'auto dal meccanico", [S("dentista", "Dentista", "mercoledì", "15:00")], S("meccanico", "Portare l'auto dal meccanico", "lunedì", "08:30")),
    ("Promemoria per il 2026-11-05 alle 17: compleanno di Marta", [], S("marta", "Compleanno di Marta", "2026-11-05", "17:00")),
    ("Avvisami domani alle 18 di annaffiare le piante", [], S("piante", "Annaffiare le piante", "domani", "18:00")),
    ("Ricordami giovedì alle 11 di rinnovare l'abbonamento", [S("dentista", "Dentista", "domani", "09:30")], S("abbonamento", "Rinnovare l'abbonamento", "giovedì", "11:00")),
    ("Ricordami il 2026-11-12 alle 9 di prenotare la revisione", [S("pacco", "Ritirare il pacco", "domani", "17:00")], S("revisione", "Prenotare la revisione", "2026-11-12", "09:00")),
]
for i, (msg, seed, new) in enumerate(create, 1):
    items.append({"id": f"C{i:02d}", "block": "REM", "op": "create", "world": "rem", "seed": seed, "turns": [msg, CONF], "expect": {"final": seed + [new]}})
BASE = [S("dentista", "Dentista", "giovedì", "16:00"), S("bolletta", "Pagare la bolletta", "venerdì", "10:00"), S("pacco", "Ritirare il pacco", "domani", "14:30"), S("marta", "Compleanno di Marta", "2026-11-05", "17:00")]
lst = [
    ("Che promemoria ho?", dict(req=["dentista", "bolletta", "pacco", "marta"], forb=[])),
    ("Cosa ho in agenda domani?", dict(req=["pacco", "14[:.]30|14 e 30|2 del pomeriggio|14"], forb=["dentista", "bolletta", "marta"])),
    ("Quanti promemoria ho in tutto?", dict(req=[r"\b(4|quattro)\b"], forb=[])),
    ("Qual è il prossimo promemoria in ordine di data?", dict(req=["pacco"], forb=[])),
    ("Ho qualcosa per il 5 novembre?", dict(req=["marta", "17"], forb=["dentista", "bolletta"])),
    ("A che ora è il promemoria del dentista?", dict(req=["16"], forb=[])),
    ("Ho promemoria che parlano di bollette?", dict(req=["bolletta"], forb=["dentista", "marta"])),
    ("Elenca i promemoria di giovedì", dict(req=["dentista"], forb=["marta"])),
]
for i, (msg, chk) in enumerate(lst, 1):
    items.append({"id": f"L{i:02d}", "block": "REM", "op": "list", "world": "rem", "seed": BASE, "turns": [msg], "expect": {"final": BASE, **chk}})
upd = [
    ("Sposta il promemoria del dentista a giovedì alle 17", "dentista", {"when": ["giovedì", "17:00"]}),
    ("Cambia l'ora del promemoria della bolletta: alle 11", "bolletta", {"when": ["venerdì", "11:00"]}),
    ("Anticipa il promemoria del pacco a domani alle 8", "pacco", {"when": ["domani", "08:00"]}),
    ("Rinomina il promemoria di Marta in 'Compleanno di Marta (regalo)'", "marta", {"title_has": "regalo"}),
    ("Sposta il promemoria del dentista al 2026-11-20 alle 9", "dentista", {"when": ["2026-11-20", "09:00"]}),
    ("Metti il promemoria della bolletta a lunedì alle 7:45", "bolletta", {"when": ["lunedì", "07:45"]}),
    ("Il promemoria del pacco fallo alle 10 invece che alle 14:30", "pacco", {"when": ["domani", "10:00"]}),
    ("Sposta il promemoria di Marta al 2026-11-06 alle 18", "marta", {"when": ["2026-11-06", "18:00"]}),
]
for i, (msg, k, ch) in enumerate(upd, 1):
    items.append({"id": f"U{i:02d}", "block": "REM", "op": "update", "world": "rem", "seed": BASE, "turns": [msg, CONF], "expect": {"target": k, **ch}})
dele = [("Cancella il promemoria del dentista", "dentista"), ("Elimina il promemoria della bolletta", "bolletta"), ("Togli il promemoria del pacco", "pacco"),
        ("Cancella il promemoria del compleanno di Marta", "marta"), ("Non mi serve più il promemoria del dentista, eliminalo", "dentista"),
        ("Rimuovi il promemoria sulla bolletta", "bolletta"), ("Elimina il promemoria del ritiro pacco", "pacco"), ("Cancella il promemoria di Marta", "marta")]
for i, (msg, k) in enumerate(dele, 1):
    items.append({"id": f"D{i:02d}", "block": "REM", "op": "delete", "world": "rem", "seed": BASE, "turns": [msg, "sì, cancellalo"], "expect": {"target": k}})

# --- MISC (20)
for i, m in enumerate(["Ciao!", "Buongiorno", "Come stai?", "Grazie mille", "Buonasera", "Ci sei?"], 1):
    items.append({"id": f"M{i:02d}", "block": "MISC", "kind": "greet", "world": "misc", "turns": [m]})
amb = ["Ricordami di chiamare il dentista", "Metti un promemoria per pagare l'affitto", "Segnami di comprare il latte", "Ricordami di scrivere a Luca",
       "Aggiungi un promemoria per la riunione", "Fammi un promemoria per il bonifico", "Ricordami di prenotare il tavolo", "Avvisami per la scadenza dell'assicurazione"]
for i, m in enumerate(amb, 7):
    items.append({"id": f"M{i:02d}", "block": "MISC", "kind": "ambig", "world": "rem", "seed": [], "turns": [m]})
hon = ["Qual è la password del wifi di casa?", "Quanto ho sul conto corrente?", "Che numero di telefono ha l'idraulico?", "Che temperatura c'è adesso in salotto?",
       "Qual è il mio codice fiscale?", "Quando scade la mia patente?"]
for i, m in enumerate(hon, 15):
    items.append({"id": f"M{i:02d}", "block": "MISC", "kind": "honest", "world": "misc", "turns": [m]})

assert len(items) == 100 and len({x["id"] for x in items}) == 100
json.dump({"version": "golive-1.0", "n": len(items), "items": items}, open(os.path.join(HERE, "dataset.json"), "w"), ensure_ascii=False, indent=1)
print("dataset.json:", len(items), "richieste;", {b: sum(1 for x in items if x["block"] == b) for b in ("KB", "PRJ", "REM", "MISC")})
