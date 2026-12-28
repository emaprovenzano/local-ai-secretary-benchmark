#!/usr/bin/env python3
"""Proxy OpenAI-compatibile che registra ogni richiesta (solo libreria standard).
Uso: BACKEND_URL=https://api.deepseek.com [KEY_FILE=~/.secrets/deepseek.key] [LOG_DIR=...] [INJECT='{"chat_template_kwargs":{"enable_thinking":false}}'] proxy.py [porta=8089]
Il client punta a http://127.0.0.1:8089/<run_id>/v1 : <run_id> finisce nel log e viene tolto prima di inoltrare
(BACKEND_URL + /v1/...). La chiave si legge da KEY_FILE (o DEEPSEEK_API_KEY) e si aggiunge qui: il client usa una chiave finta,
l'header Authorization in arrivo viene scartato e non compare mai nei log.
Per ogni richiesta, una riga in LOG_DIR/<run_id>.jsonl: ts, run_id, path, body della richiesta, status, usage, TTFT, durata,
risposta (testo, ragionamento, tool_calls, finish_reason), stream, include_usage_aggiunto, campi_iniettati.
INJECT: JSON aggiunto a ogni POST (es. no-think per llama-server, uguale per tutti gli agenti); nel log c'è il body come arriva dal client."""
import http.client, http.server, json, os, ssl, sys, threading, time, urllib.parse

BACKEND = urllib.parse.urlparse(os.environ["BACKEND_URL"].rstrip("/"))
LOG_DIR = os.path.expanduser(os.environ.get("LOG_DIR", "~/hermes-bench/logs"))
KEY_FILE = os.path.expanduser(os.environ.get("KEY_FILE", ""))
KEY = (open(KEY_FILE).read().strip() if KEY_FILE else os.environ.get("DEEPSEEK_API_KEY", "")).strip()
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8089
INJECT = json.loads(os.environ.get("INJECT") or "{}")
TIMEOUT = 1800
lock = threading.Lock()
os.makedirs(LOG_DIR, exist_ok=True)


def log(run_id, rec):
    with lock, open(os.path.join(LOG_DIR, f"{run_id}.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def conn():
    if BACKEND.scheme == "https":
        return http.client.HTTPSConnection(BACKEND.hostname, BACKEND.port or 443, timeout=TIMEOUT, context=ssl.create_default_context())
    return http.client.HTTPConnection(BACKEND.hostname, BACKEND.port or 80, timeout=TIMEOUT)


def merge_delta(acc, delta):
    """Ricompone testo, ragionamento e tool_calls dai chunk SSE."""
    for k in ("content", "reasoning_content", "reasoning"):
        if delta.get(k):
            acc[k] = acc.get(k, "") + delta[k]
    for tc in delta.get("tool_calls") or []:
        i = tc.get("index", 0)
        calls = acc.setdefault("tool_calls", [])
        while len(calls) <= i:
            calls.append({"id": None, "name": "", "arguments": ""})
        if tc.get("id"):
            calls[i]["id"] = tc["id"]
        fn = tc.get("function") or {}
        calls[i]["name"] += fn.get("name") or ""
        calls[i]["arguments"] += fn.get("arguments") or ""


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def split(self):
        parts = self.path.lstrip("/").split("/", 1)
        if len(parts) == 2 and parts[1].startswith("v1"):
            return parts[0], "/" + parts[1]
        return "norun", self.path

    def headers_out(self, extra):
        h = {"Content-Type": "application/json", "Accept": self.headers.get("Accept", "*/*")}
        if KEY:
            h["Authorization"] = f"Bearer {KEY}"
        h.update(extra)
        return h

    def do_GET(self):
        run_id, path = self.split()
        c = conn()
        c.request("GET", BACKEND.path + path, headers=self.headers_out({}))
        r = c.getresponse()
        data = r.read()
        self.send_response(r.status)
        self.send_header("Content-Type", r.getheader("Content-Type", "application/json"))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        log(run_id, {"ts": time.time(), "run_id": run_id, "method": "GET", "path": path, "status": r.status})

    def do_POST(self):
        run_id, path = self.split()
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        t0 = time.time()
        rec = {"ts": t0, "run_id": run_id, "method": "POST", "path": path}
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        added = False
        if isinstance(body, dict) and body.get("stream"):
            so = body.setdefault("stream_options", {})
            if not so.get("include_usage"):
                so["include_usage"], added = True, True
            raw = json.dumps(body).encode()
        rec.update({"body": body, "stream": bool(isinstance(body, dict) and body.get("stream")), "include_usage_aggiunto": added})
        if INJECT and isinstance(body, dict):
            raw = json.dumps({**body, **INJECT}).encode()
            rec["campi_iniettati"] = sorted(INJECT)
        c = conn()
        try:
            c.request("POST", BACKEND.path + path, body=raw, headers=self.headers_out({"Content-Length": str(len(raw))}))
            r = c.getresponse()
        except Exception as e:
            rec.update({"status": None, "error": repr(e), "durata_s": time.time() - t0})
            log(run_id, rec)
            self.send_error(502, "backend non raggiungibile")
            return
        rec["status"] = r.status
        ctype = r.getheader("Content-Type", "")
        if "text/event-stream" in ctype:
            self.send_response(r.status)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            acc, usage, finish, ttft, buf = {}, None, None, None, b""
            while True:
                chunk = r.read1(65536)
                if not chunk:
                    break
                self.wfile.write(f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n")
                self.wfile.flush()
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line.startswith(b"data:"):
                        continue
                    data = line[5:].strip()
                    if data == b"[DONE]":
                        continue
                    try:
                        ev = json.loads(data)
                    except ValueError:
                        continue
                    if ev.get("usage"):
                        usage = ev["usage"]
                    for ch in ev.get("choices") or []:
                        d = ch.get("delta") or {}
                        if ttft is None and (d.get("content") or d.get("reasoning_content") or d.get("reasoning") or d.get("tool_calls")):
                            ttft = time.time() - t0
                        merge_delta(acc, d)
                        finish = ch.get("finish_reason") or finish
                    if ev.get("timings"):
                        rec["timings"] = ev["timings"]  # llama.cpp
            self.wfile.write(b"0\r\n\r\n")
            rec.update({"usage": usage, "ttft_s": ttft, "risposta": acc, "finish_reason": finish})
        else:
            data = r.read()
            self.send_response(r.status)
            self.send_header("Content-Type", ctype or "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            try:
                j = json.loads(data)
                msg = (j.get("choices") or [{}])[0].get("message") or {}
                rec.update({"usage": j.get("usage"), "timings": j.get("timings"), "finish_reason": (j.get("choices") or [{}])[0].get("finish_reason"),
                            "risposta": {k: msg.get(k) for k in ("content", "reasoning_content", "tool_calls") if msg.get(k)}})
            except ValueError:
                rec["risposta_raw"] = data[:2000].decode("utf-8", "replace")
            rec["ttft_s"] = None  # non in streaming: solo durata
        rec["durata_s"] = time.time() - t0
        log(run_id, rec)


if __name__ == "__main__":
    print(f"proxy :{PORT} -> {BACKEND.geturl()}  log in {LOG_DIR}  chiave {'presente' if KEY else 'assente'}  inject {INJECT or '-'}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
