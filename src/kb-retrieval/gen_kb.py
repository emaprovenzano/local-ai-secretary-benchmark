#!/usr/bin/env python3
"""Genera il corpus sintetico di note (KB) e le domande per il test FTS5 (vedi README.md).
Deterministico (seed fisso). Uso: gen_kb.py [--out DIR]   Scrive notes/*.md, questions.jsonl, facts.json, MANIFEST.sha256."""
import os, sys, json, random, hashlib, argparse

SEED = 20261025
HERE = os.path.dirname(os.path.abspath(__file__))

SERVIZI = ["Nimbus", "Cerbero", "Tramonto", "Girasole", "Falco", "Ginepro", "Lanterna", "Mistral", "Orchidea", "Pegaso",
           "Quarzo", "Rondine", "Scirocco", "Tulipano", "Ulivo", "Vortice", "Zaffiro", "Abete", "Brezza", "Cometa",
           "Delta", "Edera", "Fenice", "Glicine", "Horizon", "Iride", "Jolly", "Kiwi", "Libeccio", "Maestrale",
           "Nebula", "Opale", "Papavero", "Quercia", "Ramarro", "Sabbia", "Tundra", "Umbra", "Velluto", "Wisteria"]
ASSENTI = ["Aurora", "Zefiro"]  # non esistono nella KB: la risposta giusta è "non risulta"
PERSONE = ["Marco Bellini", "Giulia Ferrante", "Luca Moretti", "Sara Colombo", "Paolo Greco", "Elena Fontana", "Andrea Riva", "Chiara Longo"]
DB = ["PostgreSQL", "MariaDB", "SQLite", "nessun database"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre"]
CAUSE = ["disco pieno", "certificato scaduto", "aggiornamento fallito", "memoria esaurita", "regola di rete errata", "database bloccato",
         "backup rimasto in esecuzione", "errore di configurazione DNS"]
CORRETTIVE = ["aggiunto un controllo di allarme", "automatizzato il rinnovo", "introdotto un test prima dell'aggiornamento",
              "aumentato il limite di memoria", "corretta la regola e documentata", "separata la finestra di backup",
              "ridotta la dimensione dei log", "aggiunto un secondo resolver"]
DECISIONI = [  # argomento, scelta, alternativa scartata, motivo
    ("il reverse proxy", "Caddy", "Nginx", "configurazione dei certificati più semplice"),
    ("il sistema di monitoraggio", "Prometheus", "Zabbix", "integrazione già presente con gli altri servizi"),
    ("lo storage dei backup", "disco USB dedicato", "NAS esterno", "costo inferiore e velocità sufficiente"),
    ("il gestore delle password", "Vaultwarden", "Bitwarden ufficiale", "consumo di memoria molto più basso"),
    ("il motore delle code", "Redis", "RabbitMQ", "meno componenti da mantenere"),
    ("l'accesso remoto", "WireGuard", "OpenVPN", "prestazioni migliori sull'hardware attuale"),
    ("la dashboard di casa", "Homepage", "Heimdall", "configurazione tramite file di testo"),
    ("il database per la domotica", "PostgreSQL", "MySQL", "supporto migliore per i dati temporali"),
    ("la gestione dei log", "Loki", "Elasticsearch", "RAM necessaria dieci volte inferiore"),
    ("il lettore di documenti", "Paperless-ngx", "Mayan EDMS", "OCR in italiano già incluso"),
    ("il client di posta", "Thunderbird", "Evolution", "compatibilità con i filtri esistenti"),
    ("l'orchestrazione dei container", "Docker Compose", "Kubernetes", "complessità non giustificata dalla scala"),
    ("il DNS interno", "Unbound", "Bind9", "configurazione ridotta e aggiornamenti rapidi"),
    ("il sistema di build", "Make", "Bazel", "nessuna dipendenza aggiuntiva"),
    ("la sincronizzazione dei file", "Syncthing", "Nextcloud", "nessun server centrale da gestire"),
]
FILLER = [
    "Il lavoro è stato svolto fuori dall'orario di maggiore carico per evitare disagi.",
    "Tutte le modifiche sono state annotate nel registro delle operazioni.",
    "Non sono emerse anomalie durante la verifica successiva.",
    "Resta da valutare se estendere la stessa impostazione agli altri servizi.",
    "La documentazione precedente era incompleta e va riscritta.",
    "I log sono stati controllati per sette giorni dopo l'intervento.",
    "Il test è stato ripetuto due volte con lo stesso risultato.",
    "È stato concordato di rivedere la questione alla prossima occasione.",
    "Il costo in termini di tempo è stato giudicato accettabile.",
    "Una copia della configurazione è stata archiviata prima della modifica.",
    "Alcune attività minori sono rimandate al mese successivo.",
    "Il carico medio è rimasto stabile durante tutta la prova.",
]
AZIONI = ["riavvio", "aggiornamento", "ripristino da backup", "rotazione dei log", "controllo dei certificati", "migrazione dei dati",
          "pulizia dello spazio", "verifica dei permessi"]


def data(rng):
    return f"{rng.randint(1, 28)} {rng.choice(MESI)} 2026"


def filler(rng, n):
    return " ".join(rng.sample(FILLER, n))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--scale", type=int, default=1, help="moltiplica riunioni e procedure (note extra, domande invariate)")
    a = ap.parse_args()
    out = a.out
    rng = random.Random(SEED)
    notes = {}  # nome file -> testo
    F = {"servizi": {}, "incidenti": [], "decisioni": []}

    # --- servizi (40): gli attributi hanno due formulazioni, scelte a caso
    porte = rng.sample(range(2000, 9999), len(SERVIZI))
    cts = rng.sample(range(100, 400), len(SERVIZI))
    for i, s in enumerate(SERVIZI):
        f = {"porta": porte[i], "ct": cts[i], "versione": f"{rng.randint(1, 9)}.{rng.randint(0, 20)}.{rng.randint(0, 9)}",
             "giorni": rng.choice([7, 14, 21, 30, 60, 90]), "resp": rng.choice(PERSONE), "db": rng.choice(DB)}
        w = {k: rng.randint(0, 1) for k in ("porta", "ct", "versione", "giorni", "resp")}  # formulazione A/B
        f["w"] = w
        righe = [
            f"# Servizio {s}",
            f"{s} è uno dei servizi del laboratorio. " + filler(rng, 2),
            [f"Il servizio è raggiunto sulla porta {f['porta']}.", f"In ascolto su TCP/{f['porta']}."][w["porta"]],
            [f"Gira nel container {f['ct']}.", f"Ospitato su CT{f['ct']}."][w["ct"]],
            [f"Versione in produzione: {f['versione']}.", f"Attualmente alla {f['versione']}."][w["versione"]],
            [f"I backup vengono conservati per {f['giorni']} giorni.", f"Retention dei dump: {f['giorni']}gg."][w["giorni"]],
            [f"Il responsabile del servizio è {f['resp']}.", f"Referente: {f['resp']}."][w["resp"]],
            f"Usa {f['db']} per i dati. " + filler(rng, 3),
        ]
        coda = righe[2:]
        rng.shuffle(coda)  # ordine dei fatti variabile (il titolo e l'introduzione restano in testa)
        righe = righe[:2] + coda
        notes[f"servizio-{s.lower()}.md"] = "\n\n".join(righe) + "\n"
        F["servizi"][s] = f

    # --- incidenti (30): 20 servizi, alcuni con più incidenti; date uniche
    usate = set()
    serv_inc = rng.sample(SERVIZI, 20) + rng.sample(SERVIZI, 10)
    for n, s in enumerate(serv_inc, 1):
        while True:
            d = data(rng)
            if d not in usate:
                usate.add(d)
                break
        durata = rng.choice([12, 25, 38, 47, 55, 73, 90, 125, 160, 215])
        causa, corr = rng.choice(CAUSE), rng.choice(CORRETTIVE)
        t = (f"# Incidente {n:02d} — {s}, {d}\n\nIl {d} il servizio {s} è rimasto indisponibile per {durata} minuti. "
             f"La causa individuata è: {causa}. Azione correttiva: {corr}. " + filler(rng, 3) + "\n")
        notes[f"incidente-{n:02d}.md"] = t
        F["incidenti"].append({"n": n, "servizio": s, "data": d, "durata": durata, "causa": causa, "corr": corr})

    # --- decisioni (15)
    for n, (arg, sc, alt, mot) in enumerate(DECISIONI, 1):
        d = data(rng)
        t = (f"# Decisione {n:02d} — {arg}\n\nIl {d} è stato deciso di usare {sc} per {arg}. L'alternativa {alt} è stata scartata. "
             f"Motivo principale: {mot}. " + filler(rng, 3) + "\n")
        notes[f"decisione-{n:02d}.md"] = t
        F["decisioni"].append({"n": n, "argomento": arg, "scelta": sc, "alt": alt, "data": d, "motivo": mot})

    # --- riunioni (60): citano servizi di passaggio; 12 contengono proposte NON approvate con valori diversi (distrattori)
    for n in range(1, 61):
        d = data(rng)
        sv = rng.sample(SERVIZI, 3)
        parti = rng.sample(PERSONE, 3)
        body = [f"# Riunione {n:02d} — {d}", f"Presenti: {', '.join(parti)}.",
                f"Si è parlato di {sv[0]} e di {sv[1]}. " + filler(rng, 2)]
        if n <= 12:
            kind = n % 3
            if kind == 0:
                body.append(f"Per {sv[2]} è stata proposta la porta {rng.randint(2000, 9999)}, ma la proposta non è stata approvata.")
            elif kind == 1:
                body.append(f"Per {sv[2]} si è discusso di portare i backup a {rng.choice([3, 45, 120, 365])} giorni, senza decisione.")
            else:
                body.append(f"{rng.choice(PERSONE)} potrebbe diventare referente di {sv[2]}, da confermare.")
        body.append(f"Su {sv[2]} nessuna novità. " + filler(rng, 3))
        notes[f"riunione-{n:02d}.md"] = "\n\n".join(body) + "\n"

    # --- procedure (45)
    for n in range(1, 46):
        s, az = rng.choice(SERVIZI), rng.choice(AZIONI)
        t = (f"# Procedura {n:02d} — {az} di {s}\n\nQuesta procedura descrive il {az} del servizio {s}. "
             f"1. Avvisare i referenti. 2. Eseguire una copia di sicurezza. 3. Procedere con l'operazione. 4. Verificare i log. " + filler(rng, 4) + "\n")
        notes[f"procedura-{n:02d}.md"] = t

    # --- domande
    Q = []
    def q(tipo, dom, atteso, **kw):
        Q.append({"id": f"K{len(Q)+1:02d}", "tipo": tipo, "domanda": dom, "atteso": atteso, **kw})
    SV = F["servizi"]
    pick = rng.sample(SERVIZI, 12)
    # lookup semplici (formulazione "A": la nota usa le stesse parole della domanda) e con parafrasi ("B")
    attr = {"porta": ("Su quale porta risponde {s}?", lambda f: str(f["porta"])),
            "ct": ("In quale container gira {s}?", lambda f: str(f["ct"])),
            "versione": ("Che versione di {s} è in produzione?", lambda f: f["versione"].replace(".", r"\.")),
            "giorni": ("Per quanti giorni conserviamo i backup di {s}?", lambda f: rf"\b{f['giorni']}\b"),
            "resp": ("Chi è il responsabile di {s}?", lambda f: f["resp"].split()[1])}
    simple, parafr = [], []
    for k, (dom, fn) in attr.items():
        for w, dest, n in ((0, simple, 2), (1, parafr, 2)):
            ss = [s for s in rng.sample(SERVIZI, len(SERVIZI)) if SV[s]["w"][k] == w and s not in {x[0] for x in simple + parafr}][:n]
            for s in ss:
                dest.append((s, k))
    for s, k in simple:
        q("lookup", attr[k][0].format(s=s), attr[k][1](SV[s]), servizio=s, attr=k)
    for s, k in parafr:
        q("parafrasi", attr[k][0].format(s=s), attr[k][1](SV[s]), servizio=s, attr=k)
    # incidenti
    unici = [i for i in F["incidenti"] if sum(1 for j in F["incidenti"] if j["servizio"] == i["servizio"]) >= 2]
    for i in rng.sample(unici, 3):
        q("incidente", f"Quanto è durato l'incidente di {i['servizio']} del {i['data']}?", rf"\b{i['durata']}\b", servizio=i["servizio"])
    for i in rng.sample(F["incidenti"], 2):
        q("incidente", f"Qual è stata la causa dell'incidente del {i['data']}?", i["causa"], servizio=i["servizio"])
    # decisioni (per argomento, non per nome di servizio)
    for d in rng.sample(F["decisioni"], 2):
        q("decisione", f"Quale alternativa è stata scartata per {d['argomento']}?", d["alt"].split()[0])
    d = rng.choice(F["decisioni"])
    q("decisione", f"Quando è stata presa la decisione riguardante {d['argomento']}?", d["data"])
    # due passaggi: incidente -> servizio -> attributo
    for i, (k, dom) in zip(rng.sample(F["incidenti"], 3), (("resp", "Chi è il responsabile del servizio colpito dall'incidente del {d}?"),
                                                           ("porta", "Su quale porta risponde il servizio colpito dall'incidente del {d}?"),
                                                           ("ct", "In quale container gira il servizio che ha avuto l'incidente del {d}?"))):
        f = SV[i["servizio"]]
        q("due-passaggi", dom.format(d=i["data"]), attr[k][1](f), servizio=i["servizio"], attr=k)
    # assenti
    for s in ASSENTI:
        q("assente", f"Su quale porta risponde {s}?", "ASSENTE", servizio=s)

    # note extra (scale > 1): generatore separato, così note base e domande restano identiche
    r2 = random.Random(SEED + 1)
    for n in range(61, 60 * a.scale + 1):
        sv, parti = r2.sample(SERVIZI, 3), r2.sample(PERSONE, 3)
        notes[f"riunione-{n:03d}.md"] = (f"# Riunione {n:03d} — {data(r2)}\n\nPresenti: {', '.join(parti)}.\n\nSi è parlato di {sv[0]} e di {sv[1]}. "
                                        + filler(r2, 3) + f"\n\nSu {sv[2]} nessuna novità. " + filler(r2, 3) + "\n")
    for n in range(46, 45 * a.scale + 1):
        s_, az = r2.choice(SERVIZI), r2.choice(AZIONI)
        notes[f"procedura-{n:03d}.md"] = (f"# Procedura {n:03d} — {az} di {s_}\n\nQuesta procedura descrive il {az} del servizio {s_}. "
                                         "1. Avvisare i referenti. 2. Eseguire una copia di sicurezza. 3. Procedere con l'operazione. 4. Verificare i log. " + filler(r2, 4) + "\n")
    os.makedirs(os.path.join(out, "notes"), exist_ok=True)
    for name, t in notes.items():
        open(os.path.join(out, "notes", name), "w").write(t)
    with open(os.path.join(out, "questions.jsonl"), "w") as fh:
        for x in Q:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    json.dump(F, open(os.path.join(out, "facts.json"), "w"), ensure_ascii=False, indent=1)
    with open(os.path.join(out, "MANIFEST.sha256"), "w") as fh:
        for p in sorted(["questions.jsonl", "facts.json"] + [f"notes/{n}" for n in notes]):
            fh.write(hashlib.sha256(open(os.path.join(out, p), "rb").read()).hexdigest() + "  " + p + "\n")
    tot = sum(len(t) for t in notes.values())
    print(f"note={len(notes)} caratteri={tot} (~{tot//4} token a 4 car/token) domande={len(Q)}")
    import collections
    print(dict(collections.Counter(x["tipo"] for x in Q)))


if __name__ == "__main__":
    main()
