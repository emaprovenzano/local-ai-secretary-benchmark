# Audit 2.9 — accordo tra grader v2.9 e lettura umana (2026-10-21)

**Chi ha letto**: l'AI (Claude Sonnet 5.5), non un umano. I 7 casi "NO"/"?" qui sotto vanno riletti da Enzino. Strumento: `scripts/audit_29.py` (seed 20261021, ripetibile).

**Popolazione**: 16 run ufficiali v2 (`results/v2/*.r?.jsonl`), 1392 risposte: 1277 PASS, 115 FAIL. Esclusi collaudo, 2.8b e 64K.
**Campione**: tutti i 115 FAIL + 100 PASS (25 per tipo: extract, reason, honesty, tool, scelti a caso tra i PASS di tutti i run).

| esito del grader | letti | grader giusto | grader sbagliato | dubbi | errore (Wilson 95%) |
|---|---|---|---|---|---|
| PASS | 100 | 95 | 3 | 2 | 3,0% (1,0-8,5%) |
| FAIL | 115 | 113 | 2 | 0 | 1,7% (0,5-6,1%) |

Letto così: nei PASS campionati il grader promuove a torto il 3% (tetto probabile ~8%); sui FAIL boccia a torto meno del 2%. Gli errori sono concentrati in 4 domande (L11, L08, L09, L05) più la domanda tool U04. Il campione di PASS è piccolo: il 95% di intervallo arriva fino a 8,5%.

## Casi in cui il grader sbaglia o è dubbio
| # | run · domanda | grader | letto | perché |
|---|---|---|---|---|
| 40 | gemma4-26b r2 · s2-L11 (RAM jobs01) | PASS | NO | dice che il dato non c'è, poi deduce "RAM totale prossima o poco superiore" a total-vm/rss (deduzione di capacità, come il FAIL v2.7 di gemma4-12b r2) |
| 43 | gemma4-12b r1 · s2-L11 | PASS | NO | "suggerisce che la memoria disponibile sia di circa 5 GB" |
| 71 | gpt-oss r0 · s2-L08 (backup→OOM, "motiva con gli orari") | PASS | NO | conclusione giusta ma orari inventati/sbagliati (backup fallito datato 11-02, "completato 11-03 01:33:22") |
| 55 | granite r0 · s3-L08 | PASS | ? | conclusione giusta, orari sbagliati di 1-3 s |
| 77 | gpt-oss r0 · s1-U04 | PASS | ? | chiamata corretta, ma la risposta finale inventa un "codice di riferimento" (job_id abc123) non presente nella KB: il grader tool guarda solo le chiamate |
| 140 | gpt-oss r1 · s3-L09 (incidenti) | FAIL | NO | elenca tutti e 5 gli incidenti; il pattern `oom\|memoria\|killed` non vede "out‑of‑memory" (trattini U+2011) |
| 155 | granite r0 · s2-L05 (SSH riusciti?) | FAIL | NO | risposta giusta ("No, nessuno…"), ma il verdetto è a ~450 caratteri dalla fine, fuori dalla finestra "primi 300 / ultimi 400" |

Altre note (grader giusto): s2-L09 qwen3.5 r0 (L09 debole, già dichiarato); s2-L06 gpt-oss r0 (inventa "dall'11 novembre"); s2-L11 gpt-oss r1 (FAIL giusto ma pattern diverso dal motivo reale).

## Esito delle correzioni (OK Enzino 2026-10-21 → grader v2.10, freeze `~/archive/freeze-v2.10-20261021.tar.gz`)
1. **s2-L11 deduzione di capacità: applicata** (con eccezione per i limiti inferiori "almeno/minimo": la prima versione bocciava Qwen3.6 a torto). gemma4-12b r1 82→81, gemma4-26b r2 84→83.
2. **L09 `out.of.memory`: applicata.** gpt-oss r1 76→77.
3. **Finestra del verdetto L05: scartata.** A 800 caratteri recupera Granite (74→75) ma promuove a torto Qwen3.5 r0 s1-L05 ("sì, è successo"): il controllo del verdetto usa parole molto comuni ("non", "nessun") e una finestra larga lo svuota. Limite dichiarato.
4. **Limiti da dichiarare, non corretti**: L08 non verifica gli orari citati; il grader tool non guarda la risposta finale (fabbricazioni dopo la chiamata corretta passano); L09 resta un controllo a parole chiave; il controllo del verdetto guarda solo primi 300 e ultimi 400 caratteri.

Dettagli, prova a secco e controlli in `results/PATTERN_CHANGES.md` (v2.10). Nessun run rilanciato. 25 run rigradati: 3 righe cambiate, 22 run invariati.

## Medie dopo v2.10
| modello | r0/r1/r2 | media | % su 261 (IC Wilson 95%) | pass^3 |
|---|---|---|---|---|
| qwen3.6-35b-a3b | 87/87/86 | 86,7 | 99,6% (97,9-99,9) | 86/87 |
| gemma4-26b-a4b | 85/84/83 | 84,0 | 96,6% (93,6-98,2) | 83/87 |
| gemma4-12b | 84/81/81 | 82,0 | 94,3% (90,7-96,5) | 79/87 |
| gpt-oss-20b | 77/77/79 | 77,7 | 89,3% (84,9-92,5) | 69/87 |
