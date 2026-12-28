"""Strumenti conteggi v2 (test 3, 2026-10-26, fuori freeze): conteggi_tools.py + (1) filtro di data `dal`/`al` vero, (2) strumento per gli elenchi
(file_gruppi: righe raggruppate per forma del messaggio), (3) protezione dalle chiamate identiche ripetute (nel runner: ripetuta_result).
Non conoscono le domande: ricevono solo file, pattern e date. Solo libreria standard."""
import collections, copy, json, os, re, signal
import conteggi_tools as C

DATE_RX = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
GROUP_CAP, EX_CHARS = 60, 200
_DATE_DOC = "Data ISO 'AAAA-MM-GG'. Filtra sulla PRIMA data ISO trovata in ogni riga (timestamp del log, data del commit)."

TOOLS = copy.deepcopy(C.TOOLS)
for t in TOOLS:
    p = t["function"]["parameters"]["properties"]
    p["dal"] = {"type": "string", "description": _DATE_DOC + " Include il giorno indicato (dal)."}
    p["al"] = {"type": "string", "description": _DATE_DOC + " Include il giorno indicato (al)."}
    t["function"]["description"] += " Con dal/al conta solo le righe in quel periodo (usali per i periodi, non scrivere le date nel pattern)."
TOOLS.append({"type": "function", "function": {
    "name": "file_gruppi",
    "description": ("Elenca i TIPI di riga di un file: raggruppa le righe per forma del messaggio (senza data/ora e con i numeri sostituiti da #) "
                    "e restituisce per ogni gruppo il conteggio esatto, la prima riga e un esempio. Usalo per elencare cosa è successo "
                    "(eventi distinti, tipi di errore) senza leggere il file a mente."),
    "parameters": {"type": "object", "properties": {
        "file": {"type": "string", "description": "Percorso del file, uno di quelli forniti con la domanda."},
        "pattern": {"type": "string", "description": "Opzionale: considera solo le righe che corrispondono (Python regex)."},
        "ignore_case": {"type": "boolean", "description": "Ignora maiuscole/minuscole (default true)."},
        "dal": {"type": "string", "description": _DATE_DOC}, "al": {"type": "string", "description": _DATE_DOC},
        "ordine": {"type": "string", "enum": ["frequenti", "rari"], "description": "Quali gruppi per primi (default 'frequenti')."},
        "top": {"type": "integer", "description": f"Quanti gruppi restituire (default 30, massimo {GROUP_CAP})."}},
        "required": ["file"]}}})
NAMES = [t["function"]["name"] for t in TOOLS]


def _forma(line):
    s = DATE_RX.sub("", re.sub(r"^\S*\d{4}-\d{2}-\d{2}\S*\s*", "", line, count=1))
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", s)).strip()


def _in_periodo(line, dal, al):
    if not dal and not al:
        return True
    m = DATE_RX.search(line)
    return bool(m) and (not dal or m.group(1) >= dal) and (not al or m.group(1) <= al)


def _date_ok(v):
    return v in (None, "") or (isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) is not None)


def conteggi_result(name, args, scdir, allowed):
    args = args if isinstance(args, dict) else {}
    if name not in NAMES:
        return {"error": f"tool sconosciuto: {name}"}
    dal, al = args.get("dal") or "", args.get("al") or ""
    if not (_date_ok(dal) and _date_ok(al)):
        return {"error": "dal/al devono essere nel formato AAAA-MM-GG"}
    if name != "file_gruppi" and not dal and not al:
        return C.conteggi_result(name, args, scdir, allowed)
    lines, err = C._lines(scdir, allowed, args.get("file"))
    if err:
        return err
    if name != "file_gruppi":  # stessa logica di C.conteggi_result ma sulle sole righe del periodo
        keep = [(i, l) for i, l in enumerate(lines, 1) if _in_periodo(l, dal, al)]
        tmp = {i: l for i, l in keep}
        rx, err = C._compile(args)
        if err:
            return err
        hits = [(i, l) for i, l in keep if rx.search(l)]
        if name == "file_grep":
            m = C._clip(args.get("max_lines"), 20, C.MAX_LINES_CAP)
            return {"count": len(hits), "righe_nel_periodo": len(keep), "righe_totali_file": len(lines), "mostrate": min(m, len(hits)),
                    "righe": [{"n": i, "testo": l[:C.LINE_CHARS]} for i, l in hits[:m]]}
        if rx.groups < 1:
            return {"error": "il pattern deve avere almeno un gruppo di cattura (...)"}
        cnt = collections.Counter(rx.search(l).group(1) for _, l in hits)
        top = C._clip(args.get("top"), 10, C.TOP_CAP)
        return {"righe_corrispondenti": len(hits), "righe_nel_periodo": len(keep), "valori_distinti": len(cnt),
                "top": [{"valore": v, "conteggio": c} for v, c in sorted(cnt.items(), key=lambda x: (-x[1], str(x[0])))[:top]]}
    rx = None
    if args.get("pattern"):
        rx, err = C._compile(args)
        if err:
            return err
    old = signal.signal(signal.SIGALRM, C._alarm)
    signal.alarm(C.REGEX_SECONDS)
    try:
        grp = collections.OrderedDict()
        n = 0
        for i, l in enumerate(lines, 1):
            if not l.strip() or not _in_periodo(l, dal, al) or (rx and not rx.search(l)):
                continue
            n += 1
            g = grp.setdefault(_forma(l), {"conteggio": 0, "prima_riga": i, "esempio": l[:EX_CHARS]})
            g["conteggio"] += 1
        rari = args.get("ordine") == "rari"
        top = C._clip(args.get("top"), 30, GROUP_CAP)
        items = sorted(grp.items(), key=lambda x: ((x[1]["conteggio"] if rari else -x[1]["conteggio"]), x[1]["prima_riga"]))[:top]
        return {"righe_considerate": n, "gruppi_distinti": len(grp), "mostrati": len(items),
                "gruppi": [{"forma": f, **v} for f, v in items]}
    except C._Timeout:
        return {"error": f"espressione regolare troppo lenta (> {C.REGEX_SECONDS} s)"}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def chiave(name, args):
    return name + "|" + json.dumps(args, sort_keys=True, ensure_ascii=False)


REPEATED = {"error": "Questa chiamata è IDENTICA a una già eseguita e darebbe lo stesso risultato. Non ripeterla: usa i dati già ottenuti, "
                     "oppure cambia pattern/strumento, oppure rispondi."}
