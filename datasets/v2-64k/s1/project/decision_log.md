# Decision log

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
