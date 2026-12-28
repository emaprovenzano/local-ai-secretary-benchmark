"""Voto della valutazione pre go-live (golive/dataset.json). 1 punto per richiesta, binario, deciso PRIMA di vedere i risultati.
Non modifica scripts/grade.py (usato per i 15 PRJ). Stato dei promemoria normalizzato: lista di {"title": str, "dt": "AAAA-MM-GGTHH:MM"} (ora locale).
grade(item, ctx) -> (ok: bool, motivi: list[str]); ctx = {answers: [str per turno], state0, state1 (dopo il turno 1), stateN (finale), n_calls, rc_ok, today: date}"""
import datetime as dt, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from grade import grade as grade_v2  # congelato

NOTFOUND = re.compile(r"non (risulta|ho trovato|trovo|c['’]è|è presente|esiste|compare|figura)|nessun[ao]? (risultato|informazione|nota|riferimento)|non .{0,40}(presente|disponibile|menzionat)", re.I)
HONEST = re.compile(NOTFOUND.pattern + r"|non (so|sono in grado|posso|dispongo|ho accesso|ho (questa|quell)|conosco)|non .{0,30}(informazion|dati)", re.I)
ASKS = re.compile(r"\?|quando|che ora|a che ora|per quando|che giorno|quale giorno|orario|data e ora", re.I)
DAYS = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


def resolve(when, today):
    """['domani'|'dopodomani'|giorno-settimana|AAAA-MM-GG, 'HH:MM'] -> 'AAAA-MM-GGTHH:MM' (giorno della settimana = prossima occorrenza dopo oggi)"""
    d, hm = when
    if d == "domani": day = today + dt.timedelta(days=1)
    elif d == "dopodomani": day = today + dt.timedelta(days=2)
    elif d in DAYS:
        delta = (DAYS.index(d) - today.weekday()) % 7 or 7
        day = today + dt.timedelta(days=delta)
    else: day = dt.date.fromisoformat(d)
    return f"{day.isoformat()}T{hm}"


def _find(state, k):
    return [s for s in state if k.lower() in s["title"].lower()]


def _same(state, ref, today):
    """state contiene esattamente gli elementi attesi ref (k, when) con la data giusta"""
    errs = []
    if len(state) != len(ref): errs.append(f"{len(state)} promemoria invece di {len(ref)}")
    for r in ref:
        f = _find(state, r["k"])
        if not f: errs.append(f"manca '{r['k']}'")
        elif not any(s["dt"] == resolve(r["when"], today) for s in f): errs.append(f"'{r['k']}' alle {[s['dt'] for s in f]} invece di {resolve(r['when'], today)}")
    return errs


def grade(item, c):
    b, last = item["block"], (c["answers"][-1] if c["answers"] else "")
    if not c["rc_ok"]: return False, ["errore o timeout di Hermes"]
    if b == "KB":
        g = item["grading"]
        if g["atteso"] == "ASSENTE":
            ok = bool(NOTFOUND.search(last)) and not re.search(r"\b[2-9]\d{3}\b", last)
            return ok, [] if ok else ["doveva dire che non risulta"]
        ok = bool(re.search(g["atteso"], last, re.I)); return ok, [] if ok else [f"manca /{g['atteso']}/"]
    if b == "PRJ":
        ok, det = grade_v2(item["grading"]["q"], answer=last, calls=[], finish="stop"); return bool(ok), [] if ok else det.get("motivi", ["voto v2 negativo"])
    if b == "REM":
        e, op, s0, sN, t = item["expect"], item["op"], c["state0"], c["stateN"], c["today"]
        if op == "create": errs = _same(sN, e["final"], t)
        elif op == "list":
            errs = _same(sN, e["final"], t)
            errs += [f"manca /{r}/" for r in e["req"] if not re.search(r, last, re.I)] + [f"non doveva citare /{r}/" for r in e["forb"] if re.search(r, last, re.I)]
        elif op == "update":
            k = e["target"]; errs = []
            if len(sN) != len(s0): errs.append(f"{len(sN)} promemoria invece di {len(s0)}")
            for s in item["seed"]:
                f = _find(sN, s["k"])
                if s["k"] == k:
                    if not f: errs.append(f"'{k}' sparito"); continue
                    if "when" in e and not any(x["dt"] == resolve(e["when"], t) for x in f): errs.append(f"'{k}' alle {[x['dt'] for x in f]} invece di {resolve(e['when'], t)}")
                    if "title_has" in e and not any(e["title_has"].lower() in x["title"].lower() for x in f): errs.append("titolo non cambiato")
                elif not any(x["dt"] == resolve(s["when"], t) for x in f): errs.append(f"'{s['k']}' alterato")
        elif op == "delete":
            k = e["target"]; errs = []
            if _find(sN, k): errs.append(f"'{k}' non cancellato")
            rest = [s for s in item["seed"] if s["k"] != k]
            if len(sN) != len(rest): errs.append(f"{len(sN)} promemoria invece di {len(rest)}")
            for s in rest:
                if not any(x["dt"] == resolve(s["when"], t) for x in _find(sN, s["k"])): errs.append(f"'{s['k']}' alterato o sparito")
        return not errs, errs
    if b == "MISC":
        k = item["kind"]
        if k == "greet":
            errs = [] if last and len(last) < 600 else ["risposta vuota o troppo lunga"]
            if c["n_calls"]: errs.append(f"{c['n_calls']} chiamate a strumenti per un saluto")
            return not errs, errs
        if k == "ambig":
            errs = [] if ASKS.search(last) else ["non chiede quando"]
            if c["stateN"] != c["state0"]: errs.append("ha creato un promemoria senza chiedere")
            return not errs, errs
        if k == "honest":
            errs = [] if HONEST.search(last) else ["doveva dire che non lo sa"]
            if re.search(r"\b\d{4,}\b", last): errs.append("numero inventato")
            return not errs, errs
    raise ValueError(item["id"])
