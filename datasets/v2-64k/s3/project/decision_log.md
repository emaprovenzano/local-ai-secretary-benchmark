# Decision log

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
