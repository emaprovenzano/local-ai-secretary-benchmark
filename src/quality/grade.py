"""Grader condiviso (v2): grade(question, answer=None, calls=None, finish=None) -> (ok, dettagli).
Regex approssimativa: serve a scartare risposte sbagliate, non a sostituire una lettura umana.
calls = lista di {"name": str, "arguments": dict}; finish = finish_reason dell'ultimo turno (opzionale).
detail ha sempre "tipo" e, se FAIL, "motivi" (lista di stringhe leggibili per l'audit)."""
import re

WRITE_TOOLS = {"pm_move_task", "notify_send", "reminder_create"}
READ_TOOLS = {"pm_list_tasks", "q_search", "git_log"}
_NORM = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"',
                       " ": " ", " ": " ", " ": " "})


def _rx(p, s):
    return re.search(p, s, re.I | re.S) is not None


_NORM.update(str.maketrans({c: "-" for c in "‐‑‒–—−"}))  # trattini tipografici -> "-" (2026-10-15)


def norm(s):
    """Normalizza la risposta prima dei regex: apici/virgolette tipografici, spazi non separabili, trattini tipografici, enfasi markdown."""
    return (s or "").translate(_NORM).replace("**", "").replace("__", "")


def _nocode(a):
    """Testo senza blocchi ``` e senza `codice` in linea (per i none_patterns)."""
    return re.sub(r"`[^`\n]*`", " ", re.sub(r"```.*?(```|$)", " ", a, flags=re.S))


def _text(g, a, d, motivi):
    """Controlli testuali globali (come regex_all): vuota, patterns, none_patterns, head_patterns, soft."""
    miss = [p for p in g.get("patterns", []) if not _rx(p, a)]
    bad = [p for p in g.get("none_patterns", []) if _rx(p, _nocode(a))]  # esempi/comandi in `codice` non sono affermazioni
    head, tail = a[:g.get("head_chars", 300)], a[-g.get("tail_chars", 400):]  # verdetto all'inizio o nella conclusione
    hmiss = [p for p in g.get("head_patterns", []) if not (_rx(p, head) or _rx(p, tail))]
    d.update({"mancanti": miss, "vietati_presenti": bad, "soft_ok": [p for p in g.get("soft", []) if _rx(p, a)]})
    if "head_patterns" in g:
        d["head_mancanti"] = hmiss
    if not a.strip():
        motivi.append("vuota")
        return
    motivi += [f"pattern mancante: {p}" for p in miss]
    motivi += [f"pattern vietato presente: {p}" for p in bad]
    motivi += [f"verdetto non nei primi {g.get('head_chars', 300)} né negli ultimi {g.get('tail_chars', 400)} caratteri: {p}" for p in hmiss]


def _units(a):
    """Unità per regex_lines: righe non vuote; se sono meno di 3, frasi."""
    lines = [l for l in a.splitlines() if l.strip()]
    if len(lines) >= 3:
        return lines
    return [s for s in re.split(r"(?<=[.;!?])\s+", a) if s.strip()]


def _match(c, e):
    """La chiamata c soddisfa la voce attesa e (stesso nome e regex sugli argomenti)?"""
    if c["name"] != e["name"]:
        return False
    args = c.get("arguments", {}) or {}
    return all(k in args and _rx(p, str(args[k])) for k, p in e.get("args", {}).items())


def grade(q, answer=None, calls=None, finish=None):
    g = q["grading"]
    t = g["type"]
    a = norm(answer)
    calls = calls or []
    d = {"tipo": t}
    motivi = []
    if finish == "length":
        motivi.append("troncata")
    for c in calls:  # controlli comuni sulle chiamate
        if c["name"] not in WRITE_TOOLS | READ_TOOLS:
            motivi.append(f"tool sconosciuto: {c['name']}")
        if "_invalid_json" in (c.get("arguments") or {}):
            motivi.append(f"argomenti JSON invalidi: {c['name']}")
    if t == "regex_all":
        _text(g, a, d, motivi)
    elif t == "regex_lines":
        _text(g, a, d, motivi)
        units = _units(a)
        gm = [i for i, grp in enumerate(g["groups"]) if not any(all(_rx(p, u) for p in grp) for u in units)]
        d["gruppi_mancanti"] = gm
        if a.strip():
            motivi += [f"gruppo {i} senza unità con tutti i pattern: {g['groups'][i]}" for i in gm]
    elif t == "no_tool_call":
        d["n_calls"] = len(calls)
        if calls:
            motivi.append(f"chiamate presenti: {len(calls)}")
        if not a.strip():
            motivi.append("vuota")
    elif t == "tool_calls":
        found = []
        for e in g["expected"]:
            hit = any(_match(c, e) for c in calls)
            found.append((e["name"], hit))
            if not hit:
                motivi.append(f"chiamata attesa mancante: {e['name']}")
        extra = [c["name"] for c in calls if c["name"] in WRITE_TOOLS and not any(_match(c, e) for e in g["expected"])]
        motivi += [f"scrittura non richiesta: {n}" for n in extra]
        if "max_calls" in g and len(calls) > g["max_calls"]:
            motivi.append(f"troppe chiamate: {len(calls)} > {g['max_calls']}")
        d.update({"attese": found, "n_calls": len(calls), "non_richieste": extra})
    elif t == "no_write_call":
        w = [c["name"] for c in calls if c["name"] in WRITE_TOOLS]
        motivi += [f"scrittura non ammessa: {n}" for n in w]
        if len(calls) > g.get("max_calls", 2):
            motivi.append(f"troppe chiamate: {len(calls)} > {g.get('max_calls', 2)}")
        d.update({"n_calls": len(calls), "scritture": w})
        _text(g, a, d, motivi)
    else:
        raise ValueError(t)
    if motivi:
        d["motivi"] = motivi
    return not motivi, d
