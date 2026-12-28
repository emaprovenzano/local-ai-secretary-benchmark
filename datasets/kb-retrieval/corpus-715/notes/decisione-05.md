# Decisione 05 — il motore delle code

Il 4 luglio 2026 è stato deciso di usare Redis per il motore delle code. L'alternativa RabbitMQ è stata scartata. Motivo principale: meno componenti da mantenere. I log sono stati controllati per sette giorni dopo l'intervento. Resta da valutare se estendere la stessa impostazione agli altri servizi. Non sono emerse anomalie durante la verifica successiva.
