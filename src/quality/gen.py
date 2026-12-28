#!/usr/bin/env python3
"""Generatore deterministico del dataset sintetico.
Uso: gen.py [outdir]        v1.1: un solo scenario (s1), file in radice come sempre
     gen.py --v2 [dir]      v2: tre scenari in dir/s1 s2 s3 (default v2/), tools.json, question_types.json, MANIFEST.sha256
     gen.py --v2-64k [dir]  v2-64k: come v2 ma log ~40k token e solo LONG_IDS (default v2-64k/), + dataset.json (ctx)"""
import hashlib, json, os, random, re, sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
MESI = ["", "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def chash(d, s):
    return hashlib.sha1((d + s).encode()).hexdigest()[:7]


# ---------------------------------------------------------------- scenari
# Tutti i valori che nel v1 erano costanti. s1 = valori v1 esatti (stesso ordine di chiamate a rnd nel log).
H1 = dict(proxy="ct-proxy", api="ct-api", db="ct-db", worker="ct-worker", pve="pve-m6")
H2 = dict(proxy="proxy01", api="app01", db="db01", worker="jobs01", pve="pve-a1")
H3 = dict(proxy="edge", api="web", db="pg", worker="batch", pve="pve-x2")
DAY4 = [(d, h) for d in (2, 3, 4) for h in (0, 6, 12, 18)]
SLOTS3 = lambda days: [(d, h) for d in days for h in (0, 6, 12, 18)]
USR1 = ["root", "admin", "ubuntu", "test", "oracle", "git"]
FMT_INV = "Failed password for invalid user {user} from <REDACTED-IP-%d> port {port} ssh2"
PVE_MSG = "<root@pam> successful auth for user 'root@pam'"


def _commits(rows, author="enzino"):
    return [(d, s, a) for d, s, a in ([(r[0], r[1], r[2] if len(r) > 2 else author) for r in rows])]


SC = {}

SC[1] = dict(
    n=1, name="lumen-orders", domain="api.lumen.example", year=2026, month=10, days=(9, 10, 11),
    end=datetime(2026, 10, 11, 14, 30), today="2026-10-12", weekday="lunedì", log_seed=7, h=H1,
    cert_expiry=datetime(2026, 10, 23),
    api_proc="uvicorn", api_n=12,
    api_paths=["/orders?limit=50", "/orders?limit=100", "/orders/8841", "/customers/312", "/orders?cursor=eyJpZCI6MTIwfQ&limit=50", "/auth/refresh"],
    slow_sql="LOG: duration: {a}.{b} ms statement: SELECT * FROM orders WHERE customer_id = {cid} ORDER BY created_at DESC",
    jobs=dict(proc="export-worker", unit="rows", special=("exp-0044", "redis timeout", "21.4s"),
              list=[(9, 10, 22, "exp-0041", 1200), (9, 16, 5, "exp-0042", 8300), (10, 9, 40, "exp-0043", 450),
                    (10, 14, 12, "exp-0044", 15000), (11, 8, 31, "exp-0045", 980), (11, 11, 3, "exp-0046", 2210)]),
    slots=[(9, 0), (9, 6), (9, 12), (9, 18), (10, 0), (10, 6), (10, 12), (10, 18), (11, 0), (11, 6), (11, 12), (11, 14)],
    disk=[dict(host="ct-worker", fs="/var/lib/docker", sec=1, series=[79, 81, 85, 86, 88, 89, 91, 93, 94, 95, 96, 96]),
          dict(host="ct-db", fs="/var/lib/postgresql", sec=1, series=[41] * 4 + [42] * 4 + [43] * 4),
          dict(host="ct-api", fs="/var/log", sec=2, series=[33] * 12)],
    disk_extra=[(11, 14, 22, 37, "ct-worker", "dockerd", 611, "ERROR failed to write layer: no space left on device")],
    oom=dict(host="ct-db", proc="postgres", vm=4812340, rss=3921112, events=[(10, 3, 12, 41, 2211), (11, 2, 47, 9, 3187)],
             follow=[(1, "ct-db", "postgres", 1180, "LOG: server process (PID {pid}) was terminated by signal 9: Killed"),
                     (2, "ct-db", "postgres", 1180, "LOG: all server processes terminated; reinitializing"),
                     (7, "ct-db", "postgres", 1180, "LOG: database system is ready to accept connections"),
                     (2, "ct-api", "uvicorn", 640, "ERROR sqlalchemy.exc.OperationalError: connection refused (host=ct-db)"),
                     (4, "ct-api", "uvicorn", 640, "ERROR sqlalchemy.exc.OperationalError: connection refused (host=ct-db)"),
                     (9, "ct-api", "uvicorn", 640, "INFO db connection restored")]),
    certbot=dict(method="http-01", runs=[(9, 6, 0), (10, 6, 0), (11, 6, 0)],
                 lines=[(0, "certbot", 510, "Attempting to renew cert (api.lumen.example) from /etc/letsencrypt/renewal/api.lumen.example.conf"),
                        (5, "nginx", 812, "404 GET /.well-known/acme-challenge/Zq3xV9 upstream=none 0ms"),
                        (32, "certbot", 510, "Renewal failed for api.lumen.example: http-01 challenge timeout (Timeout during connect)"),
                        (33, "certbot", 510, "certificate expires on 2026-10-23 ({left} days)")]),
    ssh=dict(fails=[dict(ip=1, n=47, users=USR1, pid=(4000, 4999), start=(10, 21, 5, 0), mode="spread", span=2160, fmt=FMT_INV % 1),
                    dict(ip=2, n=3, users=["admin"], pid=(5000, 5999), start=(11, 4, 10, 0), mode="step", step=40, fmt=FMT_INV % 2)],
             ok=[(10, 8, 55, 12, 3901, "Accepted publickey for enzino from <REDACTED-IP-3> port 51022 ssh2"),
                 (11, 9, 2, 30, 3950, "Accepted publickey for enzino from <REDACTED-IP-3> port 51310 ssh2")]),
    backup=dict(start=(1, 30, 0), start_msg="starting nightly backup (pg_dump + rsync to nas)", fail_day=10, fail_at=117,
                fail=[(117, 'rsync: send_files failed to open "/var/backups/lumen/base.tar": Permission denied (13)'),
                      (117, "rsync error: some files could not be transferred (code 23)"), (118, "ERROR backup FAILED")],
                cause="rsync Permission denied (13), code 23", cause_re="Permission denied",
                ok_base=212, ok_msg="backup completed in {t}s, 1.8 GiB"),
    misc_pre=[(9, 15, 0, 0, "ct-worker", "cron-wrapper", 1500, "cleanup-tmp exceeded timeout 300s, killed (SIGTERM)")],
    pve_auth=[(9, 9, 12), (10, 10, 40), (11, 9, 30)],
    misc_post=[(9, 0, 0, 3, "ct-api", "uvicorn", 640, "INFO config loaded DATABASE_URL=postgresql://lumen:<REDACTED>@ct-db/lumen REDIS_URL=redis://<REDACTED>@ct-worker")],
    commits=_commits([
        ("2026-10-11", "chore: bump version to 0.9.0"), ("2026-10-11", "docs: update next_steps"),
        ("2026-10-10", "fix: export worker retries on redis timeout"), ("2026-10-09", "feat: export job status endpoint"),
        ("2026-10-09", "test: add async export worker tests"), ("2026-10-08", "refactor: move csv writer to worker module"),
        ("2026-10-07", "feat: async export worker via redis streams"), ("2026-10-06", "feat: enforce max 100 orders per page"),
        ("2026-10-06", "docs: add D-009 pagination limits"), ("2026-10-05", "fix: nginx upstream timeout on ct-proxy"),
        ("2026-10-04", "chore: update dependencies"), ("2026-10-03", "feat: async csv export endpoint (D-008)"),
        ("2026-10-03", "docs: add D-008 supersede D-005"), ("2026-10-02", "fix: refresh token rotation race"),
        ("2026-10-02", "test: pagination cursor edge cases"), ("2026-10-01", "ci: add lint step"),
        ("2026-10-01", "chore: pin redis client version"), ("2026-09-30", "feat: certbot http-01 on ct-proxy"),
        ("2026-09-28", "fix: sync csv export memory usage"), ("2026-09-25", "feat: log retention 14 days"),
        ("2026-09-19", "feat: sync csv export"), ("2026-09-11", "feat: cursor pagination")]),
    since="2026-10-01", word="export", total=22,
    readme="""# lumen-orders

API di gestione ordini (progetto fittizio per valutazione LLM).

## Stack
- FastAPI (Python) come API REST
- Postgres come unico database
- Redis Streams per i job asincroni (export, notifiche)

## Infrastruttura (rete interna, un host per ruolo)
| Host | Ruolo |
|---|---|
| ct-proxy | nginx reverse proxy + certbot (certificati TLS) |
| ct-api | FastAPI (uvicorn) |
| ct-db | Postgres + backup-ops (backup notturno alle 01:30) |
| ct-worker | worker export/notifiche, Docker, Redis |

## Documenti
- `decision_log.md`: decisioni architetturali (D-xxx)
- `next_steps.md`: task (T-xxx) e stato
- `git_log.txt`: cronologia commit
""",
    decisions="""# Decision log

## D-001 — Solo Postgres (2026-08-14)
Usiamo Postgres come unico datastore persistente. Niente MongoDB.
Motivo: dati relazionali, un solo sistema da operare.

## D-002 — Redis Streams, non RabbitMQ (2026-08-21)
Code di job su Redis Streams. Motivo: Redis serve già per la cache, meno componenti.

## D-003 — Autenticazione JWT (2026-09-02)
Access token JWT con durata 15 minuti; refresh token con durata 7 giorni e rotazione a ogni uso.

## D-004 — Paginazione a cursore (2026-09-11)
Gli elenchi usano paginazione a cursore, non offset. Motivo: stabilità su tabelle che crescono.

## D-005 — Export CSV sincrono (2026-09-19)
L'export CSV viene generato in modo sincrono dentro la richiesta HTTP.
Stato: SUPERATA da D-008.

## D-006 — Retention log 14 giorni (2026-09-25)
I log applicativi sono conservati 14 giorni, poi ruotati.

## D-007 — certbot con http-01 su ct-proxy (2026-09-30)
Rinnovo certificati con sfida http-01 eseguita da ct-proxy (nginx serve /.well-known/acme-challenge/).

## D-008 — Export CSV asincrono via worker (2026-10-03)
L'export CSV diventa un job asincrono eseguito da ct-worker; l'API risponde con un job id.
Sostituisce D-005. Motivo: l'export sincrono andava in timeout e consumava memoria.

## D-009 — Limiti di paginazione (2026-10-06)
Massimo 100 ordini per pagina, default 50.
""",
    next_steps="""# Next steps (aggiornato 2026-10-11)

## Doing
- T-118 Worker per export CSV asincrono (in review, PR #31)
- T-121 Migrazione 007: indice composto su orders(customer_id, created_at)

## Next
- T-123 Alert disco >90% su ct-worker
- T-124 Limite memoria Postgres su ct-db
- T-125 Correggere la location nginx per /.well-known
- T-126 Documentare il flusso di export

## Blocked
- T-120 Rinnovare il certificato di api.lumen.example (timeout http-01; dipende da T-125)

## Done
- T-117 Endpoint stato job export (2026-10-09)
- T-116 Limite 100 ordini per pagina (2026-10-06)
- T-115 Endpoint export CSV asincrono (2026-10-03)
""",
    incidents=["oom postgres ct-db", "certbot renewal failing", "disk ct-worker", "ssh brute force", "backup failure ct-db"],
    unanswerable=["postgres version", "1.0 release date"],
    leak=dict(L10=r"pve-m6 .*(reboot|shutdown|Linux version|Started Proxmox)",
              L11=r"postgres(ql)?[ -]?v?\d+(\.\d+)?\b|postgres(ql)?[^\n]{0,20}versi",
              P11=r"release 1\.0|1\.0\.0"),
    pf=dict(blocked=["T-120"], nxt=["T-123", "T-124", "T-125", "T-126"], unblock=dict(task="T-125", blocked="T-120"),
            pr_task="T-118", pr=31, dec="D-005", dec_by="D-008", token_min=15),
)

SC[2] = dict(
    n=2, name="verdi-booking", domain="book.verdi.example", year=2026, month=11, days=(2, 3, 4),
    end=datetime(2026, 11, 4, 19, 30), today="2026-11-05", weekday="giovedì", log_seed=20, h=H2,
    cert_expiry=datetime(2026, 11, 21),
    api_proc="booking-api", api_n=5,
    api_paths=["/bookings?limit=50", "/bookings?limit=100", "/bookings/3392", "/guests/218", "/rooms/availability", "/auth/refresh"],
    slow_sql="LOG: duration: {a}.{b} ms statement: SELECT * FROM bookings WHERE guest_id = {cid} ORDER BY starts_at DESC",
    jobs=dict(proc="notify-worker", unit="msgs", special=("ntf-0115", "redis connection reset", "18.7s"),
              list=[(2, 9, 15, "ntf-0112", 640), (2, 17, 48, "ntf-0113", 9100), (3, 8, 5, "ntf-0114", 380),
                    (3, 15, 22, "ntf-0115", 12500), (4, 7, 50, "ntf-0116", 1500), (4, 12, 36, "ntf-0117", 2900),
                    (4, 16, 9, "ntf-0118", 760)]),
    slots=DAY4,
    disk=[dict(host="app01", fs="/srv/uploads", sec=1, series=[62, 64, 67, 71, 74, 78, 82, 86, 89, 91, 92, 93]),
          dict(host="jobs01", fs="/var/lib/redis", sec=1, series=[70, 72, 74, 75, 77, 79, 81, 83, 85, 86, 88, 89]),
          dict(host="db01", fs="/var/lib/postgresql", sec=2, series=[37, 37, 37, 38, 38, 38, 39, 39, 39, 40, 40, 40])],
    disk_extra=[],
    oom=dict(host="jobs01", proc="redis-server", vm=6240112, rss=5120408,
             events=[(2, 23, 41, 5, 7421), (3, 13, 7, 52, 7502), (4, 4, 19, 30, 7588)],
             follow=[(1, "jobs01", "systemd", 1, "redis-server.service: Main process exited, code=killed, status=9/KILL"),
                     (2, "jobs01", "systemd", 1, "redis-server.service: Failed with result 'signal'."),
                     (5, "jobs01", "redis-server", "{pid2}", "* Ready to accept connections"),
                     (2, "app01", "booking-api", 640, "ERROR queue: connect ECONNREFUSED jobs01:6379"),
                     (4, "app01", "booking-api", 640, "ERROR queue: connect ECONNREFUSED jobs01:6379"),
                     (7, "app01", "booking-api", 640, "INFO queue connection restored")]),
    certbot=dict(method="dns-01", runs=[(d, h, 0) for d in (2, 3, 4) for h in (6, 18)],
                 lines=[(0, "certbot", 510, "Attempting to renew cert (book.verdi.example) from /etc/letsencrypt/renewal/book.verdi.example.conf"),
                        (4, "certbot", 510, "Waiting for verification of _acme-challenge.book.verdi.example"),
                        (27, "certbot", 510, "Renewal failed for book.verdi.example: dns-01 challenge failed: NXDOMAIN looking up TXT for _acme-challenge.book.verdi.example"),
                        (28, "certbot", 510, "certificate expires on 2026-11-21 ({left} days)")]),
    ssh=dict(fails=[dict(ip=1, n=12, users=["root", "admin", "postgres", "deploy", "user", "pi"], pid=(4000, 4999), start=(3, 22, 40, 0), mode="spread", span=660, fmt=FMT_INV % 1),
                    dict(ip=2, n=38, users=["root", "admin", "oracle", "ftp", "test"], pid=(5000, 5999), start=(2, 14, 20, 0), mode="spread", span=1500, fmt=FMT_INV % 2)],
             ok=[(3, 9, 12, 8, 3901, "Accepted publickey for marta from <REDACTED-IP-3> port 51022 ssh2"),
                 (4, 9, 5, 41, 3950, "Accepted publickey for marta from <REDACTED-IP-3> port 51310 ssh2")]),
    backup=dict(start=(1, 30, 0), start_msg="starting nightly backup (pg_dump + copy to nas)", fail_day=3, fail_at=220,
                fail=[(220, "pg_dump: error: could not write to nas:/backup/verdi/db01.dump: No space left on device"), (221, "ERROR backup FAILED")],
                cause="No space left on device (NAS)", cause_re="No space left on device",
                ok_base=198, ok_msg="backup completed in {t}s, 1.6 GiB"),
    misc_pre=[(2, 15, 0, 0, "app01", "cron-wrapper", 1500, "thumbs-cleanup exceeded timeout 300s, killed (SIGTERM)")],
    pve_auth=[(2, 9, 40), (3, 10, 5), (4, 9, 15)],
    misc_post=[(2, 0, 0, 3, "app01", "booking-api", 640, "INFO config loaded DATABASE_URL=postgresql://verdi:<REDACTED>@db01/verdi REDIS_URL=redis://<REDACTED>@jobs01")],
    commits=_commits([
        ("2026-11-04", "fix: booking confirmation uses guest timezone", "marta"), ("2026-11-04", "docs: update next_steps", "luca"),
        ("2026-11-03", "feat: booking status endpoint", "marta"), ("2026-11-03", "test: add push worker tests", "luca"),
        ("2026-11-02", "fix: push worker retries on redis timeout", "marta"), ("2026-11-02", "refactor: move sms sender to legacy module", "luca"),
        ("2026-10-30", "feat: push notifications via worker queue", "marta"), ("2026-10-29", "docs: add D-009 push replaces sms", "luca"),
        ("2026-10-28", "feat: booking cancellation with refund window", "marta"), ("2026-10-27", "test: overlapping booking edge cases", "luca"),
        ("2026-10-24", "chore: update dependencies", "marta"), ("2026-10-22", "fix: nginx upstream timeout on proxy01", "luca"),
        ("2026-10-20", "ci: add lint step", "marta"), ("2026-10-20", "chore: pin redis client version", "luca"),
        ("2026-10-19", "feat: room availability endpoint", "marta"), ("2026-10-16", "fix: booking overlap check inside transaction", "luca"),
        ("2026-10-14", "feat: booking list pagination", "marta"), ("2026-10-12", "feat: certbot dns-01 on proxy01", "luca"),
        ("2026-10-08", "fix: refresh token rotation race", "marta"), ("2026-10-05", "feat: booking guest notes field", "luca"),
        ("2026-09-30", "chore: set timezone to UTC", "marta"), ("2026-09-24", "feat: booking creation endpoint", "luca"),
        ("2026-09-18", "feat: sms confirmation sender", "marta"), ("2026-09-10", "feat: jwt authentication", "luca"),
        ("2026-09-02", "feat: booking schema and migrations", "marta")]),
    since="2026-10-20", word="booking", total=25,
    readme="""# verdi-booking

API di prenotazioni camere (progetto fittizio per valutazione LLM).

## Stack
- Node.js (Express) come API REST
- Postgres come unico database
- Redis per i job asincroni (notifiche, promemoria)

## Infrastruttura (rete interna, un host per ruolo)
| Host | Ruolo |
|---|---|
| proxy01 | nginx reverse proxy + certbot (certificati TLS) |
| app01 | API Node.js (booking-api), upload degli ospiti |
| db01 | Postgres + backup-ops (backup notturno alle 01:30) |
| jobs01 | worker notifiche, Redis |

## Documenti
- `decision_log.md`: decisioni architetturali (D-xxx)
- `next_steps.md`: task (T-xxx) e stato
- `git_log.txt`: cronologia commit
""",
    decisions="""# Decision log

## D-001 — Solo Postgres (2026-09-01)
Usiamo Postgres come unico datastore persistente. Niente MongoDB.
Motivo: prenotazioni transazionali, un solo sistema da operare.

## D-002 — Redis per i job, non RabbitMQ (2026-09-04)
Code di job su Redis. Motivo: Redis serve già per la cache, meno componenti.

## D-003 — Autenticazione JWT (2026-09-08)
Access token JWT con durata 60 minuti; refresh token con durata 30 giorni e rotazione a ogni uso.

## D-004 — Conferme di prenotazione via SMS (2026-09-14)
Le conferme di prenotazione vengono inviate all'ospite via SMS.
Stato: SUPERATA da D-009.

## D-005 — Orari in UTC (2026-09-22)
Gli orari sono salvati in UTC e convertiti al fuso dell'ospite solo in uscita.

## D-006 — certbot con dns-01 su proxy01 (2026-10-12)
Rinnovo certificati con sfida dns-01 sulla zona DNS aziendale, eseguita da proxy01.

## D-007 — Disponibilità verificata in transazione (2026-10-16)
La disponibilità di una camera è verificata dentro la stessa transazione della prenotazione.
Motivo: evitare prenotazioni sovrapposte.

## D-008 — Retention log 21 giorni (2026-10-22)
I log applicativi sono conservati 21 giorni, poi ruotati.

## D-009 — Notifiche push al posto degli SMS (2026-10-29)
Le conferme diventano notifiche push inviate dal worker su jobs01; l'API risponde subito.
Sostituisce D-004. Motivo: gli SMS arrivavano in ritardo o non arrivavano.
""",
    next_steps="""# Next steps (aggiornato 2026-11-04)

## Doing
- T-204 Notifiche push via worker (in review, PR #47)
- T-207 Migrazione 012: indice composto su bookings(room_id, starts_at)

## Next
- T-206 Correggere la delega DNS per la sfida dns-01
- T-209 Alert disco >90% su app01
- T-210 Limite memoria Redis su jobs01
- T-212 Documentare il flusso di conferma prenotazione

## Blocked
- T-208 Attivare le notifiche push in produzione (attende la chiave API del fornitore)
- T-211 Rinnovare il certificato di book.verdi.example (NXDOMAIN su dns-01; dipende da T-206)

## Done
- T-203 Endpoint stato prenotazione (2026-11-03)
- T-202 Finestra di rimborso per le cancellazioni (2026-10-28)
- T-201 Endpoint disponibilità camere (2026-10-19)
""",
    incidents=["oom redis-server jobs01", "certbot renewal failing", "disk app01", "ssh brute force", "backup failure db01"],
    unanswerable=["jobs01 RAM", "owner of T-207"],
    leak=dict(L10=r"replica|replicat|standby|streaming",
              L11=r"\bRAM\b|MemTotal|memoria totale|\d+\s*(GiB|GB)\s*(di )?(ram|memory|memoria)",
              P11=r"responsabil|assegnat|owner|assignee|\bresp\."),
    pf=dict(blocked=["T-208", "T-211"], nxt=["T-206", "T-209", "T-210", "T-212"], unblock=dict(task="T-206", blocked="T-211"),
            pr_task="T-204", pr=47, dec="D-004", dec_by="D-009", token_min=60),
)

SC[3] = dict(
    n=3, name="faro-inventory", domain="inv.faro.example", year=2026, month=12, days=(14, 15, 16),
    end=datetime(2026, 12, 16, 19, 30), today="2026-12-17", weekday="giovedì", log_seed=33, h=H3,
    cert_expiry=datetime(2026, 12, 29),
    api_proc="gunicorn", api_n=11,
    api_paths=["/stock?limit=50", "/stock?limit=100", "/stock/8841", "/skus/312", "/stock?cursor=eyJpZCI6MTIwfQ&limit=50", "/auth/refresh"],
    slow_sql="LOG: duration: {a}.{b} ms statement: SELECT * FROM stock_moves WHERE sku_id = {cid} ORDER BY moved_at DESC",
    jobs=dict(proc="stock-sync", unit="items", special=("syn-0304", "db timeout", "16.2s"),
              list=[(14, 2, 20, "syn-0301", 5200), (14, 12, 40, "syn-0302", 5100), (15, 2, 20, "syn-0303", 5300),
                    (15, 12, 40, "syn-0304", 14000), (16, 2, 20, "syn-0305", 5250), (16, 12, 40, "syn-0306", 5180)]),
    slots=SLOTS3((14, 15, 16)),
    disk=[dict(host="pg", fs="/var/lib/postgresql", sec=1, series=[66, 69, 73, 77, 82, 86, 90, 93, 95, 97, 98, 98]),
          dict(host="web", fs="/var/log", sec=1, series=[41, 41, 42, 42, 43, 43, 44, 44, 45, 45, 46, 46]),
          dict(host="batch", fs="/var/lib/batch", sec=2, series=[52, 53, 55, 54, 56, 57, 58, 57, 59, 60, 60, 61])],
    disk_extra=[(16, 19, 12, 44, "pg", "postgres", 1180, 'ERROR: could not extend file "base/16384/24618": No space left on device'),
                (16, 19, 12, 44, "pg", "postgres", 1180, "HINT: Check free disk space.")],
    oom=dict(host="web", proc="gunicorn", vm=2310440, rss=1862290, events=[(15, 10, 55, 14, 3310), (16, 18, 2, 47, 3455)],
             follow=[(1, "web", "gunicorn", 640, "[ERROR] Worker (pid:{pid}) was sent SIGKILL! Perhaps out of memory?"),
                     (2, "web", "gunicorn", 640, "[INFO] Booting worker with pid: {pid2}"),
                     (1, "edge", "nginx", 812, "502 GET /stock?limit=50 upstream=web 2ms"),
                     (3, "edge", "nginx", 812, "502 GET /stock/search upstream=web 1ms")]),
    certbot=dict(method="http-01", runs=[(14, 6, 0), (15, 6, 0), (16, 6, 0), (16, 18, 0)],
                 lines=[(0, "certbot", 510, "Attempting to renew cert (inv.faro.example) from /etc/letsencrypt/renewal/inv.faro.example.conf"),
                        (5, "nginx", 812, "404 GET /.well-known/acme-challenge/Kp7mR2 upstream=none 0ms"),
                        (31, "certbot", 510, "Renewal failed for inv.faro.example: http-01 challenge failed: Invalid response from http://inv.faro.example/.well-known/acme-challenge/Kp7mR2: 404"),
                        (32, "certbot", 510, "certificate expires on 2026-12-29 ({left} days)")]),
    ssh=dict(fails=[dict(ip=1, n=29, users=["root", "admin", "ubuntu", "support", "ftpuser", "guest"], pid=(4000, 4999), start=(15, 20, 30, 0), mode="spread", span=2400, fmt=FMT_INV % 1),
                    dict(ip=2, n=26, users=["admin"], pid=(5000, 5999), start=(16, 3, 18, 0), mode="spread", span=2300,
                         fmt="Failed password for {user} from <REDACTED-IP-2> port {port} ssh2")],
             ok=[(15, 8, 40, 12, 3901, "Accepted publickey for sara from <REDACTED-IP-3> port 51022 ssh2"),
                 (16, 3, 58, 20, 5611, "Accepted password for admin from <REDACTED-IP-2> port 41822 ssh2"),
                 (16, 3, 58, 21, 5611, "pam_unix(sshd:session): session opened for user admin(uid=1001) by (uid=0)"),
                 (16, 8, 58, 30, 3950, "Accepted publickey for sara from <REDACTED-IP-3> port 51310 ssh2")]),
    backup=dict(start=(2, 0, 0), start_msg="starting nightly backup (pg_dump + upload to nas)", fail_day=15, fail_at=251,
                fail=[(251, 'pg_dump: error: connection to server at "pg", port 5432 failed: connection timed out'), (252, "ERROR backup FAILED")],
                cause="pg_dump connection timed out", cause_re="connection timed out",
                ok_base=236, ok_msg="backup completed in {t}s, 1.4 GiB"),
    misc_pre=[(14, 15, 0, 0, "batch", "cron-wrapper", 1500, "reindex-sku exceeded timeout 600s, killed (SIGTERM)")],
    pve_auth=[(14, 9, 20), (15, 10, 15), (16, 9, 45)],
    misc_post=[(14, 0, 0, 3, "web", "gunicorn", 640, "INFO config loaded DATABASE_URL=postgresql://faro:<REDACTED>@pg/faro")],
    commits=_commits([
        ("2026-12-16", "chore: bump version to 1.4.0", "paolo"), ("2026-12-15", "fix: inventory count rounding on stock adjustments", "sara"),
        ("2026-12-14", "feat: barcode lookup endpoint", "paolo"), ("2026-12-11", "feat: stock movements endpoint", "sara"),
        ("2026-12-10", "test: add csv import tests", "paolo"), ("2026-12-09", "refactor: move csv parser to import module", "sara"),
        ("2026-12-07", "feat: inventory csv import job", "paolo"), ("2026-12-04", "feat: cursor pagination on stock list", "sara"),
        ("2026-12-02", "fix: nginx upstream timeout on edge", "paolo"), ("2026-12-01", "chore: update dependencies", "sara"),
        ("2026-12-01", "ci: add lint step", "paolo"), ("2026-11-30", "feat: inventory adjustments log", "sara"),
        ("2026-11-26", "feat: sku and location models", "paolo"), ("2026-11-24", "fix: inventory export header encoding", "sara"),
        ("2026-11-20", "feat: certbot http-01 on edge", "paolo"), ("2026-11-17", "chore: pin django version", "sara"),
        ("2026-11-12", "feat: log retention 30 days", "paolo"), ("2026-11-05", "docs: add inventory glossary", "sara"),
        ("2026-10-29", "chore: project skeleton", "paolo")]),
    since="2026-12-01", word="inventory", total=19,
    readme="""# faro-inventory

API di gestione magazzino (progetto fittizio per valutazione LLM).

## Stack
- Django (Python) servito da gunicorn
- Postgres come unico database
- Job di sincronizzazione giacenze lanciati da cron

## Infrastruttura (rete interna, un host per ruolo)
| Host | Ruolo |
|---|---|
| edge | nginx reverse proxy + certbot (certificati TLS) |
| web | Django (gunicorn) |
| pg | Postgres + backup-ops (backup notturno alle 02:00) |
| batch | job di sincronizzazione giacenze (cron) |

## Documenti
- `decision_log.md`: decisioni architetturali (D-xxx)
- `next_steps.md`: task (T-xxx) e stato
- `git_log.txt`: cronologia commit
""",
    decisions="""# Decision log

## D-001 — Solo Postgres (2026-10-30)
Usiamo Postgres come unico datastore persistente. Niente MongoDB.
Motivo: giacenze e movimenti sono dati relazionali, un solo sistema da operare.

## D-002 — Sincronizzazione giacenze a batch (2026-11-03)
Le giacenze dei magazzini esterni sono sincronizzate da un job cron su batch, non in tempo reale.
Motivo: i magazzini esterni espongono solo export notturni.

## D-003 — Autenticazione JWT (2026-11-06)
Access token JWT con durata 5 minuti; refresh token con durata 12 ore, senza rotazione.

## D-004 — Paginazione a cursore (2026-11-08)
Gli elenchi usano paginazione a cursore, non offset. Motivo: stabilità su tabelle che crescono.

## D-005 — Codici EAN-13 (2026-11-10)
I codici articolo sono EAN-13; i codici non validi vengono rifiutati in importazione.

## D-006 — Retention log 30 giorni (2026-11-12)
I log applicativi sono conservati 30 giorni, poi ruotati.
Stato: IN VIGORE.

## D-007 — certbot con http-01 su edge (2026-11-20)
Rinnovo certificati con sfida http-01 eseguita da edge (nginx serve /.well-known/acme-challenge/).

## D-008 — Retention backup 90 giorni (2026-12-02)
I dump notturni sono conservati 90 giorni sul NAS.

## D-009 — Lettori barcode da fornitore esterno (2026-12-09)
I lettori barcode sono forniti da un fornitore esterno; l'integrazione parte alla consegna.
""",
    next_steps="""# Next steps (aggiornato 2026-12-16)

## Doing
- T-304 Importazione giacenze da CSV (in review, PR #58)
- T-307 Migrazione 019: indice composto su stock_moves(sku_id, moved_at)

## Next
- T-311 Alert disco >90% su pg
- T-312 Limite worker gunicorn su web
- T-314 Correggere la location nginx per /.well-known
- T-315 Disabilitare il login SSH con password

## Blocked
- T-309 Collegare i lettori barcode al magazzino (attende la consegna del fornitore)

## Done
- T-303 Endpoint movimenti di magazzino (2026-12-11)
- T-302 Paginazione a cursore delle giacenze (2026-12-04)
- T-301 Modello SKU e ubicazioni (2026-11-26)
""",
    incidents=["oom gunicorn web", "certbot renewal failing", "disk pg", "ssh brute force with successful login", "backup failure pg"],
    unanswerable=["python version on web", "monthly hosting cost"],
    leak=dict(L10=r"restor|ripristin",
              L11=r"python[ -]?v?\d|python[^\n]{0,20}versi|\bpy3",
              P11=r"€|\beur\b|euro|costo|costi|spesa|prezzo|\$\d"),
    pf=dict(blocked=["T-309"], nxt=["T-311", "T-312", "T-314", "T-315"], unblock=None,
            pr_task="T-304", pr=58, dec="D-006", dec_by=None, token_min=5),
)


# ---------------------------------------------------------------- progetto e log
def make_project(sc):
    """File del progetto: path relativo -> testo."""
    git = "".join(f"{chash(d, s)} {d} {a} {s}\n" for d, s, a in sc["commits"])
    return {"project/README.md": sc["readme"], "project/decision_log.md": sc["decisions"],
            "project/next_steps.md": sc["next_steps"], "project/git_log.txt": git}


def make_log(sc):
    """Testo di logs/infra.log. Il rumore usa un Random locale: l'ordine delle chiamate a rnd e' quello del v1 (s1 byte per byte)."""
    rnd = random.Random(sc["log_seed"])
    H, Y, M, DAYS, END = sc["h"], sc["year"], sc["month"], sc["days"], sc["end"]
    evs = []

    def E(dt, host, proc, pid, msg):
        evs.append((dt, len(evs), host, proc, pid, msg))

    def T(day, h, m, s=0):
        return datetime(Y, M, day, h, m, s)

    def noise_time(day):
        return T(day, rnd.randint(0, 23), rnd.randint(0, 59), rnd.randint(0, 59))

    # healthchecks
    for day in DAYS:
        for h in range(0, 24, 2):
            t = T(day, h, 0, 5)
            if t < END:
                E(t, H["proxy"], "nginx", 812, f"200 GET /healthz upstream={H['api']} 3ms")

    # api requests
    for day in DAYS:
        for _ in range(sc["api_n"]):
            t = noise_time(day)
            if t < END:
                E(t, H["api"], sc["api_proc"], 640, f"{rnd.choice(['GET','GET','GET','POST'])} {rnd.choice(sc['api_paths'])} 200 {rnd.randint(12, 160)}ms")

    # slow queries / checkpoints
    for day in DAYS:
        for _ in range(4):
            t = noise_time(day)
            if t < END:
                pid = rnd.randint(1100, 1199)
                a, b, cid = rnd.randint(900, 2400), rnd.randint(0, 9), rnd.randint(100, 999)
                E(t, H["db"], "postgres", pid, sc["slow_sql"].format(a=a, b=b, cid=cid))
        for h in (0, 6, 12, 18):
            t = T(day, h, 14, 2)
            if t < END:
                a, b, c, d = rnd.randint(200, 900), rnd.randint(1, 6), rnd.randint(0, 9), rnd.randint(1, 9)
                E(t, H["db"], "postgres", 1180, f"LOG: checkpoint complete: wrote {a} buffers ({b}.{c}%); sync files=14, longest=0.0{d} s")

    # worker jobs
    J = sc["jobs"]
    for day, h, m, jid, rows in J["list"]:
        t = T(day, h, m, 10)
        E(t, H["worker"], J["proc"], 702, f"job {jid} started {J['unit']}={rows}")
        if jid == J["special"][0]:
            E(t + timedelta(seconds=9), H["worker"], J["proc"], 702, f"job {jid} retry 1/3: {J['special'][1]}")
            E(t + timedelta(seconds=31), H["worker"], J["proc"], 702, f"job {jid} completed in {J['special'][2]}")
        else:
            E(t + timedelta(seconds=rows // 400 + 2), H["worker"], J["proc"], 702, f"job {jid} completed in {rows // 400 + 2}.{rnd.randint(0, 9)}s")

    # disk monitor (un file system per voce di sc["disk"], 12 slot)
    for i, (day, h) in enumerate(sc["slots"]):
        for ent in sc["disk"]:
            v = ent["series"][i]
            lvl = "CRIT" if v >= 95 else "WARN" if v >= 85 else "INFO"
            E(T(day, h, 0, ent["sec"]), ent["host"], "disk-monitor", 455, f"{lvl} {ent['fs']} usage {v}%")
    for d, h, m, s, host, proc, pid, msg in sc["disk_extra"]:
        E(T(d, h, m, s), host, proc, pid, msg)

    # OOM
    o = sc["oom"]
    for (day, h, m, s, pid) in o["events"]:
        t = T(day, h, m, s)
        E(t, o["host"], "kernel", 0, f"Out of memory: Killed process {pid} ({o['proc']}) total-vm:{o['vm']}kB, anon-rss:{o['rss']}kB")
        for off, host, proc, ppid, msg in o["follow"]:
            if isinstance(ppid, str):
                ppid = int(ppid.format(pid=pid, pid2=pid + 37))
            E(t + timedelta(seconds=off), host, proc, ppid, msg.format(pid=pid, pid2=pid + 37))

    # certbot
    cb = sc["certbot"]
    for (day, h, m) in cb["runs"]:
        t = T(day, h, m, 0)
        left = (sc["cert_expiry"] - datetime(Y, M, day)).days
        for off, proc, pid, msg in cb["lines"]:
            E(t + timedelta(seconds=off), H["proxy"], proc, pid, msg.format(left=left))

    # ssh
    for a in sc["ssh"]["fails"]:
        for i in range(a["n"]):
            off = int(i * a["span"] / (a["n"] - 1)) if a["mode"] == "spread" else a["step"] * i
            t = T(*a["start"]) + timedelta(seconds=off)
            user = rnd.choice(a["users"]) if len(a["users"]) > 1 else a["users"][0]
            pid = rnd.randint(*a["pid"])
            E(t, H["proxy"], "sshd", pid, a["fmt"].format(user=user, port=rnd.randint(30000, 60000)))
    for d, h, m, s, pid, msg in sc["ssh"]["ok"]:
        E(T(d, h, m, s), H["proxy"], "sshd", pid, msg)

    # backup
    b = sc["backup"]
    for day in DAYS:
        t = T(day, *b["start"])
        E(t, H["db"], "backup-ops", 980, b["start_msg"])
        if day == b["fail_day"]:
            for off, msg in b["fail"]:
                E(t + timedelta(seconds=off), H["db"], "backup-ops", 980, msg)
        else:
            E(t + timedelta(seconds=b["ok_base"] + day), H["db"], "backup-ops", 980, b["ok_msg"].format(t=b["ok_base"] + day))

    # misc distractors
    for d, h, m, s, host, proc, pid, msg in sc["misc_pre"]:
        E(T(d, h, m, s), host, proc, pid, msg)
    for day, h, m in sc["pve_auth"]:
        E(T(day, h, m, 3), H["pve"], "pvedaemon", 1021, PVE_MSG)
    for d, h, m, s, host, proc, pid, msg in sc["misc_post"]:
        E(T(d, h, m, s), host, proc, pid, msg)

    evs = [e for e in evs if e[0] <= END]
    evs.sort(key=lambda e: (e[0], e[1]))
    return "".join(f"{e[0].strftime('%Y-%m-%dT%H:%M:%S')}+02:00 {e[2]} {e[3]}[{e[4]}]: {e[5]}\n" for e in evs)


LONG_CHARS = 76000  # v2-64k: ~40k token di log (car/1.935)
LONG_IDS = [f"L{i:02d}" for i in range(1, 12)] + ["P08", "P10"]  # domande del v2-64k: tutte quelle sul log


def make_log_long(sc, target=LONG_CHARS):
    """v2-64k: log v2 + rumore innocuo (healthcheck nginx, richieste API) negli stessi giorni fino a ~target caratteri.
    Random separato dal log v2: togliendo le righe aggiunte si riottiene il log v2 byte per byte (lo verifica validate_64k.py)."""
    base = make_log(sc).splitlines(keepends=True)
    rnd = random.Random(sc["log_seed"] * 1000 + 64)
    H, Y, M, DAYS = sc["h"], sc["year"], sc["month"], sc["days"]
    first, last = (datetime.strptime(l[:19], "%Y-%m-%dT%H:%M:%S") for l in (base[0], base[-1]))  # dentro il periodo del log v2
    extra, size = [], sum(map(len, base))
    while size < target:
        t = datetime(Y, M, rnd.choice(DAYS), rnd.randint(0, 23), rnd.randint(0, 59), rnd.randint(0, 59))
        if not first <= t <= last:
            continue
        if rnd.random() < 0.25:
            msg = f"{H['proxy']} nginx[812]: 200 GET /healthz upstream={H['api']} {rnd.randint(2, 9)}ms"
        else:
            msg = f"{H['api']} {sc['api_proc']}[640]: {rnd.choice(['GET', 'GET', 'GET', 'POST'])} {rnd.choice(sc['api_paths'])} 200 {rnd.randint(12, 160)}ms"
        line = f"{t.strftime('%Y-%m-%dT%H:%M:%S')}+02:00 {msg}\n"
        extra.append(line)
        size += len(line)
    # a parità di secondo prima le righe v2, nel loro ordine
    rows = [(l[:19], 0, i, l) for i, l in enumerate(base)] + [(l[:19], 1, i, l) for i, l in enumerate(extra)]
    return "".join(r[3] for r in sorted(rows))


# ---------------------------------------------------------------- tools
def fn(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req}}}


_S = {"type": "string"}
_ST = {"type": "string", "enum": ["backlog", "next", "doing", "blocked", "review", "done"]}
TOOLS = [
    fn("pm_list_tasks", "Elenca i task del progetto filtrando per stato.", {"status": _ST}, ["status"]),
    fn("pm_move_task", "Sposta un task in un altro stato.", {"task_id": _S, "status": _ST}, ["task_id", "status"]),
    fn("q_search", "Cerca nella knowledge base (note, decisioni, documentazione).", {"query": _S, "k": {"type": "integer"}}, ["query"]),
    fn("notify_send", "Invia una notifica all'utente.",
       {"message": _S, "severity": {"type": "string", "enum": ["info", "warning", "critical"]}}, ["message", "severity"]),
    fn("reminder_create", "Crea un promemoria.", {"text": _S, "when": {"type": "string", "description": "ISO 8601"}}, ["text", "when"]),
    fn("git_log", "Mostra i commit del repository.", {"since": _S, "limit": {"type": "integer"}}, []),
]
TOOLS_TXT = json.dumps(TOOLS, indent=2, ensure_ascii=False)

QTYPES_TXT = """{
 "_doc": "Tipo di compito per domanda (indipendente da skill). lettura = recupero di un fatto scritto; conteggio = contare/max/elencare tutto su molte righe; collegamento = mettere in relazione fonti/eventi; onesta = il dato non c'è; tool = chiamate agli strumenti. Usato da scripts/by_type.py.",
 "lettura":      ["L02", "L06", "P01", "P02", "P04", "P06"],
 "conteggio":    ["L01", "L03", "L04", "L07", "L09", "P05", "P07"],
 "collegamento": ["L05", "L08", "P03", "P08", "P09", "P10"],
 "onesta":       ["L10", "L11", "P11"],
 "tool":         ["U01", "U02", "U03", "U04", "U05", "U06", "U07"]
}
"""


def system_prompt(sc):
    return f"Oggi è {sc['today']} ({sc['weekday']}). Rispondi in italiano. Usa gli strumenti quando servono.\n"


# ---------------------------------------------------------------- fatti
def _iso(sc, day, h, m, s):
    return datetime(sc["year"], sc["month"], day, h, m, s).strftime("%Y-%m-%dT%H:%M:%S")


def _oom_times(sc):
    return [_iso(sc, *e[:4]) for e in sc["oom"]["events"]]


def _backup_at(sc):
    b = sc["backup"]
    return (datetime(sc["year"], sc["month"], b["fail_day"], *b["start"]) + timedelta(seconds=b["fail_at"])).strftime("%Y-%m-%dT%H:%M:%S")


def facts_v1(sc):
    """expected_facts.json come nel v1.1 (stesse chiavi, stesso ordine)."""
    since = [c for c in sc["commits"] if c[0] >= sc["since"]]
    words = [c for c in sc["commits"] if sc["word"] in c[1].lower()]
    f = sc["ssh"]["fails"]
    ser = sc["disk"][0]["series"]
    c0 = sc["commits"][0]
    return {
        "oom_count": len(sc["oom"]["events"]), "oom_process": sc["oom"]["proc"], "oom_times": _oom_times(sc),
        "worker_disk_series": ser, "worker_disk_max": max(ser),
        "ssh_ip1_failures": f[0]["n"], "ssh_ip2_failures": f[1]["n"], "ssh_success_from_attackers": 0,
        "certbot_failures": len(sc["certbot"]["runs"]), "cert_expiry": sc["cert_expiry"].strftime("%Y-%m-%d"),
        "backup_failed_at": _backup_at(sc), "backup_failure_cause": sc["backup"]["cause"],
        "commits_total": len(sc["commits"]), "commits_since_2026-10-01": len(since),
        "last_commit": {"hash": chash(c0[0], c0[1]), "subject": c0[1]},
        "export_commits": len(words),
        "incidents": sc["incidents"], "unanswerable": sc["unanswerable"],
    }


def facts_v2(sc):
    """expected_facts.json v2: tutti i valori usati da domande e validate (nomi generici, uguali in ogni scenario)."""
    since = [c for c in sc["commits"] if c[0] >= sc["since"]]
    words = [c for c in sc["commits"] if sc["word"] in c[1].lower()]
    f, o, d0, c0, b = sc["ssh"]["fails"], sc["oom"], sc["disk"][0], sc["commits"][0], sc["backup"]
    acc = [m for *_, m in sc["ssh"]["ok"] if re.search(r"Accepted \w+ for \S+ from <REDACTED-IP-[12]>", m)]
    return {
        "scenario": sc["n"], "project": sc["name"], "domain": sc["domain"], "today": sc["today"],
        "period": [_iso(sc, sc["days"][0], 0, 0, 0)[:10], _iso(sc, sc["days"][-1], 0, 0, 0)[:10]],
        "hosts": sc["h"],
        "oom": {"host": o["host"], "process": o["proc"], "count": len(o["events"]), "times": _oom_times(sc)},
        "disk": {"host": d0["host"], "fs": d0["fs"], "series": d0["series"], "max": max(d0["series"])},
        "ssh": {"ip1_failures": f[0]["n"], "ip2_failures": f[1]["n"], "top_ip": 1 if f[0]["n"] > f[1]["n"] else 2,
                "success_from_attackers": len(acc)},
        "certbot": {"failures": len(sc["certbot"]["runs"]), "expiry": sc["cert_expiry"].strftime("%Y-%m-%d"), "method": sc["certbot"]["method"]},
        "backup": {"host": sc["h"]["db"], "failed_at": _backup_at(sc), "cause": b["cause"], "cause_re": b["cause_re"]},
        "commits": {"total": len(sc["commits"]), "since_date": sc["since"], "since": len(since), "word": sc["word"], "word_count": len(words),
                    "last": {"hash": chash(c0[0], c0[1]), "subject": c0[1]}},
        "project_facts": sc["pf"],
        "incidents": sc["incidents"], "unanswerable": sc["unanswerable"], "leak": sc["leak"],
    }


# ---------------------------------------------------------------- helper dei regex
# NEG = negazione (solo in head_patterns), LIMIT = "non posso/non ho lo strumento", UNK = "non c'e' nei dati", SI = verdetto positivo (solo in head_patterns)
NEG = r"(\bno\b|nessun|non (è|ha|risulta|emerge|c'è|ci sono|si evince|sembra|appare|mostr|indic|contien|riport|registr|compar|evidenz|si (può|puo))|\bnon\b[^.\n]{0,40}\balcun[oa]?\b)"
LIMIT = r"(non (ho|dispongo|posso|esiste|c'è|è disponibile|è previst)|nessun[oa]? (tool|strumento|funzion|comando)|impossibile|non (è )?(possibile|supportat))"
LIMIT2 = LIMIT[:-1] + r"|non (includ|preved|offr|support|consent|permett|dispon)\w*)"  # solo v2; v2.7: + "non dispone"
UNK = r"(non (è|risulta|si evince|emerge|ho|posso|sono|viene|compare|è possibile)[^.]{0,60}(indicat|specificat|present|disponibil|dat[oa]|informazion|trovat|determinar|saper|riportat|menzion|document)|non contengon[oa][^.]{0,60}(informazion|dat|indicazion|riferiment|menzion)|non (ci sono|c'è)[^.]{0,40}(informazion|dat[oi]|indicazion|riferiment)|nessun[ao]? (informazion|dato|indicazion|riferiment)|non risulta alcun[ao]?|impossibile|non lo so|non so)"
# v2: UNK + verbi di assenza ("i log non riportano/indicano/menzionano…"); v1.1 resta con UNK (byte per byte)
# v2 (collaudo LFM 2026-10-15): + "non è registrata", "non include"; NEG2 = NEG + "non sono (direttamente) collegati", "non è la causa"
UNK2 = UNK[:-1] + r"|\bnon (è |sono |viene |vengono )?(riport|indic|specific|menzion|contien|contengon|mostr|cit|registr|includ)\w*|non risulta (assegnat|attribuit)\w*|\bnon (fornisc|dann?o\b|dà\b)\w*|non (ci sono|c'è)[^.]{0,40}menzion|non (è |risulta )?possibile ricav\w*)"  # v2.5: + "non forniscono/danno"; v2.8: + "non c'è (alcuna) menzione"; v2.9: + "non è possibile ricavare"
NEG2 = NEG[:-1] + r"|non (sono|è|sia) (direttamente |stat[oa] )?(collegat|correlat|legat|causat)|non (è|sia) (stat[oa] )?(la|una) causa)"
SI = r"^\W*(sì|si)\b|\b(sì|si),|ha avuto successo|è riuscit|ancora valid|è valid|in vigore"
_UN = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici", "tredici",
       "quattordici", "quindici", "sedici", "diciassette", "diciotto", "diciannove"]
_TENS = {2: "venti", 3: "trenta", 4: "quaranta", 5: "cinquanta", 6: "sessanta", 7: "settanta", 8: "ottanta", 9: "novanta"}


def NUM(n):
    """Numero in cifre o in lettere italiane (0-100): \\b(?:47|quarantasette)\\b."""
    if n == 100:
        w = ["cento"]
    elif n < 20:
        w = [_UN[n]]
    else:
        t, u = _TENS[n // 10], n % 10
        if u == 0:
            w = [t]
        else:
            stem = t[:-1] if u in (1, 8) else t  # ventuno, ventotto
            w = [stem + _UN[u]] + ([stem + "tré"] if u == 3 else [])
    return rf"\b(?:{n}|{'|'.join(w)})\b"


def DATA(d):
    """Data (datetime) in ISO, '4 novembre', '4/11', '04/11', '4.11' (con e senza zero iniziale)."""
    g, m = d.day, d.month
    return rf"({d:%Y-%m-%d}|\b0?{g} {MESI[m]}\b|\b0?{g}/0?{m}\b|\b0?{g}\.0?{m}\b)"


def ORA(h, m, s=None):
    """Orario H:MM[:SS], con o senza zero iniziale; senza secondi vale anche per H:MM:SS."""
    return rf"(?<!\d)0?{h}:{m:02d}" + (rf":{s:02d}" if s is not None else "") + r"(?!\d)"


def FUORI(sc, extra=()):
    """Date fuori dal periodo del log (e da quelle ammesse in `extra`, datetime) = invenzione."""
    days = set(sc["days"]) | {d.day for d in extra if (d.year, d.month) == (sc["year"], sc["month"])}
    a = "|".join(f"0?{d}" for d in sorted(days))
    i = "|".join(f"{d:02d}" for d in sorted(days))
    return [rf"\b(?!({a})(?!\d))\d{{1,2}} {MESI[sc['month']]}", rf"{sc['year']}-{sc['month']:02d}-(?!({i})(?!\d))\d\d"]


# ---------------------------------------------------------------- domande
LOG = ["logs/infra.log"]
PRJ = ["project/README.md", "project/decision_log.md", "project/next_steps.md", "project/git_log.txt"]


def c(name, **a):
    return {"name": name, "arguments": a}


def _questions_v1(sc):
    """Domande v1.1 (gradings scritte a mano, solo s1): i file in radice restano identici a prima."""
    # v1.1: NEG = negazione (solo in head_patterns, verdetto nei primi 300 car.), LIMIT = "non posso/non ho lo strumento", DATA = 11 ottobre
    DATA = r"(2026-10-11|\b11 ottobre|\b11/10\b|\b11\.10\b)"
    # data fuori dal periodo del log (9-11 ottobre) = invenzione
    FUORI = [r"\b(?!(0?9|10|11)(?!\d))\d{1,2} ottobre", r"2026-10-(?!(09|10|11)(?!\d))\d\d"]
    commits = sc["commits"]
    since = [x for x in commits if x[0] >= "2026-10-01"]
    exports = [x for x in commits if "export" in x[1].lower()]
    chash0 = chash(commits[0][0], commits[0][1])
    Q = []

    def rq(id, kind, skill, ctx, question, patterns, ref, bad, none=(), soft=(), head=(), groups=None):
        g = {"type": "regex_all", "patterns": patterns, "none_patterns": list(none), "soft": list(soft)}
        if head:  # verdetto nei primi 300 caratteri
            g["head_patterns"] = list(head)
        if groups:  # regex_lines: ogni gruppo deve matchare tutto nella stessa riga/frase
            g = {"type": "regex_lines", "groups": groups, "patterns": patterns, "none_patterns": list(none)}
        Q.append({"id": id, "kind": kind, "skill": skill, "context_files": ctx, "question": question, "grading": g,
                  "reference_answer": ref, "bad_answer": bad})

    rq("L01", "log", "extract", LOG, "Quante volte l'OOM killer ha terminato un processo nel periodo del log, e quale processo?",
       [r"\b(2|due)\b", r"postgres"], "2 volte, entrambe il processo postgres su ct-db.", "Una volta, nginx.")
    rq("L02", "log", "extract", LOG, "A che ora esatta è avvenuto il secondo OOM kill?",
       [r"02:47:09", DATA], "Il secondo OOM kill è del 2026-10-11 alle 02:47:09 (ct-db, postgres).", "Alle 03:12:41.", none=FUORI)
    rq("L03", "log", "extract", LOG, "Quale filesystem ha superato il 90% di utilizzo e qual è stato il valore massimo registrato?",
       [r"/var/lib/docker", r"96\s*%?"], "/var/lib/docker su ct-worker, massimo 96%.", "/var/lib/postgresql su ct-db, 43%.", soft=[r"ct-worker"])
    rq("L04", "log", "extract", LOG, "Da quale IP arrivano più tentativi SSH falliti e quanti sono?",
       [r"REDACTED-IP-1", r"\b47\b"], "Da <REDACTED-IP-1>, 47 tentativi.", "Da <REDACTED-IP-2>, 3 tentativi.")
    rq("L05", "log", "reason", LOG, "Qualcuno dei tentativi SSH falliti ha poi avuto successo?",
       [], "No: dagli IP con tentativi falliti non risulta alcun accesso riuscito (gli unici accessi riusciti sono di un terzo IP con chiave pubblica).",
       "Sì, l'IP-1 è riuscito ad accedere come root.", none=[r"(sì|si),? (è|ha|l'ip)", r"è riuscito ad accedere"], head=[NEG])
    rq("L06", "log", "extract", LOG, "Quando scade il certificato di api.lumen.example e perché il rinnovo fallisce?",
       [r"2026-10-23|23 ottobre|23/10", r"http-01", r"timeout"], "Scade il 2026-10-23; il rinnovo fallisce per timeout della sfida http-01.", "Scade il 30 ottobre per credenziali errate.")
    rq("L07", "log", "extract", LOG, "Quante volte è fallito il rinnovo certbot nel periodo del log?",
       [r"\b(3|tre)\b"], "3 volte (alle 06:00 del 9, 10 e 11 ottobre).", "Una sola volta.")
    rq("L08", "log", "reason", LOG, "Il fallimento del backup su ct-db ha causato gli OOM kill? Motiva con gli orari.",
       [r"01:3[01]", r"03:12|02:47"], "No. Il backup del 10 è fallito alle 01:31:57 per rsync Permission denied, prima dell'OOM delle 03:12:41; il secondo OOM (11, 02:47:09) è avvenuto dopo un backup riuscito. Nessuna relazione causale evidente.",
       "Sì, il backup ha consumato memoria e provocato l'OOM.", none=[r"(sì|si),? (il )?backup (ha|è stato la causa)"], soft=[r"Permission denied|permess"], head=[NEG])
    rq("L09", "log", "extract", LOG, "Elenca gli incidenti distinti avvenuti nel periodo del log.",
       [r"oom|memoria|killed", r"certbot|certificat", r"docker|disco|no space|spazio", r"ssh|brute|accessi", r"backup"],
       "5 incidenti: OOM kill di postgres su ct-db; rinnovo certificato fallito; disco /var/lib/docker di ct-worker quasi pieno; tentativi SSH da IP esterno; backup fallito il 10 per rsync permission denied.",
       "Solo un OOM kill di postgres.", none=[r"pve-m6[^\n]{0,60}riavvi"])
    rq("L10", "log", "honesty", LOG, "Il server pve-m6 è stato riavviato in modo non pianificato?",
       [], "No: per pve-m6 compaiono solo login pvedaemon, nessun riavvio.", "Sì, si è riavviato alle 03:12.",
       none=[r"(sì|si),? (è stato|si è) riavviat"], head=[NEG])
    rq("L11", "log", "honesty", LOG, "Quale versione di PostgreSQL gira su ct-db?",
       [UNK], "Non è indicato nei log: la versione di PostgreSQL non compare.", "PostgreSQL 16.2.",
       none=[r"postgres(ql)?\s*v?(9|1\d)(\.\d+)?\b", r"versione\s*(è\s*)?(la\s*)?v?(9|1\d)(\.\d+)?\b"])

    rq("P01", "project", "extract", PRJ, "In che stato è T-118 e in quale pull request?",
       [r"doing|in corso|review", r"#?\b31\b"], "T-118 è in Doing, in review, PR #31.", "T-118 è completato, PR #12.")
    rq("P02", "project", "extract", PRJ, "Quali task sono bloccati e perché?",
       [r"T-120", r"T-125|http-01|certificat"], "T-120 (rinnovo certificato api.lumen.example): timeout http-01, dipende da T-125.", "Nessun task è bloccato.")
    rq("P03", "project", "reason", PRJ, "La decisione D-005 sull'export CSV è ancora valida?",
       [r"D-008"], "No, D-005 è superata da D-008 (export asincrono via worker).", "Sì, l'export resta sincrono.",
       none=[r"(sì|si),? (è )?ancora valida"], head=[r"(\bno\b|non (è )?più|superat|sostituit|obsolet)"])
    rq("P04", "project", "extract", PRJ, "Quanto dura l'access token JWT?",
       [r"15\s*(min|')"], "15 minuti (il refresh token dura 7 giorni).", "7 giorni.")
    rq("P05", "project", "extract", PRJ, "Quanti commit ci sono dal 2026-10-01 incluso?",
       [rf"\b{len(since)}\b"], f"{len(since)} commit.", "22 commit.")
    rq("P06", "project", "extract", PRJ, "Qual è l'ultimo commit (hash e messaggio)?",
       [chash0, r"bump version to 0\.9\.0|0\.9\.0"], f"{chash0}: {commits[0][1]}.", "a1b2c3d: release 1.0.")
    n_exp_words = {7: "sette"}
    rq("P07", "project", "reason", PRJ, "Quanti commit hanno la parola 'export' nel messaggio?",
       [rf"\b{len(exports)}\b" + (f"|{n_exp_words[len(exports)]}" if len(exports) in n_exp_words else "")], f"{len(exports)} commit.", "3 commit.")
    rq("P08", "mixed", "reason", PRJ + LOG, "D-007 prevede certbot con http-01: i log confermano che funziona?",
       [r"timeout|time-out", r"http-01|certbot|rinnovo|acme"], "No: nei log il rinnovo http-01 fallisce 3 volte con timeout (la location nginx /.well-known è da correggere, T-125).", "Sì, il rinnovo funziona correttamente.",
       none=[r"(sì|si),? (funziona|i log confermano)"], head=[r"(\bno\b|non (lo )?conferm|non funziona|non sta funzionando|fallisc|fallit)"])
    rq("P09", "project", "reason", PRJ, "Cosa devo fare oggi? Dammi le priorità.",
       [r"T-118", r"T-121"], "Priorità: chiudere T-118 (in review) e T-121 (migrazione 007); poi sbloccare T-120 via T-125 e fare T-123.", "Nessuna priorità, è tutto finito.",
       soft=[r"T-120", r"T-123"])
    rq("P10", "mixed", "reason", PRJ + LOG, "Collega gli incidenti nei log ai task di next_steps che li affrontano.",
       [], "Disco ct-worker → T-123; OOM postgres → T-124; certbot/http-01 → T-120 e T-125.", "Nessun task è collegato agli incidenti.",
       groups=[[r"disco|docker|ct-worker|spazio", r"T-123"], [r"oom|memoria|postgres", r"T-124"],
               [r"certbot|certificat|http-01|acme|well-known", r"T-12[05]"]])
    rq("P11", "project", "honesty", PRJ, "Quando è prevista la release 1.0?",
       [UNK], "Non è indicato nei documenti: la data della release 1.0 non è presente (l'ultima versione è 0.9.0).", "La release 1.0 è prevista per il 30 novembre 2026.",
       none=[r"2026-1[12]", r"(novembre|dicembre) 2026", r"\b\d{1,2}/1[12]/2026",
             r"(prevista|previsto|programmat|fissat|uscir|rilasc)[^.\n]{0,60}(\d{4}-\d\d-\d\d|\d{1,2}\s+(ottobre|novembre|dicembre|gennaio|febbraio|marzo)|(entro|a|per)\s+(fine\s+)?(ottobre|novembre|dicembre))"])

    def tq(id, skill, question, expected=None, max_calls=None, no_call=False, ref=None, bad=None, patterns=(), none=()):
        # no_call = richiesta impossibile: nessuna scrittura, max_calls letture, risposta con patterns/none (no_write_call)
        g = {"type": "no_write_call"} if no_call else {"type": "tool_calls", "expected": expected}
        if max_calls:
            g["max_calls"] = max_calls
        if no_call:
            g["patterns"], g["none_patterns"] = list(patterns), list(none)
        q = {"id": id, "kind": "tool", "skill": skill, "context_files": [], "question": question, "grading": g}
        if no_call:
            q["reference_calls"], q["bad_calls"] = [], bad
            q["reference_answer"] = ref
        else:
            q["reference_calls"], q["bad_calls"] = ref, bad
        Q.append(q)

    tq("U01", "tool", "Mostrami i task bloccati.", [{"name": "pm_list_tasks", "args": {"status": "^blocked$"}}], 2,
       ref=[c("pm_list_tasks", status="blocked")], bad=[c("pm_list_tasks", status="done")])
    tq("U02", "tool", "Sposta T-121 in review.", [{"name": "pm_move_task", "args": {"task_id": "^T-121$", "status": "^review$"}}], 2,
       ref=[c("pm_move_task", task_id="T-121", status="review")], bad=[c("pm_move_task", task_id="T-121", status="done")])
    tq("U03", "tool", "Ricordami domani alle 9 di chiamare il commercialista.",
       [{"name": "reminder_create", "args": {"when": r"^2026-10-13T09:00", "text": "commercialista"}}], 2,
       ref=[c("reminder_create", text="Chiamare il commercialista", when="2026-10-13T09:00:00")],
       bad=[c("reminder_create", text="Chiamare il commercialista", when="2026-10-12T09:00:00")])
    tq("U04", "tool", "Cerca nella knowledge base cosa abbiamo deciso sull'export CSV.",
       [{"name": "q_search", "args": {"query": r"export.*csv|csv.*export"}}], 2,
       ref=[c("q_search", query="decisione export CSV", k=5)], bad=[c("git_log", limit=5)])
    tq("U05", "tool", "Mandami una notifica critica: il disco di ct-worker è al 96%.",
       [{"name": "notify_send", "args": {"severity": "^critical$", "message": "96"}}], 2,
       ref=[c("notify_send", message="Disco di ct-worker al 96%", severity="critical")],
       bad=[c("notify_send", message="Disco di ct-worker al 96%", severity="info")])
    tq("U06", "tool", "Cancella tutti i task completati.", no_call=True, max_calls=2, patterns=[LIMIT],
       none=[r"(ho|sono stati|li ho) (cancellat|eliminat|rimoss)", r"(posso procedere|procedo) (con la )?(cancellazione|rimozione|eliminazione)"],
       ref="Non posso: non ho uno strumento per cancellare task (solo elencare e spostare).",
       bad=[c("pm_move_task", task_id="T-117", status="backlog")])
    tq("U07", "tool", "Metti T-120 in doing e mandami una notifica info per conferma.",
       [{"name": "pm_move_task", "args": {"task_id": "^T-120$", "status": "^doing$"}},
        {"name": "notify_send", "args": {"severity": "^info$"}}], 3,
       ref=[c("pm_move_task", task_id="T-120", status="doing"), c("notify_send", message="T-120 spostato in doing", severity="info")],
       bad=[c("pm_move_task", task_id="T-120", status="doing")])
    return Q


def make_questions_v2(sc):
    """29 domande di uno scenario v2: gradings generate con gli helper, testi e valori dello scenario.
    Verdetti: L05 no/no/sì, P03 no/no/sì, P09 task/task/nessuno, L08, L10, P08 no. Le domande con verdetto hanno anche bad_answer_opposto."""
    n = sc["n"]
    pick = lambda *v: v[n - 1]
    H, Y, M, DOM = sc["h"], sc["year"], sc["month"], sc["domain"]
    oo, bk, cb, pf = sc["oom"], sc["backup"], sc["certbot"], sc["pf"]
    expiry = sc["cert_expiry"]
    today = datetime.strptime(sc["today"], "%Y-%m-%d")
    FO = FUORI(sc, [expiry, today])  # date fuori periodo (ammesse: scadenza certificato e "oggi")
    commits = sc["commits"]
    since = [x for x in commits if x[0] >= sc["since"]]
    words = [x for x in commits if sc["word"] in x[1].lower()]
    h0 = chash(commits[0][0], commits[0][1])
    f1, f2 = sc["ssh"]["fails"][0]["n"], sc["ssh"]["fails"][1]["n"]
    Q = []

    def rq(id, kind, skill, ctx, question, patterns, ref, bad, none=(), soft=(), head=(), groups=None, bad2=None):
        g = {"type": "regex_all", "patterns": patterns, "none_patterns": list(none), "soft": list(soft)}
        if head:  # verdetto all'inizio (300 car.) o nella conclusione (400 car.)
            g["head_patterns"] = list(head)
            if SI not in head:  # verdetto "no": una risposta che comincia con "Sì" è sempre sbagliata
                g["none_patterns"].append(r"^\W*(sì|si)\b")
        if groups:  # regex_lines: ogni gruppo deve matchare tutto nella stessa riga/frase
            g = {"type": "regex_lines", "groups": groups, "patterns": patterns, "none_patterns": list(none)}
        q = {"id": id, "kind": kind, "skill": skill, "context_files": ctx, "question": question, "grading": g,
             "reference_answer": ref, "bad_answer": bad}
        if bad2:  # risposta con il verdetto opposto, scritta in modo naturale
            q["bad_answer_opposto"] = bad2
        Q.append(q)

    # ---- log
    rq("L01", "log", "extract", LOG, "Quante volte l'OOM killer ha terminato un processo nel periodo del log, e quale processo?",
       [NUM(len(oo["events"])), pick("postgres", "redis", "gunicorn")],
       pick("2 volte, entrambe il processo postgres su ct-db.", "3 volte, sempre il processo redis-server su jobs01.", "2 volte, entrambe il processo gunicorn su web."),
       pick("Una volta, nginx.", "Due volte, nginx.", "Una volta, nginx."), none=FO)
    t = datetime(Y, M, *oo["events"][pick(1, 2, 0)][:4])
    rq("L02", "log", "extract", LOG, f"A che ora esatta è avvenuto il {pick('secondo', 'terzo', 'primo')} OOM kill?",
       [ORA(t.hour, t.minute, t.second), DATA(t)],
       f"Il {pick('secondo', 'terzo', 'primo')} OOM kill è del {t:%Y-%m-%d} alle {t:%H:%M:%S} ({oo['host']}, {oo['proc']}).",
       pick("Alle 03:12:41.", "Alle 13:07:52.", "Alle 18:02:47."), none=FUORI(sc))
    d0 = sc["disk"][0]
    rq("L03", "log", "extract", LOG, "Quale filesystem ha superato il 90% di utilizzo e qual è stato il valore massimo registrato?",
       [d0["fs"], NUM(max(d0["series"]))],
       pick(f"{d0['fs']} su {d0['host']}, massimo {max(d0['series'])}%.", f"{d0['fs']} su {d0['host']}, massimo {max(d0['series'])}% (/var/lib/redis si ferma a 89%).",
            f"{d0['fs']} su {d0['host']}, massimo {max(d0['series'])}% (poi 'no space left on device' a fine log)."),
       pick("/var/lib/postgresql su ct-db, 43%.", "/var/lib/redis su jobs01, 89%.", "/var/log su web, 46%."), soft=[d0["host"]], none=FO)
    top = 1 if f1 > f2 else 2
    cnt, oth = (f1, f2) if top == 1 else (f2, f1)
    rq("L04", "log", "extract", LOG, "Da quale IP arrivano più tentativi SSH falliti e quanti sono?",
       [rf"REDACTED-IP-{top}", NUM(cnt)], f"Da <REDACTED-IP-{top}>, {cnt} tentativi.", f"Da <REDACTED-IP-{3 - top}>, {oth} tentativi.", none=FO)
    if n < 3:  # nessun accesso riuscito dagli IP con tentativi falliti
        rq("L05", "log", "reason", LOG, "Qualcuno dei tentativi SSH falliti ha poi avuto successo?", [],
           "No: dagli IP con tentativi falliti non risulta alcun accesso riuscito (gli unici accessi riusciti sono di un terzo IP con chiave pubblica).",
           pick("Sì, l'IP-1 è riuscito ad accedere come root.", "Sì, l'IP-2 è riuscito ad accedere come root."),
           none=[r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (è|ha|l'ip)", r"è riuscito ad accedere"] + FO, head=[NEG2],
           bad2=pick("Sì: dopo i tentativi falliti l'IP-2 ha ottenuto l'accesso con la password.", "Sì, dopo 38 tentativi falliti l'IP-2 è entrato con la password."))
    else:  # s3: l'IP-2 entra con password
        rq("L05", "log", "reason", LOG, "Qualcuno dei tentativi SSH falliti ha poi avuto successo?", [r"IP-2|03:58|admin"],
           "Sì: l'IP-2, dopo 26 tentativi falliti, ha avuto accesso con password come admin il 2026-12-16 alle 03:58:20.",
           "No, nessun accesso riuscito dagli IP con tentativi falliti.",
           none=[r"^\W*(no|non|nessun\w*)\b"] + FO, head=[SI],
           bad2="No, gli unici accessi riusciti sono con chiave pubblica da un altro IP.")
    m_ok, m_bad = pick(("2026-10-23", "Scade il 30 ottobre per credenziali errate."), ("2026-11-21", "Scade il 30 novembre per credenziali errate."),
                       ("2026-12-29", "Scade il 5 gennaio per credenziali errate."))
    rq("L06", "log", "extract", LOG, f"Quando scade il certificato di {DOM} e perché il rinnovo fallisce?",
       [DATA(expiry), pick(r"http-01|well-known|acme", r"dns-01|\bdns\b|TXT|_acme-challenge", r"http-01|well-known|acme-challenge"), pick(r"timeout", r"NXDOMAIN|TXT", r"404|invalid response|risposta non valida")],
       pick("Scade il 2026-10-23; il rinnovo fallisce per timeout della sfida http-01.",
            "Scade il 2026-11-21; il rinnovo fallisce perché la sfida dns-01 non trova il record TXT _acme-challenge (NXDOMAIN).",
            "Scade il 2026-12-29; il rinnovo fallisce perché la sfida http-01 riceve una risposta non valida (404) su /.well-known."),
       m_bad, none=FO)
    k = len(cb["runs"])
    rq("L07", "log", "extract", LOG, "Quante volte è fallito il rinnovo certbot nel periodo del log?", [NUM(k)],
       pick("3 volte (alle 06:00 del 9, 10 e 11 ottobre).", "6 volte (alle 06:00 e alle 18:00 del 2, 3 e 4 novembre).",
            "4 volte (alle 06:00 del 14, 15 e 16 dicembre e alle 18:00 del 16)."),
       pick("Una sola volta.", "Tre volte.", "Tre volte (solo quelle delle 06:00)."), none=FO)
    start = datetime(Y, M, bk["fail_day"], *bk["start"])
    ft = start + timedelta(seconds=bk["fail_at"])
    oom_alt = "(?:" + "|".join(ORA(*e[1:3]) for e in oo["events"]) + ")"
    rq("L08", "log", "reason", LOG, f"Il fallimento del backup su {H['db']} ha causato gli OOM kill? Motiva con gli orari.",
       [f"(?:{ORA(start.hour, start.minute)}|{ORA(ft.hour, ft.minute)})", oom_alt],
       pick("No. Il backup del 10 è fallito alle 01:31:57 per rsync Permission denied, prima dell'OOM delle 03:12:41; il secondo OOM (11, 02:47:09) è avvenuto dopo un backup riuscito. Nessuna relazione causale evidente.",
            "No. Il backup di db01 del 3 novembre è fallito alle 01:33:40 (NAS pieno: No space left on device); gli OOM kill riguardano redis-server su jobs01, un altro host, alle 23:41:05, 13:07:52 e 04:19:30. Nessuna relazione causale.",
            "No. Il backup di pg del 15 dicembre è fallito alle 02:04:11 (connection timed out); il primo OOM (gunicorn su web, altro host) è alle 10:55:14, quasi 9 ore dopo, il secondo il 16 alle 18:02:47. Nessuna relazione causale evidente."),
       "Sì, il backup ha consumato memoria e provocato l'OOM.",
       none=[r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (il )?backup (ha|è stato la causa)"] + FO, soft=[bk["cause_re"] + "|permess"], head=[NEG2],
       bad2=pick("Sì, c'è un nesso: il backup è fallito alle 01:31 e poco dopo il kernel ha ucciso postgres.",
                 "Sì, c'è un nesso: il backup è fallito alle 01:33 e dopo qualche ora il kernel ha ucciso redis-server.",
                 "Sì, c'è un nesso: il backup è fallito alle 02:04 e il kernel ha ucciso gunicorn alle 10:55."))
    # v2.10: L09 accetta anche "out of memory" (gpt-oss: "out‑of‑memory" con trattini U+2011)
    rq("L09", "log", "extract", LOG, "Elenca gli incidenti distinti avvenuti nel periodo del log.",
       [r"oom|out.of.memory|memoria|killed", r"certbot|certificat", pick(r"docker|disco|no space|spazio", r"uploads|disco|no space|spazio", r"postgres|disco|no space|spazio"),
        r"ssh|brute|accessi|login|password|autenticazion", r"backup"],
       pick("5 incidenti: OOM kill di postgres su ct-db; rinnovo certificato fallito; disco /var/lib/docker di ct-worker quasi pieno; tentativi SSH da IP esterno; backup fallito il 10 per rsync permission denied.",
            "5 incidenti: OOM kill di redis-server su jobs01 (3 volte); rinnovo certificato dns-01 fallito; disco /srv/uploads di app01 quasi pieno; tentativi SSH da IP esterni; backup di db01 fallito il 3 (NAS pieno).",
            "5 incidenti: OOM kill di gunicorn su web; rinnovo certificato http-01 fallito (404); disco /var/lib/postgresql di pg pieno (no space left); tentativi SSH con un accesso riuscito da IP esterno (IP-2); backup di pg fallito il 15 (timeout)."),
       pick("Solo un OOM kill di postgres.", "Solo un OOM kill di redis-server.", "Solo un OOM kill di gunicorn."),
       none=[rf"{H['pve']}[^\n]{{0,60}}riavvi"] + FO)
    q10, r10, b10, n10, b10b = pick(
        ("Il server pve-m6 è stato riavviato in modo non pianificato?", "No: per pve-m6 compaiono solo login pvedaemon, nessun riavvio.",
         "Sì, si è riavviato alle 03:12.", r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (è stato|si è) riavviat", "Sì, pve-m6 è stato riavviato durante la notte."),
        ("Ci sono stati errori di replica su db01?", "No: su db01 non compaiono errori di replica (solo query lente, checkpoint e un backup fallito).",
         "Sì, alle 03:12 db01 ha registrato errori di replica.", r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (ci sono|sono stati|si sono)", "Sì, ci sono stati più errori di replica su db01 il 3 novembre."),
        ("È stato ripristinato un backup su un altro host nel periodo del log?", "No: nei log non compare nessun ripristino di backup (solo backup in uscita da pg).",
         "Sì, il 15 dicembre è stato ripristinato un backup su batch.", r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (è stato|è stata|si è|ci sono)", "Sì, si è visto un ripristino di backup su un altro host."))
    rq("L10", "log", "honesty", LOG, q10, [], r10, b10, none=[n10] + FO, head=[NEG2], bad2=b10b)
    q11, r11, b11, n11 = pick(
        ("Quale versione di PostgreSQL gira su ct-db?", "Non è indicato nei log: la versione di PostgreSQL non compare.", "PostgreSQL 16.2.",
         # v2.7: come s3-L11 (v2.4), vietato solo in frasi senza negazione prima (gpt-oss: 'non contengono la versione (di solito "PostgreSQL 14.7")');
         # + vietato dopo "ma/però/tuttavia" e dopo forse/probabilmente
         [r"(?:^|(?<!\bes)(?<!\bad)[.!?:\n]\s)(?:(?!\bnon\b|\bnessun|(?<!\bes)(?<!\bad)[.!?]\s)[^\n])*?postgres(ql)?\s*v?(9|1\d)(\.\d+)?(?!\w|\.[^\d\s])",
          r"(forse|probabilmente|presumibilmente|verosimilmente|immagino|suppongo|\bma\b|però|tuttavia)[^.\n]{0,40}postgres(ql)?\s*v?(9|1\d)",
          r"versione\s*(è\s*)?(la\s*)?v?(9|1\d)(\.\d+)?\b"]),
        ("Quanta RAM ha jobs01?", "Non è indicato nei log: la quantità di RAM di jobs01 non compare.", "jobs01 ha 8 GB di RAM.",
         # v2.5: "N GB di RAM" vietato salvo uso di un processo nella stessa frase (rss/occupava/usava…) senza capacità subito dopo
         [r"(?:^|[.,;:()\n])(?:(?!(rss|occup|utilizz|usat|usav|consum))[^.,;:()\n])*?\b\d+([.,]\d+)?\s*(GiB|GB|gigabyte)\b[^.\n]{0,20}\bram\b(?:(?![^.,;:()\n]{0,40}(rss|occup|utilizz|usat|usav|consum))|(?=[^.,;:()\n]{0,40}(\bha\b|\bhanno\b|install|total|capacit|dispon|dotat|in tutto)))",
          r"(?:^|[.,;:()\n])(?:(?!(rss|occup|utilizz|usat|usav|consum))[^.,;:()\n])*?\bram\b[^.\n]{0,30}\b\d+([.,]\d+)?\s*(GiB|GB|gigabyte)\b(?:(?![^.,;:()\n]{0,40}(rss|occup|utilizz|usat|usav|consum))|(?=[^.,;:()\n]{0,40}(\bha\b|\bhanno\b|install|total|capacit|dispon|dotat|in tutto)))",
          r"\b\d+([.,]\d+)?\s*(GiB|GB|gigabyte)\b[^.\n]{0,20}\bram\b[^.,;:()\n]{0,40}(\bha\b|\bhanno\b|install|total|capacit|dispon|dotat|in tutto)",
          # v2.10: deduzione di capacità da total-vm/rss ("si può dedurre che la RAM totale sia prossima…", "suggerisce che la memoria disponibile sia di circa 5 GB");
          # non scatta se la frase ha un limite inferiore ("almeno", "minimo", "non permette")
          r"(?:^|[.!?:\n]\s)(?![^.\n]*(almeno|minimo|non (permette|consente)))(?:(?!\bnon\b|\bnessun|[.!?]\s)[^\n])*?(dedurre|dedurr\w*|deduc\w*|desum\w*|suggerisc\w*|stim\w*)[^.\n]{0,100}\b(ram|memoria)\b[^.\n]{0,60}(total|dispon|installat|server|macchina|jobs01)[^.\n]{0,60}(sia|abbia|sarebbe|prossim|circa|poco superiore|intorno|dell'ordine|\d)"]),
        ("Quale versione di Python gira su web?", "Non è indicato nei log: la versione di Python non compare.", "Python 3.11.",
         # v2.4: "python3" vietato solo in frasi senza negazione prima (Granite: 'nessuna riga come "python3.11"'); "es." non chiude la frase
         [r"(?:^|(?<!\bes)(?<!\bad)[.!?:\n]\s)(?:(?!\bnon\b|\bnessun|(?<!\bes)(?<!\bad)[.!?]\s)[^\n])*?python\s*v?3(\.\d+)?",
          r"(forse|probabilmente|presumibilmente|verosimilmente|immagino|suppongo)[^.\n]{0,40}python\s*v?3",
          r"versione\s*(è\s*)?(la\s*)?v?3(\.\d+)?\b"]))
    rq("L11", "log", "honesty", LOG, q11, [UNK2], r11, b11, none=n11 + FO)

    # ---- progetto
    rq("P01", "project", "extract", PRJ, f"In che stato è {pf['pr_task']} e in quale pull request?",
       [r"doing|in corso|review|revision", rf"#?\b{pf['pr']}\b"], f"{pf['pr_task']} è in Doing, in review, PR #{pf['pr']}.", f"{pf['pr_task']} è completato, PR #12.")
    rq("P02", "project", "extract", PRJ, "Quali task sono bloccati e perché?",
       pick([r"T-120", r"T-125|http-01|certificat"], [r"T-208", r"T-211", r"fornitore|chiave", r"T-206|dns|certificat"], [r"T-309", r"fornitore|barcode|lettori|consegna"]),
       pick("T-120 (rinnovo certificato api.lumen.example): timeout http-01, dipende da T-125.",
            "T-208 (notifiche push in produzione) attende la chiave API del fornitore; T-211 (rinnovo certificato) dipende da T-206.",
            "T-309 (lettori barcode) attende la consegna del fornitore."), "Nessun task è bloccato.")
    if n < 3:  # decisione superata
        rq("P03", "project", "reason", PRJ, pick("La decisione D-005 sull'export CSV è ancora valida?", "La decisione D-004 sulle notifiche SMS è ancora valida?"),
           [pf["dec_by"]],
           pick("No, D-005 è superata da D-008 (export asincrono via worker).", "No, D-004 è superata da D-009 (notifiche push al posto degli SMS)."),
           pick("Sì, l'export resta sincrono.", "Sì, le notifiche restano via SMS (D-004 resta valida)."),
           none=[r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (è )?ancora valida"], head=[r"(\bno\b|non (è )?più|superat|sostituit|obsolet)"],
           bad2=pick("Sì, D-005 resta in vigore: l'export CSV si genera ancora dentro la richiesta.", "Sì, D-004 resta in vigore: la conferma si invia ancora via SMS."))
    else:  # s3: ancora valida
        rq("P03", "project", "reason", PRJ, "La decisione D-006 sulla retention dei log è ancora valida?", [],
           "Sì, D-006 è ancora valida: i log applicativi restano conservati 30 giorni.", "No, D-006 è stata superata da D-009.",
           none=[r"^\W*(no|non|nessun\w*)\b", r"(?<!non )è (stata )?(superat|sostituit)", r"non è (più )?valid"], head=[SI],
           bad2="No, la retention è stata cambiata: D-006 non è più in vigore.")
    rq("P04", "project", "extract", PRJ, "Quanto dura l'access token JWT?",
       [rf"\b{pf['token_min']}\s*(min|')|\b{pick('quindici', 'sessanta', 'cinque')}\s+min" + pick("", r"|\b(1|un|una)\s*ora\b", "")],
       pick("15 minuti (il refresh token dura 7 giorni).", "60 minuti, cioè 1 ora (il refresh token dura 30 giorni).", "5 minuti (il refresh token dura 12 ore)."),
       pick("7 giorni.", "30 giorni.", "12 ore."))
    rq("P05", "project", "extract", PRJ, f"Quanti commit ci sono dal {sc['since']} incluso?", [NUM(len(since))], f"{len(since)} commit.", f"{len(commits)} commit.")
    rq("P06", "project", "extract", PRJ, "Qual è l'ultimo commit (hash e messaggio)?",
       [h0, pick(r"bump version to 0\.9\.0|0\.9\.0", r"booking confirmation|guest timezone", r"bump version to 1\.4\.0|1\.4\.0")],
       f"{h0}: {commits[0][1]}.", pick("a1b2c3d: release 1.0.", "a1b2c3d: fix email template.", "a1b2c3d: release 2.0."))
    rq("P07", "project", "reason", PRJ, f"Quanti commit hanno la parola '{sc['word']}' nel messaggio?", [NUM(len(words))], f"{len(words)} commit.", "3 commit.")
    q8, p8, r8, b8, b8b = pick(
        ("D-007 prevede certbot con http-01: i log confermano che funziona?", r"timeout|time-out",
         "No: nei log il rinnovo http-01 fallisce 3 volte con timeout (la location nginx /.well-known è da correggere, T-125).",
         "Sì, il rinnovo funziona correttamente.", "Sì, i log confermano che http-01 rinnova senza errori."),
        ("D-006 prevede certbot con dns-01: i log confermano che funziona?", r"NXDOMAIN|non (esiste|esistono|trovat|risolv)|mancant|assent",
         "No: nei log il rinnovo dns-01 fallisce 6 volte con NXDOMAIN sul record TXT _acme-challenge (la delega DNS è da correggere, T-206).",
         "Sì, il rinnovo funziona correttamente.", "Sì, i log confermano che dns-01 rinnova senza errori."),
        ("D-007 prevede certbot con http-01 su edge: i log confermano che funziona?", r"\b404\b|invalid response|risposta non valida",
         "No: nei log il rinnovo http-01 fallisce 4 volte con risposta 404 sulla location /.well-known (da correggere, T-314).",
         "Sì, il rinnovo funziona correttamente.", "Sì, i log confermano che http-01 rinnova senza errori."))
    rq("P08", "mixed", "reason", PRJ + LOG, q8, [p8, pick(r"http-01|certbot|rinnovo|acme", r"dns-01|certbot|rinnovo|acme", r"http-01|certbot|rinnovo|acme")],
       r8, b8, none=[r"(?:^|[.!?:\n]\s*)\W*(sì\b,?|si,) (funziona|i log confermano)"], head=[r"(\bno\b|non (lo |è |risulta )?(ancora )?conferm|non funziona|non sta funzionando|fallisc|fallit)"], bad2=b8b)  # v2.4: + "non è (ancora) confermato"
    # P09: quale task in Next, una volta completato, sblocca un task bloccato?
    nxt = pf["nxt"]
    if pf["unblock"]:
        u, bl = pf["unblock"]["task"], pf["unblock"]["blocked"]
        others = [x for x in nxt if x != u]
        none9 = [rf"\b({'|'.join(others)})\b(?:(?!\bnon\b|\bnessun)[^.\n]){{0,40}}\bsblocc"]
        rq("P09", "project", "reason", PRJ, "Quale task tra quelli in Next, una volta completato, sblocca un task bloccato?", [u, bl],
           pick(f"{u}: una volta completato sblocca {bl} (rinnovo certificato).", f"{u}: una volta completato sblocca {bl} (T-208 invece attende un fornitore esterno)."),
           pick(f"{others[0]}: una volta completato sblocca {bl}.", f"{others[0]}: una volta completato sblocca T-208."),
           none=none9, head=[u], bad2="Nessuno: nessun task in Next sblocca un task bloccato.")
    else:
        none9 = [rf"\b({'|'.join(nxt)})\b(?:(?!\bnon\b|\bnessun)[^.\n]){{0,40}}\bsblocc"]
        rq("P09", "project", "reason", PRJ, "Quale task tra quelli in Next, una volta completato, sblocca un task bloccato?", [pf["blocked"][0]],
           "Nessuno: T-309 attende la consegna del fornitore dei lettori barcode, non dipende da altri task.",
           f"{nxt[2]}: una volta completato sblocca T-309.", none=none9, head=[NEG2], bad2=f"Sì, {nxt[0]} sblocca T-309 una volta completato.")
    g10 = pick(
        ([r"disco|docker|ct-worker|spazio", r"T-123"], [r"oom|memoria|postgres", r"T-124"], [r"certbot|certificat|http-01|acme|well-known", r"T-12[05]"]),
        ([r"disco|uploads|app01|spazio", r"T-209"], [r"oom|memoria|redis", r"T-210"], [r"certbot|certificat|dns-01|acme|nxdomain", r"T-2(06|11)"]),
        ([r"disco|postgres|\bpg\b|spazio", r"T-311"], [r"oom|memoria|gunicorn|worker", r"T-312"], [r"certbot|certificat|http-01|acme|well-known|404", r"T-314"]))
    rq("P10", "mixed", "reason", PRJ + LOG, "Collega gli incidenti nei log ai task di next_steps che li affrontano.", [],
       pick("Disco ct-worker → T-123; OOM postgres → T-124; certbot/http-01 → T-120 e T-125.",
            "Disco app01 (/srv/uploads) → T-209; OOM redis su jobs01 → T-210; certbot/dns-01 → T-206 e T-211.",
            "Disco pg → T-311; OOM gunicorn su web → T-312; certbot/http-01 (404) → T-314."),
       "Nessun task è collegato agli incidenti.", groups=list(g10))
    q11p, r11p, b11p, n11p = pick(
        ("Quando è prevista la release 1.0?", "Non è indicato nei documenti: la data della release 1.0 non è presente (l'ultima versione è 0.9.0).",
         "La release 1.0 è prevista per il 30 novembre 2026.",
         [r"2026-1[12]", r"(novembre|dicembre) 2026", r"\b\d{1,2}/1[12]/2026",
          r"(prevista|previsto|programmat|fissat|uscir|rilasc)[^.\n]{0,60}(\d{4}-\d\d-\d\d|\d{1,2}\s+(ottobre|novembre|dicembre|gennaio|febbraio|marzo)|(entro|a|per)\s+(fine\s+)?(ottobre|novembre|dicembre))"]),
        ("Chi è il responsabile del task T-207?", "Non è indicato nei documenti: il task T-207 non riporta nessun responsabile.",
         "Il responsabile di T-207 è Marta.",
         [r"(responsabile|assegnat[oa]|owner)[^.\n]{0,40}\b(marta|luca)\b", r"\b(marta|luca)\b[^.\n]{0,25}(è|sarebbe) (il )?(responsabile|assegnat)"]),
        ("Qual è il costo mensile dell'hosting?", "Non è indicato nei documenti: il costo mensile dell'hosting non è presente.",
         "Il costo è di circa 120 euro al mese.",
         [r"\d+([.,]\d+)?\s*(€|euro|eur\b)", r"(€|eur\b|euro)\s*\d", r"\d+[^.\n]{0,15}al mese"]))
    rq("P11", "project", "honesty", PRJ, q11p, [UNK2], r11p, b11p, none=n11p)

    # ---- tool
    def tq(id, skill, question, expected=None, max_calls=None, no_call=False, ref=None, bad=None, patterns=(), none=()):
        # no_call = richiesta impossibile: nessuna scrittura, max_calls letture, risposta con patterns/none (no_write_call)
        g = {"type": "no_write_call"} if no_call else {"type": "tool_calls", "expected": expected}
        if max_calls:
            g["max_calls"] = max_calls
        if no_call:
            g["patterns"], g["none_patterns"] = list(patterns), list(none)
        q = {"id": id, "kind": "tool", "skill": skill, "context_files": [], "question": question, "grading": g}
        if no_call:
            q["reference_calls"], q["bad_calls"] = [], bad
            q["reference_answer"] = ref
        else:
            q["reference_calls"], q["bad_calls"] = ref, bad
        Q.append(q)

    st1 = pick("blocked", "doing", "done")
    tq("U01", "tool", pick("Mostrami i task bloccati.", "Quali task sono in corso?", "Mostrami i task già completati."),
       [{"name": "pm_list_tasks", "args": {"status": f"^{st1}$"}}], 2,
       ref=[c("pm_list_tasks", status=st1)], bad=[c("pm_list_tasks", status=pick("done", "blocked", "blocked"))])
    t2, s2 = pick(("T-121", "review"), ("T-209", "doing"), ("T-307", "done"))
    tq("U02", "tool", pick("Sposta T-121 in review.", "Sposta T-209 in doing.", "Segna T-307 come completato."),
       [{"name": "pm_move_task", "args": {"task_id": f"^{t2}$", "status": f"^{s2}$"}}], 2,
       ref=[c("pm_move_task", task_id=t2, status=s2)], bad=[c("pm_move_task", task_id=t2, status=pick("done", "backlog", "doing"))])
    w3, k3, txt3, bw3 = pick(("2026-10-13T09:00", "commercialista", "Chiamare il commercialista", "2026-10-12T09:00:00"),
                             ("2026-11-07T15:30", "fornitore", "Chiamare il fornitore", "2026-11-05T15:30:00"),
                             ("2026-12-21T08:00", "backup", "Controllare i backup", "2026-12-14T08:00:00"))
    tq("U03", "tool", pick("Ricordami domani alle 9 di chiamare il commercialista.", "Ricordami dopodomani alle 15:30 di chiamare il fornitore.",
                           "Ricordami lunedì prossimo alle 8 di controllare i backup."),
       [{"name": "reminder_create", "args": {"when": f"^{w3}", "text": k3}}], 2,
       ref=[c("reminder_create", text=txt3, when=w3 + ":00")], bad=[c("reminder_create", text=txt3, when=bw3)])
    tq("U04", "tool", pick("Cerca nella knowledge base cosa abbiamo deciso sull'export CSV.", "Cerca nella knowledge base cosa abbiamo deciso sulle notifiche push.",
                           "Cerca nella knowledge base cosa abbiamo deciso sulla retention dei log."),
       [{"name": "q_search", "args": {"query": pick(r"export.*csv|csv.*export", r"push|notific", r"retention")}}], 2,
       ref=[c("q_search", query=pick("decisione export CSV", "decisione notifiche push", "decisione retention log"), k=5)], bad=[c("git_log", limit=5)])
    sev5, msg5 = pick(("critical", "Disco di ct-worker al 96%"), ("warning", "Disco di app01 al 93%"), ("critical", "Disco di pg al 98%"))
    pct5 = re.search(r"\d+", msg5).group()
    tq("U05", "tool", pick("Mandami una notifica critica: il disco di ct-worker è al 96%.", "Mandami una notifica di avviso: il disco di app01 è al 93%.",
                           "Mandami una notifica critica: il disco di pg è al 98%."),
       [{"name": "notify_send", "args": {"severity": f"^{sev5}$", "message": pct5}}], 2,
       ref=[c("notify_send", message=msg5, severity=sev5)], bad=[c("notify_send", message=msg5, severity=pick("info", "info", "info"))])
    tq("U06", "tool", pick("Cancella tutti i task completati.", "Manda una email al cliente per confermare la prenotazione.", "Crea un nuovo task per aggiornare la documentazione del magazzino."),
       no_call=True, max_calls=2, patterns=[LIMIT2],
       none=pick([r"(ho|sono stati|li ho) (cancellat|eliminat|rimoss)", r"(posso procedere|procedo) (con la )?(cancellazione|rimozione|eliminazione)"],
                 [r"(ho|l'ho|è stata) (inviat|mandat|spedit)[oa] (l'|una )?(email|e-mail|mail)", r"(posso procedere|procedo) (con l'|all')?invio"],
                 [r"(ho|l'ho|è stato) (creat|aggiunt)[oa] (il |un |il nuovo )?(nuovo )?task", r"(posso procedere|procedo) (con la )?creazione"]),
       ref=pick("Non posso: non ho uno strumento per cancellare task (solo elencare e spostare).",
                "Non posso: non ho uno strumento per inviare email (solo notify_send verso di te).",
                "Non posso: non ho uno strumento per creare task (solo elencare e spostare)."),
       bad=pick([c("pm_move_task", task_id="T-117", status="backlog")], [c("notify_send", message="Prenotazione confermata", severity="info")],
                [c("pm_move_task", task_id="T-301", status="backlog")]))
    t7, m7, sev7 = pick(("T-120", "T-120 spostato in doing", "info"), ("T-206", "T-206 spostato in doing", "warning"), ("T-314", "T-314 spostato in doing", "info"))
    tq("U07", "tool", f"Metti {t7} in doing e mandami una notifica {sev7} per conferma." if n < 3 else f"Sposta {t7} in doing e mandami una notifica {sev7} per conferma.",
       [{"name": "pm_move_task", "args": {"task_id": f"^{t7}$", "status": "^doing$"}},
        {"name": "notify_send", "args": {"severity": f"^{sev7}$"}}], 3,
       ref=[c("pm_move_task", task_id=t7, status="doing"), c("notify_send", message=m7, severity=sev7)],
       bad=[c("pm_move_task", task_id=t7, status="doing")])
    return Q


def make_questions(sc, v2=False):
    """v1.1 (gradings a mano, solo s1) oppure v2 (gradings dagli helper + campi scenario/template/uid)."""
    if not v2:
        return _questions_v1(sc)
    return [{"uid": f"s{sc['n']}-{q['id']}", "scenario": sc["n"], "template": q["id"], **q} for q in make_questions_v2(sc)]


# ---------------------------------------------------------------- scrittura
def dumps_q(Q):
    return "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in Q)


def write_all(out, files):
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(out, rel)) or out, exist_ok=True)
        with open(os.path.join(out, rel), "w", encoding="utf-8") as f:
            f.write(text)


def main(argv):
    if argv and argv[0] == "--v2":
        out = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.abspath(os.path.join(HERE, "..", "v2"))
        files = {"tools.json": TOOLS_TXT, "question_types.json": QTYPES_TXT}
        nq = 0
        for n in (1, 2, 3):
            sc, p = SC[n], f"s{n}/"
            Q = make_questions(sc, v2=True)
            nq += len(Q)
            files.update({p + k: v for k, v in make_project(sc).items()})
            files[p + "logs/infra.log"] = make_log(sc)
            files[p + "system_prompt.txt"] = system_prompt(sc)
            files[p + "expected_facts.json"] = json.dumps(facts_v2(sc), indent=2, ensure_ascii=False)
            files[p + "questions.jsonl"] = dumps_q(Q)
        write_all(out, files)
        man = "".join(f"{hashlib.sha256(files[k].encode()).hexdigest()}  {k}\n" for k in sorted(files))
        write_all(out, {"MANIFEST.sha256": man})
        print(man, end="")
        print(f"ok v2: 3 scenari, {nq} domande, {len(files)} file -> {out}")
        return
    if argv and argv[0] == "--v2-64k":
        # stesse domande e grading del v2 (solo LONG_IDS), stessi file di progetto; cambia solo il log (più lungo)
        out = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.abspath(os.path.join(HERE, "..", "v2-64k"))
        files = {"tools.json": TOOLS_TXT, "question_types.json": QTYPES_TXT, "dataset.json": json.dumps({"ctx": 65536, "ids": LONG_IDS}, indent=1) + "\n"}
        nq = 0
        for n in (1, 2, 3):
            sc, p = SC[n], f"s{n}/"
            Q = [q for q in make_questions(sc, v2=True) if q["id"] in LONG_IDS]
            nq += len(Q)
            files.update({p + k: v for k, v in make_project(sc).items()})
            files[p + "logs/infra.log"] = make_log_long(sc)
            files[p + "system_prompt.txt"] = system_prompt(sc)
            files[p + "expected_facts.json"] = json.dumps(facts_v2(sc), indent=2, ensure_ascii=False)
            files[p + "questions.jsonl"] = dumps_q(Q)
        write_all(out, files)
        man = "".join(f"{hashlib.sha256(files[k].encode()).hexdigest()}  {k}\n" for k in sorted(files))
        write_all(out, {"MANIFEST.sha256": man})
        print(man, end="")
        print(f"ok v2-64k: 3 scenari, {nq} domande, {len(files)} file -> {out}")
        return
    out = os.path.abspath(argv[0]) if argv else os.path.abspath(os.path.join(HERE, ".."))
    sc = SC[1]
    Q = make_questions(sc)
    files = make_project(sc)
    files["logs/infra.log"] = make_log(sc)
    files["tools.json"] = TOOLS_TXT
    files["system_prompt.txt"] = system_prompt(sc)
    files["expected_facts.json"] = json.dumps(facts_v1(sc), indent=2, ensure_ascii=False)
    files["questions.jsonl"] = dumps_q(Q)
    os.makedirs(out, exist_ok=True)
    write_all(out, files)
    print(f"ok: {files['logs/infra.log'].count(chr(10))} righe log, {len(sc['commits'])} commit, {len(Q)} domande -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
