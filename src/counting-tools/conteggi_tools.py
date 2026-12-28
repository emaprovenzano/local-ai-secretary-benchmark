"""Strumenti per l'esperimento "conteggi nel codice" (CONTEGGI.md): due tool generici che lavorano sui file
forniti alla domanda (context_files), come farebbe un `grep -c` o un `sort | uniq -c`. Solo libreria standard.

Il modello decide se usarli; il conteggio lo fa il codice, non il modello.
Non sono sagomati sulle risposte attese: non conoscono le domande, ricevono solo file e pattern.
"""
import collections, json, os, re, signal

MAX_LINES_CAP, TOP_CAP, LINE_CHARS, REGEX_SECONDS = 100, 30, 300, 5

TOOLS = [
    {"type": "function", "function": {
        "name": "file_grep",
        "description": ("Cerca in un file le righe che corrispondono a un'espressione regolare (Python). "
                        "Restituisce il numero ESATTO di righe trovate (count) e le prime max_lines con il numero di riga. "
                        "Usalo per contare occorrenze, invece di contarle a mano."),
        "parameters": {"type": "object", "properties": {
            "file": {"type": "string", "description": "Percorso del file, uno di quelli forniti con la domanda (es. logs/infra.log)."},
            "pattern": {"type": "string", "description": "Espressione regolare Python."},
            "ignore_case": {"type": "boolean", "description": "Ignora maiuscole/minuscole (default true)."},
            "max_lines": {"type": "integer", "description": f"Quante righe restituire al massimo (default 20, massimo {MAX_LINES_CAP})."}},
            "required": ["file", "pattern"]}}},
    {"type": "function", "function": {
        "name": "file_count_by",
        "description": ("Come file_grep, ma raggruppa le righe trovate per il PRIMO gruppo di cattura del pattern "
                        "(es. un indirizzo IP, un host, un processo) e restituisce i valori più frequenti con il conteggio esatto di ciascuno."),
        "parameters": {"type": "object", "properties": {
            "file": {"type": "string", "description": "Percorso del file, uno di quelli forniti con la domanda."},
            "pattern": {"type": "string", "description": "Espressione regolare Python con almeno un gruppo di cattura, es. 'from (\\S+) port'."},
            "ignore_case": {"type": "boolean", "description": "Ignora maiuscole/minuscole (default true)."},
            "top": {"type": "integer", "description": f"Quanti valori restituire (default 10, massimo {TOP_CAP})."}},
            "required": ["file", "pattern"]}}},
]


class _Timeout(Exception):
    pass


def _alarm(sig, frm):
    raise _Timeout()


def _lines(scdir, allowed, name):
    """Righe del file `name` se è tra i context_files della domanda; altrimenti (None, errore)."""
    if name not in allowed:
        return None, {"error": f"file non disponibile: {name!r}", "file_disponibili": sorted(allowed)}
    with open(os.path.join(scdir, name), encoding="utf-8") as f:
        return f.read().splitlines(), None


def _compile(args):
    pat = args.get("pattern")
    if not isinstance(pat, str) or not pat or len(pat) > 300:
        return None, {"error": "pattern mancante, vuoto o più lungo di 300 caratteri"}
    ic = args.get("ignore_case", True)
    try:
        return re.compile(pat, re.I if ic is not False else 0), None
    except re.error as e:
        return None, {"error": f"espressione regolare non valida: {e}"}


def _clip(n, default, cap):
    try:
        return max(1, min(int(n), cap))
    except (TypeError, ValueError):
        return default


def conteggi_result(name, args, scdir, allowed):
    """Risultato deterministico di un tool; mai eccezioni verso il runner (errori come {"error": ...})."""
    args = args if isinstance(args, dict) else {}
    if name not in ("file_grep", "file_count_by"):
        return {"error": f"tool sconosciuto: {name}"}
    lines, err = _lines(scdir, allowed, args.get("file"))
    if err:
        return err
    rx, err = _compile(args)
    if err:
        return err
    old = signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(REGEX_SECONDS)
    try:
        hits = [(i, l) for i, l in enumerate(lines, 1) if rx.search(l)]
        if name == "file_grep":
            m = _clip(args.get("max_lines"), 20, MAX_LINES_CAP)
            return {"count": len(hits), "righe_totali_file": len(lines),
                    "mostrate": min(m, len(hits)),
                    "righe": [{"n": i, "testo": l[:LINE_CHARS]} for i, l in hits[:m]]}
        if rx.groups < 1:
            return {"error": "il pattern deve avere almeno un gruppo di cattura (...)"}
        cnt = collections.Counter()
        for _, l in hits:
            cnt[rx.search(l).group(1)] += 1
        top = _clip(args.get("top"), 10, TOP_CAP)
        return {"righe_corrispondenti": len(hits), "valori_distinti": len(cnt),
                "top": [{"valore": v, "conteggio": c} for v, c in sorted(cnt.items(), key=lambda x: (-x[1], str(x[0])))[:top]]}
    except _Timeout:
        return {"error": f"espressione regolare troppo lenta (> {REGEX_SECONDS} s)"}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


if __name__ == "__main__":  # prova rapida: s1, righe del rinnovo certbot fallito
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v2", "s1")
    print(json.dumps(conteggi_result("file_grep", {"file": "logs/infra.log", "pattern": "Renewal failed"}, d, {"logs/infra.log"}),
                     ensure_ascii=False, indent=1))
