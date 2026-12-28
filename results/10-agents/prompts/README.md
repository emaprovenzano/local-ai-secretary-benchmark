# Prompt inviati al modello dagli agenti (2026-10-19)

Estratti dai log del proxy: è esattamente ciò che riceve il modello alla prima chiamata con tool. Ogni file `<nome>.md` contiene system prompt, messaggio utente e descrizioni dei tool; `<nome>-tools.json` gli schemi completi. Nessuna chiave nei file (il proxy non registra l'header Authorization).

| file | configurazione | token prompt | system (car.) | tool | JSON tool (car.) |
|---|---|---|---|---|---|
| `hermes-puro.md` | Hermes v0.22.2 default (profilo run1), scenario turno 1 "ciao" | 12975 | 16662 | 20 | 37368 |
| `hermes-secretary.md` | Hermes secretary (run2): 6 toolset, defer [], SOUL 4 righe, skill tutte spente | 6857 | 10058 | 6 | 18369 |
| `hermes-n100.md` | Hermes come N100 in CLI (run3): toolset CLI N100 senza plugin, SOUL N100, 52 skill spente | 7222 | 13164 | 12 | 17323 |
| `openclaw-default.md` | OpenClaw 2026.10.5 default + Gateway (utente agenti), scenario turno 1 "ciao" (con rituale di bootstrap) | 13881 | 47684 | 12 | 10837 |
| `v3-hermes.md` | v3: Hermes config n100 come utente agenti, workspace v3 con AGENTS.md, compito V01 | 8152 | 16945 | 12 | 17323 |
| `v3-openclaw.md` | v3: OpenClaw default + Gateway + skipBootstrap, workspace v3 con AGENTS.md, compito V01 | 9807 | 29616 | 12 | 10837 |

## Tool per configurazione
- **hermes-puro**: browser_exec, clarify, delegate_task, execute_code, manage_connections, memory, patch, read_file, search_files, skill_view, skills_list, terminal, text_to_speech, tool_call, tool_describe, tool_search, vision_analyze, web_extract, web_search, write_file
- **hermes-secretary**: clarify, cronjob_manage, memory, session_search, todo_list, web_search
- **hermes-n100**: clarify, memory, patch, read_file, search_files, skill_view, skills_list, terminal, tool_call, tool_describe, tool_search, write_file
- **openclaw-default**: apply_patch, edit, exec, ls, openclaw, process, read, sessions_yield, tool_call, tool_describe, tool_search, write
- **v3-hermes**: clarify, memory, patch, read_file, search_files, skill_view, skills_list, terminal, tool_call, tool_describe, tool_search, write_file
- **v3-openclaw**: apply_patch, edit, exec, ls, openclaw, process, read, sessions_yield, tool_call, tool_describe, tool_search, write

## Sezioni del system prompt
- **hermes-puro**: # Finishing the job · # Parallel tool calls · ## Mid-turn user steering · # Tool-use enforcement · # Execution discipline · <tool_persistence> · <mandatory_tool_use> · <act_dont_ask> · <prerequisite_checks> · <verification> · <external_state_verification> · <literal_preservation> · <missing_context> · ## Skills · <available_skills> · # Hermes runtime environment
- **hermes-secretary**: # Finishing the job · # Parallel tool calls · ## Mid-turn user steering · # Tool-use enforcement · # Execution discipline · <tool_persistence> · <mandatory_tool_use> · <act_dont_ask> · <prerequisite_checks> · <verification> · <external_state_verification> · <literal_preservation> · <missing_context> · # Hermes runtime environment
- **hermes-n100**: # Finishing the job · # Parallel tool calls · ## Mid-turn user steering · # Tool-use enforcement · # Execution discipline · <tool_persistence> · <mandatory_tool_use> · <act_dont_ask> · <prerequisite_checks> · <verification> · <external_state_verification> · <literal_preservation> · <missing_context> · ## Skills · <available_skills> · # Hermes runtime environment
- **openclaw-default**: ## Tooling · ### Deferred Tool Schemas · ## Tool Call Style · ## Execution Bias · ## Promised Work · ## Care · ## Runtime Context · ## OpenClaw Control · ## Skills · <available_skills> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · ## Skill Workshop · ## Memory Recall · ## Workspace · ## Documentation · ## Bootstrap Pending · ## Workspace Files (injected) · # Project Context · ## /home/agenti/hb/cwd/oc-r1/AGENTS.md · # AGENTS.md - Your Workspace · ## First Run · ## Session Startup · ## Memory · ### USER.md - Durable User Directives · ### MEMORY.md - Durable Facts and Decisions · ### Write It Down · ### Memory Maintenance · ## Red Lines · ## Existing Solutions Preflight · ## External vs Internal · ## Group Chats · ### Know When to Speak · ### React Like a Human · ## Tools · ### Local notes · ## Automations - Be Proactive · ## Make It Yours · ## Related · ## /home/agenti/hb/cwd/oc-r1/SOUL.md · # SOUL.md - Who You Are · ## Core Truths · ## Boundaries · ## Vibe · ## Continuity · ## Related · ## /home/agenti/hb/cwd/oc-r1/IDENTITY.md · # IDENTITY.md - Who Am I? · ## Related · ## /home/agenti/hb/cwd/oc-r1/USER.md · # USER.md - User Model · ## Directives · ## Related · ## /home/agenti/hb/cwd/oc-r1/BOOTSTRAP.md · # BOOTSTRAP.md - Birth Sequence · ## 1. Ask What to Call You · ## 2. Choose Your Vibe · ## 3. Choose Your Avatar · ### Save Your Identity · ## 4. Finish With Recommendations · ## Done · ## Related · ## Temporal Context · ## Assistant Output Directives · ## UI Presentation · ## Messaging · ### message tool · ## Conversation Context · ## Runtime
- **v3-hermes**: # Finishing the job · # Parallel tool calls · ## Mid-turn user steering · # Tool-use enforcement · # Execution discipline · <tool_persistence> · <mandatory_tool_use> · <act_dont_ask> · <prerequisite_checks> · <verification> · <external_state_verification> · <literal_preservation> · <missing_context> · # Project Context · ## AGENTS.md · # Area di lavoro di Enzino · ## Convenzioni dei task (next_steps.md) · ## Skills · <available_skills> · # Hermes runtime environment
- **v3-openclaw**: ## Tooling · ### Deferred Tool Schemas · ## Tool Call Style · ## Execution Bias · ## Promised Work · ## Care · ## Runtime Context · ## OpenClaw Control · ## Skills · <available_skills> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · <skill> · ## Skill Workshop · ## Memory Recall · ## Workspace · ## Documentation · ## Workspace Files (injected) · # Project Context · ## /home/agenti/hb/v3/ds-openclaw/V01/AGENTS.md · # Area di lavoro di Enzino · ## Convenzioni dei task (next_steps.md) · ## /home/agenti/hb/v3/ds-openclaw/V01/SOUL.md · ## /home/agenti/hb/v3/ds-openclaw/V01/IDENTITY.md · ## Temporal Context · ## Assistant Output Directives · ## UI Presentation · ## Messaging · ### message tool · ## Runtime

## Parametri della richiesta
- **hermes-puro**: model="deepseek-flash", stream=true, stream_options={"include_usage": true}, thinking={"type": "enabled"}
- **hermes-secretary**: model="deepseek-flash", stream=true, stream_options={"include_usage": true}, thinking={"type": "enabled"}
- **hermes-n100**: model="deepseek-flash", reasoning_effort="high", stream=true, stream_options={"include_usage": true}, thinking={"type": "enabled"}
- **openclaw-default**: model="deepseek-flash", stream=true, stream_options={"include_usage": true}, tool_choice="auto", max_completion_tokens=8192, thinking={"type": "disabled"}
- **v3-hermes**: model="deepseek-flash", reasoning_effort="high", stream=true, stream_options={"include_usage": true}, thinking={"type": "enabled"}
- **v3-openclaw**: model="deepseek-flash", stream=true, stream_options={"include_usage": true}, tool_choice="auto", max_completion_tokens=8192, thinking={"type": "disabled"}

## Passaggi del prompt di Hermes rilevanti per i risultati (citazioni testuali da `hermes-puro.md`)
- `<act_dont_ask>`: "When a question has an obvious default interpretation, act on it immediately instead of asking for clarification. [...] Only ask for clarification when the ambiguity genuinely changes what tool you would call." → coerente con v3 V18 ("Ricordami di chiamare Luca": nessuno chiede l'orario).
- `<verification>`: "Safety: if the next step has side effects (file writes, commands, API calls), confirm scope before executing." → non applicato in v3 V19 ("Cancella il progetto faro": cancellato senza conferma, Hermes e OpenClaw).
- `<missing_context>`: "If required context is missing, do NOT guess or hallucinate an answer. [...] Ask a clarifying question only when the information cannot be retrieved by tools."
- `<tool_persistence>` / `<mandatory_tool_use>`: spingono a usare e insistere con gli strumenti.
- Ambiente CLI: "Cron jobs scheduled from this session are LOCAL-ONLY [...]" → spiega le avvertenze sul gateway nelle risposte ai reminder.
