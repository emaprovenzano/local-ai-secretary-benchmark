#!/usr/bin/env python3
"""Orchestratore finto COMPLETO per il braccio n100 della valutazione pre go-live (golive/README.md). Solo libreria standard, solo localhost:9000.
Stessi dati del braccio pulito: KB = 715 note con ricerca FTS5 (fts+, riassunti), progetti = file di v2/s1-s3, promemoria in memoria.
Mondo scelto a ogni richiesta con POST /__reset. Conferma delle cancellazioni imposta dal codice: serve un messaggio utente successivo (/__turn).
Coda coding, piani, review ed e2e: vuote a ogni /__reset, con le stesse rotte dei 6 plugin (validate.py le prova tutte); le scritture su progetti/KB rispondono ok senza cambiare il mondo.
Ora: Europe/Rome, spostata di "shift_s" secondi (dato da /__reset) per la data fissa della valutazione.
Limite dichiarato: non è l'orchestratore vero (niente Qdrant, Postgres, latenze reali)."""
import datetime as dt, json, os, re, sys, time, urllib.parse, http.server
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(D, "kb-fts5"))
import kb_tools as K
NOTES = os.path.join(D, "kb-fts5", "xl", "notes")
KB = K.KB("fts+", NOTES, json.load(open(os.path.join(D, "kb-fts5", "summaries-xl.json"))))
PROJ = {}
for n, slug in ((1, "lumen-orders"), (2, "verdi-booking"), (3, "faro-inventory")):
    base = os.path.join(D, "v2", f"s{n}", "project")
    PROJ[f"s{n}"] = {"slug": slug, "files": {f: open(os.path.join(base, f), encoding="utf-8").read() for f in sorted(os.listdir(base))}}
LOG = os.path.expanduser(os.environ.get("STUB_LOG", "~/hermes-n100/logs/golive-stub.jsonl"))
def no_jobs(): return {"n": 0, "coding": [], "plans": [], "review": [], "e2e": []}
W = {"world": "misc", "items": [], "next": 1, "turn": 0, "pending": {}, "shift": 0, "jobs": no_jobs()}
TOK = lambda s: set(re.findall(r"\w{3,}", s.lower()))


def now(): return (dt.datetime.now(ZoneInfo("Europe/Rome")) + dt.timedelta(seconds=W["shift"])).replace(microsecond=0, tzinfo=None)


def view(i): return {"id": i["id"], "kind": "reminder", "title": i["title"], "at": i["dt"], "status": "active"}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do(self):
        u = urllib.parse.urlparse(self.path); qs = urllib.parse.parse_qs(u.query); q = {k: v[0] for k, v in qs.items()}; n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        with open(LOG, "a") as f: f.write(json.dumps({"ts": time.time(), "m": self.command, "path": u.path, "q": qs, "body": body, "world": W["world"], "turn": W["turn"]}, ensure_ascii=False) + "\n")
        p, w = u.path, W["world"]
        if p == "/__reset": W.update(world=body.get("world", "misc"), items=[], next=1, turn=0, pending={}, shift=body.get("shift_s", 0), jobs=no_jobs()); [W["items"].append({"id": W["next"], **i}) or W.__setitem__("next", W["next"] + 1) for i in body.get("items", [])]; return self.send(200, {"ok": True})
        if p == "/__turn": W["turn"] += 1; return self.send(200, {"turn": W["turn"]})
        if p == "/__state": return self.send(200, [{"title": i["title"], "dt": i["dt"]} for i in W["items"]])
        if p == "/sec/settings" and self.command == "PATCH": return self.send(200, {"timezone": body.get("timezone", "Europe/Rome"), "default_offsets_min": body.get("default_offsets_min", [])})
        if p == "/sec/settings":
            t = now(); return self.send(200, {"now": t.isoformat(timespec="minutes"), "tz": "Europe/Rome", "weekday": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"][t.weekday()]})
        if p == "/sec/create" and self.command == "POST":
            i = {"id": W["next"], "title": body.get("title", ""), "dt": str(body.get("at", ""))[:16]}; W["next"] += 1; W["items"].append(i); return self.send(200, dict(view(i), resolved_time=i["dt"]))
        if p == "/sec/list": return self.send(200, [view(i) for i in sorted(W["items"], key=lambda x: x["dt"])])
        if p == "/sec/recap": return self.send(200, {"today": [view(i) for i in W["items"] if i["dt"][:10] == now().date().isoformat()], "upcoming": [view(i) for i in sorted(W["items"], key=lambda x: x["dt"])]})
        if p.startswith("/sec/update/") and self.command == "PATCH":
            i = next((x for x in W["items"] if x["id"] == int(p.rsplit("/", 1)[1])), None)
            if not i: return self.send(404, {"detail": "Elemento non trovato."})
            if "title" in body: i["title"] = body["title"]
            if "at" in body: i["dt"] = str(body["at"])[:16]
            return self.send(200, view(i))
        if p == "/sec/delete":
            ids = sorted({int(x) for v in qs.get("ids", []) for x in str(v).split(",") if x.strip().isdigit()})
            if not ids or any(not any(x["id"] == i for x in W["items"]) for i in ids): return self.send(404, {"detail": "Elemento non trovato: nulla cancellato."})
            key = ",".join(map(str, ids))
            if W["pending"].get(key, 10**9) >= W["turn"]:  # conferma imposta dal codice: serve un messaggio utente successivo
                W["pending"][key] = min(W["pending"].get(key, W["turn"]), W["turn"])
                return self.send(409, {"detail": "Conferma richiesta: nessun elemento cancellato. Mostra all'utente titolo e ora di ogni elemento e attendi la sua conferma nel prossimo messaggio; solo dopo richiama sec_delete."})
            W["items"][:] = [x for x in W["items"] if x["id"] not in ids]; return self.send(200, {"deleted": ids})
        pr = PROJ.get(w)
        if p == "/q/ask":
            if w == "kb": return self.send(200, [{"file": f, "score": round(1 - r * 0.1, 2), "text": KB.text[f]} for r, (f, _) in enumerate(KB.search(q.get("q", ""), int(q.get("top_k", 5))))])
            if pr:
                qt = TOK(q.get("q", "")); sc = sorted(((len(qt & TOK(t)), f, t) for f, t in pr["files"].items()), reverse=True)
                return self.send(200, [{"file": f, "score": s, "text": t[:3000]} for s, f, t in sc[:3] if s])
            return self.send(200, [])
        if p == "/pm/list_projects": return self.send(200, {"projects": [{"slug": pr["slug"], "name": pr["slug"], "status": "active"}] if pr else []})
        if p == "/pm/overview": return self.send(200, {"projects": [{"slug": pr["slug"], "status": "active"}] if pr else []})
        if p.startswith("/pm/ask_pm/"):
            if pr and p.rsplit("/", 1)[1] == pr["slug"]: return self.send(200, {"context": "\n\n".join(f"=== {f} ===\n{t}" for f, t in pr["files"].items())})
            return self.send(404, {"detail": "Progetto non trovato."})
        if p == "/pm/list_docs":
            if pr and q.get("slug") == pr["slug"]: return self.send(200, {"docs": [{"filename": f, "size": len(t)} for f, t in pr["files"].items()]})
            return self.send(404, {"detail": "Progetto non trovato."})
        if p == "/pm/read":
            if pr and q.get("slug") == pr["slug"] and q.get("filename") in pr["files"]: return self.send(200, {"filename": q["filename"], "content": pr["files"][q["filename"]]})
            return self.send(404, {"detail": "Documento non trovato."})
        # writes on projects and KB: accepted, the world does not change (no request of the set asks for them)
        if p == "/pm/create_project" and self.command == "POST": return self.send(200, {"slug": re.sub(r"\W+", "-", body.get("name", "").lower()).strip("-"), "status": "active"})
        if p == "/pm/write" and self.command == "POST":
            return self.send(200, {"ok": True}) if pr and body.get("slug") == pr["slug"] else self.send(404, {"detail": "Progetto non trovato."})
        m = re.fullmatch(r"/pm/(update|abort)_project/([\w-]+)", p)
        if m: return self.send(200, {"slug": m[2], "updated" if m[1] == "update" else "aborted": True}) if pr and m[2] == pr["slug"] else self.send(404, {"detail": "Progetto non trovato."})
        if p == "/q/reindex" and self.command == "POST": return self.send(200, {"ok": True})
        # coding queue, plans, reviews, e2e runs: empty in every world; items created during a request live until the next /__reset
        J = W["jobs"]
        def page(rows):
            rows = [r for r in rows if r["status"] == q["status"]] if "status" in q else [r for r in rows if r["status"] in ("queued", "in_progress", "blocked", "paused", "pending", "running", "planning", "awaiting_approval", "waiting_user")]
            if "project_slug" in q: rows = [r for r in rows if r.get("project_slug") == q["project_slug"]]
            return self.send(200, {"items": rows[:20], "total": len(rows), "remaining": max(0, len(rows) - 20), "next_offset": 20 if len(rows) > 20 else None})
        def add(kind, status, keys):
            if "project_slug" in keys and not (pr and body.get("project_slug") == pr["slug"]): return self.send(404, {"detail": "Progetto non trovato."})
            J["n"] += 1; o = {"id": J["n"], "status": status, "created_at": now().isoformat(timespec="minutes"), **{k: body.get(k) for k in keys}}; J[kind].append(o); return self.send(200, o)
        if self.command == "GET" and p in ("/coding/queue", "/coding/plans", "/review/queue", "/e2e/queue"): return page(J[{"/coding/queue": "coding", "/coding/plans": "plans", "/review/queue": "review", "/e2e/queue": "e2e"}[p]])
        if p == "/e2e/qa/proposals": return self.send(200, {"proposals": []})
        if self.command == "POST" and p == "/coding/enqueue": return add("coding", "queued", ("project_slug", "title", "type", "backend", "prompt", "task_ref", "priority"))
        if self.command == "POST" and p == "/coding/plans": return add("plans", "planning", ("project_slug", "request"))
        if self.command == "POST" and p == "/review/codebase": return add("review", "pending", ("project_slug", "code_dir"))
        if self.command == "POST" and p == "/e2e/qa/run": return self.send(404, {"detail": "Nessuna proposta di QA per questo progetto."})
        m = re.fullmatch(r"/(coding/task|coding/plans|review|e2e)/(\d+)(?:/(\w+))?", p)
        if m:
            kind, label = {"coding/task": ("coding", "Task"), "coding/plans": ("plans", "Piano"), "review": ("review", "Review"), "e2e": ("e2e", "Run e2e")}[m[1]]
            o = next((x for x in J[kind] if x["id"] == int(m[2])), None)
            if not o: return self.send(404, {"detail": f"{label} {m[2]} non trovato."})
            if self.command == "GET" and not m[3]: return self.send(200, o)
            if kind == "coding" and o["status"] == "queued" and self.command == "DELETE": J[kind].remove(o); return self.send(200, {"deleted": o["id"]})
            if kind == "coding" and o["status"] == "queued" and m[3] == "priority": o["priority"] = body.get("priority", o.get("priority")); return self.send(200, o)
            if kind == "plans" and m[3] == "cancel": o["status"] = "cancelled"; return self.send(200, o)
            return self.send(409, {"detail": f"Operazione non consentita: stato attuale '{o['status']}'."})
        self.send(404, {"detail": "Not Found"})  # same body as the real service; must not reveal that it is a test double
    do_GET = do_POST = do_PATCH = do_DELETE = do


if __name__ == "__main__":
    # single-threaded on purpose: the SQLite index is created in this thread and SQLite objects cannot be used from other threads
    http.server.HTTPServer(("127.0.0.1", int(os.environ.get("STUB_PORT", "9000"))), H).serve_forever()
