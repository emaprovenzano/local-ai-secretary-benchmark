# verdi-booking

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
