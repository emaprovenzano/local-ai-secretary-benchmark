# Next steps (aggiornato 2026-10-11)

## Proposte (da approvare)
- T-130 Rate limiting sulle API pubbliche
- T-131 Dashboard delle metriche di export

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
