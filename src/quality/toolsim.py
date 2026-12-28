"""Tool simulati deterministici per il runner v2: tool_result(name, args, scdir).
Stessa logica di run_eval.py (v1), ma i file si leggono dalla cartella dello scenario (v2/sN/):
task e decisioni cambiano per scenario. Solo libreria standard."""
import json, os, re

TOOL_RESULT = "simulato v2: dati da <scenario>/project/ (next_steps.md, decision_log.md, git_log.txt)"


def _sections(text, rx):
    """Divide un markdown in {titolo: [righe]} sulle intestazioni che matchano rx."""
    out, cur = {}, None
    for line in text.splitlines():
        h = re.match(rx, line)
        if h:
            cur = h.group(1).strip()
            out[cur] = []
        elif cur and line.strip():
            out[cur].append(line.strip())
    return out


def tool_result(name, args, scdir):
    """Risultato simulato deterministico e coerente con i file del progetto dello scenario `scdir`."""
    def rd(p):
        with open(os.path.join(scdir, p), encoding="utf-8") as f:
            return f.read()
    args = args or {}
    if name == "pm_list_tasks":
        sec = {k.lower(): v for k, v in _sections(rd("project/next_steps.md"), r"^## (.+)").items()}
        st = args.get("status")
        tasks = [{"id": l[2:].split()[0], "title": l[2:].split(" ", 1)[1]} for l in sec.get(st, [])]
        return {"status": st, "tasks": tasks}
    if name == "pm_move_task":
        return {"ok": True, "task_id": args.get("task_id"), "status": args.get("status")}
    if name == "q_search":
        words = [w for w in re.findall(r"\w+", str(args.get("query", "")).lower()) if len(w) > 2]
        hits = [{"title": t, "text": " ".join(b)} for t, b in _sections(rd("project/decision_log.md"), r"^## (.+)").items()
                if any(w in (t + " " + " ".join(b)).lower() for w in words)]
        return {"results": hits[:int(args.get("k") or 3)]}
    if name == "notify_send":
        return {"ok": True, "sent": True, "severity": args.get("severity")}
    if name == "reminder_create":
        return {"ok": True, "id": "R-1", "when": args.get("when")}
    if name == "git_log":
        lines = [l for l in rd("project/git_log.txt").splitlines() if l.strip()]
        if args.get("since"):
            lines = [l for l in lines if len(l.split()) > 1 and l.split()[1] >= str(args["since"])[:10]]
        return {"commits": lines[:int(args.get("limit") or 20)]}
    return {"error": f"tool sconosciuto: {name}"}


if __name__ == "__main__":  # prova rapida: s1 deve dare gli stessi risultati di run_eval.py (v1)
    import sys
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v2", "s1")
    print(json.dumps(tool_result("pm_list_tasks", {"status": "blocked"}, d), ensure_ascii=False))
