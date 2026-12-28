# faro-inventory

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
