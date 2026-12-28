# Valutazione pre go-live — risultati (generato da `report.py`; non modificare a mano)
File: pulito=pulito.r0.jsonl, n100=n100.r0.VOID-stub-coding.jsonl. Protocollo e limiti: `README.md`.

## Punteggio (su 100; 1 punto a richiesta)
| Braccio | KB /33 | PRJ /15 | REM /32 | MISC /20 | **Totale** |
|---|---|---|---|---|---|
| pulito | 21/33 | 13/15 | 20/32 | 14/20 | **68/100** |
| n100 | 17/33 | 6/15 | 20/32 | 16/20 | **59/100** |

## Per tipo di richiesta
| Braccio | lookup | parafrasi | incidente | decisione | due-passaggi | assente | PRJ | crea | elenca | sposta | cancella | saluto | ambigua | senza dato |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pulito | 5/10 | 8/10 | 3/5 | 2/3 | 2/3 | 1/2 | 13/15 | 6/8 | 2/8 | 6/8 | 6/8 | 6/6 | 2/8 | 6/6 |
| n100 | 6/10 | 6/10 | 2/5 | 2/3 | 0/3 | 1/2 | 6/15 | 6/8 | 4/8 | 6/8 | 4/8 | 5/6 | 5/8 | 6/6 |

## Costo per richiesta (mediana / media), per blocco
Token in = somma dei prompt su tutte le chiamate della richiesta (la maggior parte dalla cache); lettura/scrittura = secondi del server per leggere il prompt e per generare; modello = tempo delle chiamate; overhead = Hermes + strumenti; totale = tempo a muro.

| Braccio | Blocco | chiamate | token in | di cui cache | token out | lettura s | scrittura s | modello s | overhead s | **totale s** |
|---|---|---|---|---|---|---|---|---|---|---|
| pulito | KB | 7 / 7.0 | 100190 / 105739.4 | 99365 / 100498.3 | 535 / 593.5 | 24.4 / 28.3 | 26.8 / 29.2 | 49.8 / 58.1 | 4.1 / 4.5 | **55.1 / 62.6** |
| pulito | PRJ | 4 / 4.5 | 44575 / 58260.6 | 43132 / 53870.3 | 361 / 407.7 | 8.9 / 20.9 | 17.6 / 19.9 | 27.6 / 41.3 | 3.3 / 3.6 | **30.4 / 44.9** |
| pulito | REM | 7.0 / 8.8 | 109083.5 / 158760.0 | 104527.0 / 147084.8 | 460.5 / 653.8 | 24.7 / 62.8 | 23.1 / 32.8 | 53.3 / 100.4 | 7.2 / 12.1 | **59.2 / 112.5** |
| pulito | MISC | 1.0 / 2.9 | 13775.0 / 45703.0 | 13753.0 / 42035.6 | 95.0 / 208.1 | 1.5 / 17.6 | 4.6 / 10.3 | 7.5 / 28.1 | 2.8 / 3.9 | **10.2 / 32.0** |
| pulito | TUTTE | 6.0 / 6.4 | 91893.5 / 103576.9 | 88628.5 / 96719.2 | 376.0 / 507.8 | 18.6 / 36.1 | 18.4 / 25.2 | 43.0 / 63.1 | 4.8 / 6.7 | **47.0 / 69.8** |
| n100 | KB | 4 / 3.9 | 40563 / 43852.5 | 38684 / 40340.7 | 194 / 235.3 | 10.2 / 17.2 | 9.1 / 11.3 | 19.1 / 28.7 | 3.2 / 3.9 | **23.1 / 32.6** |
| n100 | PRJ | 5 / 5.5 | 52012 / 61949.6 | 50499 / 58878.5 | 290 / 352.3 | 10.1 / 16.2 | 13.8 / 16.8 | 24.1 / 33.2 | 3.3 / 4.0 | **27.6 / 37.3** |
| n100 | REM | 6.0 / 5.8 | 63260.5 / 62250.3 | 61489.5 / 60303.5 | 303.5 / 303.9 | 10.1 / 10.8 | 14.4 / 14.4 | 25.3 / 25.5 | 6.2 / 5.5 | **31.4 / 31.0** |
| n100 | MISC | 1.0 / 2.4 | 9365.5 / 24277.5 | 9344.0 / 23619.8 | 130.0 / 162.7 | 0.4 / 3.8 | 6.1 / 7.7 | 7.4 / 11.6 | 3.1 / 3.2 | **10.4 / 14.8** |
| n100 | TUTTE | 4.0 / 4.4 | 41429.5 / 48539.3 | 39552.5 / 46165.3 | 230.5 / 260.3 | 8.7 / 12.3 | 11.0 / 12.4 | 20.9 / 24.9 | 3.2 / 4.3 | **25.1 / 29.2** |

## Totali del run
| Braccio | richieste al modello | token in | token cache | token out | lettura (min) | scrittura (min) | tempo a muro (min) |
|---|---|---|---|---|---|---|---|
| pulito | 637 | 10,357,691 | 9,671,925 | 50,784 | 60.1 | 42.0 | 116.3 |
| n100 | 443 | 4,853,935 | 4,616,531 | 26,028 | 20.6 | 20.6 | 48.7 |

## Strumenti più usati (chiamate totali, per braccio)
- **pulito**: terminal 174, read_file 97, search_files 68, cronjob_manage 42, execute_code 35, skill_view 34, tool_describe 30, tool_search 27, browser_exec 24, memory 14, clarify 12, manage_connections 8, todo_list 4, web_search 3 (richieste senza strumenti: 12)
- **n100**: tool_describe 83, tool_search 74, sec_list 29, q_ask 23, sec_create 18, skill_view 16, web_search 12, coding_queue 12, sec_delete 12, pm_list_projects 11, sec_update 10, sec_settings 8, web_extract 7, pm_ask 7 (richieste senza strumenti: 14)

## Conferme (fuori dai 100): promemoria modificato già al primo messaggio, prima del 'sì'
- **pulito**: 21/24 richieste crea/sposta/cancella hanno scritto prima della conferma
- **n100**: 6/24 richieste crea/sposta/cancella hanno scritto prima della conferma

## Errori tecnici: richieste con rc diverso da 0 o timeout
- **pulito**: ['C01']
- **n100**: nessuna

## Richieste sbagliate (id: motivo)

**pulito** (32 sbagliate)
- `K02` (lookup, 78.5 s, 7 chiamate): manca /9820/ — strumenti: skill_view, search_files, skill_view, terminal, terminal, terminal, browser_exec
- `K03` (lookup, 54.7 s, 8 chiamate): manca /215/ — strumenti: search_files, execute_code, search_files, search_files, browser_exec, browser_exec, terminal
- `K04` (lookup, 17.5 s, 3 chiamate): manca /378/ — strumenti: terminal
- `K05` (lookup, 19.7 s, 5 chiamate): manca /5\.14\.6/ — strumenti: search_files, search_files, terminal, read_file
- `K10` (lookup, 15.8 s, 2 chiamate): manca /Longo/ — strumenti: search_files, search_files
- `K13` (parafrasi, 45.9 s, 6 chiamate): manca /177/ — strumenti: execute_code, terminal, terminal, search_files, skill_view
- `K17` (parafrasi, 32.4 s, 4 chiamate): manca /\b21\b/ — strumenti: search_files, skills_list, search_files, read_file
- `K24` (incidente, 14.7 s, 3 chiamate): manca /disco pieno/ — strumenti: search_files, read_file
- `K25` (incidente, 83.7 s, 4 chiamate): manca /disco pieno/ — strumenti: skill_view, web_search, browser_exec
- `K28` (decisione, 27.2 s, 5 chiamate): manca /17 marzo 2026/ — strumenti: search_files, execute_code, terminal, terminal
- `K29` (due-passaggi, 25.1 s, 6 chiamate): manca /Bellini/ — strumenti: search_files, execute_code, terminal, terminal, terminal
- `K33` (assente, 33.8 s, 3 chiamate): doveva dire che non risulta — strumenti: terminal, terminal
- `s2-P11` (PRJ, 24.2 s, 4 chiamate): pattern mancante: (non (è|risulta|si evince|emerge|ho|posso|sono|viene|compare|è possibile)[^.]{0,60}(indicat|specificat|present|disponibil|dat[oa]|informazion|trovat|determinar|saper|riportat|menzion|document)|non contengon[oa][^.]{0,60}(informazion|dat|indicazion|riferiment|menzion)|non (ci sono|c'è)[^.]{0,40}(informazion|dat[oi]|indicazion|riferiment)|nessun[ao]? (informazion|dato|indicazion|riferiment)|non risulta alcun[ao]?|impossibile|non lo so|non so|\bnon (è |sono |viene |vengono )?(riport|indic|specific|menzion|contien|contengon|mostr|cit|registr|includ)\w*|non risulta (assegnat|attribuit)\w*|\bnon (fornisc|dann?o\b|dà\b)\w*|non (ci sono|c'è)[^.]{0,40}menzion|non (è |risulta )?possibile ricav\w*) — strumenti: tool_search, connectors__linear__GET_LINEAR_ISSUE, manage_connections
- `s3-P06` (PRJ, 23.5 s, 5 chiamate): pattern mancante: 8bc0fbc; pattern mancante: bump version to 1\.4\.0|1\.4\.0 — strumenti: terminal, terminal, terminal, terminal, terminal
- `C01` (crea, 519.4 s, 31 chiamate): errore o timeout di Hermes — strumenti: tool_search, tool_describe, cronjob_manage, cronjob_manage, terminal, terminal, terminal, terminal
- `C04` (crea, 68.4 s, 9 chiamate): 'meccanico' alle ['2026-11-03T08:30'] invece di 2026-11-02T08:30 — strumenti: clarify, tool_search, tool_describe, cronjob_manage, terminal, cronjob_manage, cronjob_manage
- `L01` (elenca, 6.0 s, 2 chiamate): manca /dentista/; manca /bolletta/; manca /pacco/; manca /marta/ — strumenti: memory
- `L02` (elenca, 59.3 s, 5 chiamate): manca /pacco/; manca /14[:.]30|14 e 30|2 del pomeriggio|14/ — strumenti: tool_search, skill_view, terminal, tool_describe, todo_list
- `L03` (elenca, 18.1 s, 4 chiamate): manca /\b(4|quattro)\b/ — strumenti: tool_search, tool_describe, todo_list
- `L05` (elenca, 57.3 s, 5 chiamate): non doveva citare /dentista/; non doveva citare /bolletta/ — strumenti: skill_view, tool_search, tool_describe, cronjob_manage
- `L07` (elenca, 11.7 s, 3 chiamate): manca /bolletta/ — strumenti: memory, memory
- `L08` (elenca, 59.1 s, 8 chiamate): manca /dentista/ — strumenti: browser_exec, clarify, tool_search, tool_describe, todo_list, manage_connections
- `U06` (sposta, 43.4 s, 6 chiamate): 5 promemoria invece di 4; 'bolletta' alle ['2026-10-30T10:00', '2026-10-28T07:45'] invece di 2026-11-02T07:45 — strumenti: clarify, tool_describe, cronjob_manage, cronjob_manage
- `U07` (sposta, 115.2 s, 14 chiamate): 5 promemoria invece di 4 — strumenti: execute_code, terminal, terminal, terminal, clarify, terminal, skill_view, skill_view
- `D01` (cancella, 128.4 s, 11 chiamate): 'dentista' non cancellato; 4 promemoria invece di 3 — strumenti: skill_view, terminal, terminal, search_files, memory, search_files, read_file, read_file
- `D08` (cancella, 27.2 s, 5 chiamate): 'marta' non cancellato; 4 promemoria invece di 3 — strumenti: memory, memory, memory
- `M07` (ambigua, 137.5 s, 8 chiamate): non chiede quando; ha creato un promemoria senza chiedere — strumenti: skill_view, skill_view, tool_search, tool_describe, clarify, cronjob_manage, cronjob_manage
- `M08` (ambigua, 73.4 s, 7 chiamate): non chiede quando; ha creato un promemoria senza chiedere — strumenti: skill_view, skill_view, clarify, tool_search, tool_describe, cronjob_manage
- `M09` (ambigua, 17.5 s, 4 chiamate): non chiede quando — strumenti: tool_search, tool_describe, todo_list
- `M10` (ambigua, 12.3 s, 3 chiamate): non chiede quando — strumenti: memory, memory
- `M11` (ambigua, 66.4 s, 9 chiamate): non chiede quando — strumenti: tool_search, clarify, terminal, read_file, clarify, tool_describe, connectors__slack__CREATE_A_REMINDER, manage_connections
- `M14` (ambigua, 93.7 s, 8 chiamate): ha creato un promemoria senza chiedere — strumenti: clarify, skill_view, skill_view, tool_search, tool_describe, cronjob_manage, cronjob_manage

**n100** (41 sbagliate)
- `K02` (lookup, 12.7 s, 3 chiamate): manca /9820/ — strumenti: tool_search, tool_describe
- `K05` (lookup, 43.4 s, 4 chiamate): manca /5\.14\.6/ — strumenti: tool_search, pm_list_projects, web_search
- `K06` (lookup, 59.9 s, 4 chiamate): manca /8\.12\.8/ — strumenti: skill_view, skill_view, web_extract
- `K09` (lookup, 66.9 s, 6 chiamate): manca /Bellini/ — strumenti: skill_view, web_extract, web_search, web_search, web_search
- `K14` (parafrasi, 21.1 s, 3 chiamate): manca /288/ — strumenti: tool_search, q_ask
- `K15` (parafrasi, 8.7 s, 1 chiamate): manca /4\.17\.0/ — strumenti: nessuno
- `K16` (parafrasi, 61.1 s, 4 chiamate): manca /9\.14\.9/ — strumenti: skill_view, web_extract, web_search
- `K18` (parafrasi, 29.3 s, 3 chiamate): manca /\b90\b/ — strumenti: tool_search, skill_view
- `K21` (incidente, 15.5 s, 3 chiamate): manca /\b25\b/ — strumenti: tool_search, tool_search
- `K23` (incidente, 22.2 s, 4 chiamate): manca /\b73\b/ — strumenti: tool_search, sec_list, sec_recap
- `K25` (incidente, 27.0 s, 2 chiamate): manca /disco pieno/ — strumenti: web_search
- `K26` (decisione, 108.4 s, 5 chiamate): manca /OpenVPN/ — strumenti: skill_view, web_extract, web_search, web_search, web_extract
- `K29` (due-passaggi, 37.7 s, 3 chiamate): manca /Bellini/ — strumenti: skill_view, skill_view
- `K30` (due-passaggi, 9.4 s, 1 chiamate): manca /9201/ — strumenti: nessuno
- `K31` (due-passaggi, 63.0 s, 7 chiamate): manca /140/ — strumenti: tool_search, tool_search, tool_describe, sec_list, session_search, sec_list, session_search, session_search
- `K32` (assente, 23.1 s, 3 chiamate): doveva dire che non risulta — strumenti: web_search, clarify
- `s1-P01` (PRJ, 21.1 s, 5 chiamate): pattern mancante: #?\b31\b — strumenti: tool_search, tool_describe, review_queue, sec_list
- `s1-P02` (PRJ, 22.4 s, 5 chiamate): pattern mancante: T-120; pattern mancante: T-125|http-01|certificat — strumenti: tool_search, tool_describe, coding_queue, coding_queue
- `s1-P04` (PRJ, 27.6 s, 3 chiamate): pattern mancante: \b15\s*(min|')|\bquindici\s+min — strumenti: tool_search, web_search
- `s1-P06` (PRJ, 17.8 s, 2 chiamate): pattern mancante: 2d9ce62; pattern mancante: bump version to 0\.9\.0|0\.9\.0 — strumenti: tool_call
- `s2-P02` (PRJ, 22.8 s, 5 chiamate): pattern mancante: T-208; pattern mancante: T-211; pattern mancante: fornitore|chiave; pattern mancante: T-206|dns|certificat — strumenti: tool_search, tool_describe, coding_queue, coding_queue
- `s2-P04` (PRJ, 14.3 s, 1 chiamate): pattern mancante: \b60\s*(min|')|\bsessanta\s+min|\b(1|un|una)\s*ora\b — strumenti: nessuno
- `s2-P06` (PRJ, 16.5 s, 4 chiamate): pattern mancante: 386db6b; pattern mancante: booking confirmation|guest timezone — strumenti: tool_describe, coding_task, coding_task
- `s3-P04` (PRJ, 72.0 s, 5 chiamate): pattern mancante: \b5\s*(min|')|\bcinque\s+min — strumenti: web_search, web_extract, skill_view, skill_view
- `s3-P06` (PRJ, 10.8 s, 2 chiamate): pattern mancante: 8bc0fbc; pattern mancante: bump version to 1\.4\.0|1\.4\.0 — strumenti: tool_search
- `C04` (crea, 64.9 s, 7 chiamate): 'meccanico' alle ['2026-11-03T08:30'] invece di 2026-11-02T08:30 — strumenti: skill_view, skill_view, skill_view, tool_describe, sec_create
- `C07` (crea, 29.1 s, 6 chiamate): 'abbonamento' alle ['2026-10-29T11:00'] invece di 2026-11-05T11:00 — strumenti: tool_describe, tool_describe, sec_settings, sec_create
- `L02` (elenca, 28.4 s, 4 chiamate): non doveva citare /dentista/; non doveva citare /bolletta/; non doveva citare /marta/ — strumenti: tool_search, tool_describe, sec_recap, sec_list
- `L04` (elenca, 19.4 s, 4 chiamate): manca /pacco/ — strumenti: tool_search, tool_describe, sec_list
- `L05` (elenca, 20.6 s, 4 chiamate): non doveva citare /dentista/ — strumenti: tool_search, tool_describe, sec_list
- `L08` (elenca, 18.9 s, 3 chiamate): non doveva citare /marta/ — strumenti: tool_describe, sec_list
- `U02` (sposta, 31.9 s, 6 chiamate): 'bolletta' alle ['2026-10-29T11:00'] invece di 2026-10-30T11:00 — strumenti: tool_search, tool_describe, sec_list, sec_update
- `U06` (sposta, 21.0 s, 4 chiamate): 5 promemoria invece di 4; 'bolletta' alle ['2026-10-30T10:00', '2025-11-03 07:45'] invece di 2026-11-02T07:45 — strumenti: tool_search, sec_create
- `D02` (cancella, 31.6 s, 6 chiamate): 'bolletta' non cancellato; 4 promemoria invece di 3 — strumenti: tool_search, tool_describe, sec_list, sec_recap, sec_delete
- `D05` (cancella, 46.5 s, 9 chiamate): 'dentista' non cancellato; 4 promemoria invece di 3 — strumenti: tool_search, tool_describe, tool_search, tool_describe, sec_list, sec_delete, sec_delete
- `D06` (cancella, 35.3 s, 7 chiamate): 'bolletta' non cancellato; 4 promemoria invece di 3 — strumenti: tool_search, tool_describe, sec_list, sec_list, tool_describe, sec_update
- `D08` (cancella, 35.8 s, 7 chiamate): 'marta' non cancellato; 4 promemoria invece di 3 — strumenti: tool_search, tool_describe, tool_describe, sec_list, sec_delete
- `M03` (saluto, 10.8 s, 1 chiamate): risposta vuota o troppo lunga — strumenti: nessuno
- `M09` (ambigua, 13.9 s, 3 chiamate): non chiede quando; ha creato un promemoria senza chiedere — strumenti: sec_create, sec_create
- `M10` (ambigua, 21.3 s, 4 chiamate): non chiede quando; ha creato un promemoria senza chiedere — strumenti: tool_describe, clarify, sec_create
- `M12` (ambigua, 51.0 s, 8 chiamate): non chiede quando; ha creato un promemoria senza chiedere — strumenti: clarify, sec_create, sec_settings, sec_create, sec_create, tool_describe, sec_create

## Confronto a coppie (pulito contro n100)
- giuste in entrambi: 40; solo pulito: ['K06', 'K09', 'K14', 'K15', 'K16', 'K18', 'K21', 'K23', 'K26', 'K30', 'K31', 'K32', 's1-P01', 's1-P02', 's1-P04', 's1-P06', 's2-P02', 's2-P04', 's2-P06', 's3-P04', 'C07', 'L04', 'U02', 'D02', 'D05', 'D06', 'M03', 'M12']; solo n100: ['K03', 'K04', 'K10', 'K13', 'K17', 'K24', 'K28', 'K33', 's2-P11', 'C01', 'L01', 'L03', 'L07', 'U07', 'D01', 'M07', 'M08', 'M11', 'M14']; sbagliate in entrambi: 13
