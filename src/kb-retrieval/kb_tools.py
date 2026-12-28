#!/usr/bin/env python3
"""Strumenti di ricerca sulla KB sintetica (test FTS5). Tre modalità:
  grep : cerca_testo (sottostringa, come un grep sui file) + leggi_nota          = il metodo "apri file in continuazione"
  fts  : cerca_note (SQLite FTS5, ordinate con BM25, estratto del testo) + leggi_nota
  fts+ : come fts, ma l'indice contiene anche riassunto e domande chiave (summaries.json) e i risultati mostrano il riassunto
Nessuna dipendenza esterna (sqlite3 della libreria standard, FTS5 presente)."""
import os, re, json, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set("il lo la i gli le un uno una di a da in con su per tra fra e ed o ma che chi cui è sono quale quali quanto quanti quando come dove "
           "del dello della dei degli delle al allo alla ai agli alle dal dallo dalla dai dagli dalle nel nello nella nei negli nelle "
           "sul sullo sulla sui sugli sulle non ha hanno stato stata essere".split())
MAXR = 5        # risultati di cerca_note
SNIP = 32       # parole dell'estratto
GREP_MAX = 15   # righe di cerca_testo
LINE = 160      # caratteri per riga


def tools(mode):
    leggi = {"type": "function", "function": {"name": "leggi_nota", "description": "Restituisce il testo completo di una nota della KB.",
             "parameters": {"type": "object", "properties": {"nome": {"type": "string", "description": "nome del file, es. servizio-nimbus.md"}}, "required": ["nome"]}}}
    if mode == "grep":
        cerca = {"type": "function", "function": {"name": "cerca_testo", "description": f"Cerca una stringa (senza distinguere maiuscole) in tutte le note; restituisce fino a {GREP_MAX} righe 'file: riga'.",
                 "parameters": {"type": "object", "properties": {"testo": {"type": "string"}}, "required": ["testo"]}}}
    else:
        cerca = {"type": "function", "function": {"name": "cerca_note", "description": f"Ricerca per parole chiave nella KB; restituisce le {MAXR} note più pertinenti con un estratto." if mode == "fts" else
                 f"Ricerca per parole chiave nella KB; restituisce le {MAXR} note più pertinenti con riassunto e domande chiave.",
                 "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "parole chiave"}}, "required": ["query"]}}}
    return [cerca, leggi]


def fts_query(q):
    """Parole di almeno 3 lettere, senza stopword; prefisso (radice grezza: parola meno le ultime 2 lettere, min 4) unite da OR."""
    out = []
    for w in re.findall(r"\w+", q.lower()):
        if len(w) < 3 or w in STOP:
            continue
        out.append(f'"{w[:max(4, len(w) - 2)] if len(w) > 5 else w}"' + ("*" if len(w) > 5 else ""))
    return " OR ".join(dict.fromkeys(out))


class KB:
    def __init__(self, mode, notes_dir=None, summaries=None):
        self.mode = mode
        self.dir = notes_dir or os.path.join(HERE, "notes")
        self.files = sorted(f for f in os.listdir(self.dir) if f.endswith(".md"))
        self.text = {f: open(os.path.join(self.dir, f), encoding="utf-8").read() for f in self.files}
        self.summ = summaries or {}
        if mode != "grep":
            self.db = sqlite3.connect(":memory:")
            self.db.execute("create virtual table n using fts5(nome unindexed, titolo, corpo, riassunto, domande, tokenize='unicode61 remove_diacritics 2')")
            for f in self.files:
                t = self.text[f]
                s = self.summ.get(f, {}) if mode == "fts+" else {}
                self.db.execute("insert into n values (?,?,?,?,?)", (f, t.splitlines()[0].lstrip("# "), t, s.get("riassunto", ""), s.get("domande", "")))

    def search(self, query, n=MAXR):
        """[(nome, estratto o riassunto)], nell'ordine di rilevanza"""
        m = fts_query(query)
        if not m:
            return []
        # pesi bm25: titolo 4, corpo 1, riassunto 3, domande 3 (zero per le colonne vuote in modalità fts)
        rows = self.db.execute(f"select nome, titolo, snippet(n, 2, '', '', '…', {SNIP}), riassunto, domande from n where n match ? "
                               f"order by bm25(n, 0, 4, 1, 3, 3) limit ?", (m, n)).fetchall()
        res = []
        for nome, tit, sn, ri, dq in rows:
            res.append((nome, f"{tit} — {ri} Domande: {dq}" if self.mode == "fts+" and ri else f"{tit} — {sn}"))
        return res

    def call(self, name, args):
        if name == "leggi_nota":
            nome = os.path.basename(str(args.get("nome", "")))
            return self.text.get(nome, f"ERRORE: nota '{nome}' inesistente")
        if name == "cerca_testo" and self.mode == "grep":
            t = str(args.get("testo", "")).lower()
            if not t.strip():
                return "ERRORE: testo vuoto"
            out = []
            for f in self.files:
                for ln in self.text[f].splitlines():
                    if t in ln.lower():
                        out.append(f"{f}: {ln[:LINE]}")
            tot = len(out)
            return "\n".join(out[:GREP_MAX] + ([f"... altre {tot - GREP_MAX} righe"] if tot > GREP_MAX else [])) or "nessun risultato"
        if name == "cerca_note" and self.mode != "grep":
            r = self.search(str(args.get("query", "")))
            return "\n".join(f"{n}: {x}" for n, x in r) or "nessun risultato"
        return f"ERRORE: strumento '{name}' non disponibile"
