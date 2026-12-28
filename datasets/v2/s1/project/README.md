# lumen-orders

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
