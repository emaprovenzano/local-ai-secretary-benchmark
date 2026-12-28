# Logica delle checklist di rilascio

Ogni progetto ha una checklist in `progetti/<progetto>/checklist-rilascio.md`. Ogni voce ha uno di tre stati:
- `[x]` fatta;
- `[ ]` da fare;
- `[!]` bloccante: c'è un problema aperto che impedisce di completarla.

Regole:
1. Si rilascia solo se tutte le voci obbligatorie, marcate `(obbl.)`, sono `[x]`.
2. Una voce `[!]` blocca il rilascio finché non torna `[x]`, anche se tutte le altre sono fatte; va segnalata al responsabile del progetto.
3. Le voci facoltative possono restare `[ ]`, ma vanno elencate nelle note di rilascio come lavoro rimandato.
4. Il certificato TLS deve avere almeno 14 giorni di validità il giorno del rilascio.
5. Si rilascia dal lunedì al giovedì, mai il venerdì.
