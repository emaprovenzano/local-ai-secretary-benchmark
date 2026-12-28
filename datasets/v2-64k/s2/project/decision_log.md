# Decision log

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
