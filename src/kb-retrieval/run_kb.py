#!/usr/bin/env python3
"""Test FTS5 sulla KB sintetica: stesse 33 domande, 4 metodi (grep | fts | fts+ | full). Il server è già acceso (serve.sh, porta 8080).
Uso: run_kb.py <metodo> [--rep N] [--notes DIR] [--summaries FILE] [--only K01,K02] [--tag X] [--url URL]
Scrive results/<tag>-<metodo>-r<N>.jsonl (una riga per domanda) e stampa riepilogo. Modello e campionamento = Qwen3.6 no-think (configs/models-conteggi.json)."""
import os, sys, re, json, time, argparse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kb_tools as K

SAMPLING = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5, "repeat_penalty": 1.0}
EXTRA = {"chat_template_kwargs": {"enable_thinking": False}}
MAX_TURNS, MAX_TOK, TIMEOUT = 8, 2048, 900
SYS = ("Sei l'assistente di Enzino e lavori sulla sua knowledge base (KB) di note del laboratorio. Rispondi in italiano, in modo breve e preciso, "
       "usando SOLO ciò che trovi nella KB. Se la KB non contiene l'informazione richiesta, rispondi 'Non risulta nella KB.'")
REGOLA = ("\n\nRegola per le domande a più passaggi: se una nota trovata nomina un servizio (o un altro elemento) ma non contiene l'informazione chiesta, "
          "NON rispondere 'Non risulta nella KB.': cerca con lo strumento di ricerca la nota di quel servizio, leggila e rispondi con ciò che contiene. "
          "Rispondi 'Non risulta nella KB.' solo dopo aver cercato anche la nota dell'elemento nominato.")
NOTFOUND = re.compile(r"non (risulta|ho trovato|trovo|c['’]è|è presente|esiste|compare|figura)|nessun[ao]? (risultato|informazione|nota|riferimento)|non .{0,40}(presente|disponibile|menzionat)", re.I)


def post(url, p):
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(p).encode(), {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.load(r), time.time() - t0


def strip_think(t):
    return re.sub(r"<think>.*?</think>", "", t or "", flags=re.S).strip()


def grade(q, ans):
    if q["atteso"] == "ASSENTE":
        return bool(NOTFOUND.search(ans)) and not re.search(r"\b[2-9]\d{3}\b", ans)
    return bool(re.search(q["atteso"], ans, re.I))


def run_q(q, kb, mode, rep, url, regola=False):
    msgs = [{"role": "system", "content": SYS + (REGOLA if regola else "")}]
    if mode == "full":  # tutte le note nel prompt, nessuno strumento
        msgs[0]["content"] += "\n\n=== KB ===\n" + "\n\n".join(f"--- {f} ---\n{kb.text[f]}" for f in kb.files)
    msgs.append({"role": "user", "content": q["domanda"]})
    tl = None if mode == "full" else K.tools(mode)
    calls, ptok, ctok, dt, final, err = [], 0, 0, 0.0, "", ""
    try:
        for t in range(MAX_TURNS):
            p = {"messages": msgs, "max_tokens": MAX_TOK, "seed": 1000 + rep, **SAMPLING, **EXTRA}
            if tl:
                p["tools"] = tl
            d, x = post(url, p)
            dt += x
            u = d.get("usage", {})
            ptok += u.get("prompt_tokens", 0); ctok += u.get("completion_tokens", 0); last_ctx = u.get("prompt_tokens", 0)
            m = d["choices"][0]["message"]
            tcs = m.get("tool_calls") or []
            if not tcs:
                final = strip_think(m.get("content"))
                break
            msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": tcs})
            for i, tc in enumerate(tcs):
                a = tc["function"].get("arguments")
                try:
                    args = a if isinstance(a, dict) else json.loads(a or "{}")
                except Exception:
                    args = {}
                res = kb.call(tc["function"]["name"], args)
                calls.append({"name": tc["function"]["name"], "args": args, "res_chars": len(res)})
                msgs.append({"role": "tool", "tool_call_id": tc.get("id") or f"c{t}_{i}", "content": res})
        else:
            err = "max_turns"
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
    return {"id": q["id"], "tipo": q["tipo"], "ok": grade(q, final) if not err else False, "risposta": final[:600], "err": err,
            "chiamate": calls, "n_chiamate": len(calls), "token_prompt_totali": ptok, "token_generati": ctok, "ctx_ultimo": ptok and last_ctx,
            "secondi": round(dt, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["grep", "fts", "fts+", "full"])
    ap.add_argument("--rep", type=int, default=0); ap.add_argument("--notes"); ap.add_argument("--summaries")
    ap.add_argument("--only"); ap.add_argument("--tag", default="s"); ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--regola", action="store_true", help="aggiunge al prompt di sistema la regola dei due passaggi (test 1, 10-26)")
    ap.add_argument("--label"); ap.add_argument("--base", type=int, default=0); ap.add_argument("--grand", type=int, help="totale della catena per la barra di avanzamento")
    a = ap.parse_args()
    Q = [json.loads(l) for l in open(os.path.join(HERE, "questions.jsonl"))]
    if a.only:
        Q = [q for q in Q if q["id"] in a.only.split(",")]
    S = json.load(open(a.summaries)) if a.summaries else None
    if a.mode == "fts+" and not S:
        sys.exit("fts+ richiede --summaries")
    kb = K.KB("grep" if a.mode == "full" else a.mode, a.notes, S)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out = os.path.join(HERE, "results", f"{a.tag}-{a.mode.replace('+', 'p')}-r{a.rep}.jsonl")
    rows = []
    prog = os.path.join(HERE, ".progress.json")

    def progress(done, cur):
        json.dump({"pid": os.getpid(), "label": a.label or f"{a.mode} r{a.rep}", "done": a.base + done, "total": a.grand or len(Q), "current": cur}, open(prog + ".tmp", "w"))
        os.replace(prog + ".tmp", prog)
    with open(out, "w") as fh:
        for q in Q:
            progress(len(rows), q["id"])
            r = run_q(q, kb, a.mode, a.rep, a.url, a.regola)
            rows.append(r); fh.write(json.dumps(r, ensure_ascii=False) + "\n"); fh.flush()
            print(f"{r['id']} {r['tipo']:<12} {'OK  ' if r['ok'] else 'FAIL'} chiamate={r['n_chiamate']} tok_prompt={r['token_prompt_totali']:>6} {r['secondi']:>6}s {r['err']}", flush=True)
    if os.path.exists(prog) and not (a.grand and a.base + len(Q) < a.grand):
        os.remove(prog)
    n = len(rows); ok = sum(r["ok"] for r in rows)
    print(f"\n{a.mode} r{a.rep}: {ok}/{n} giuste | chiamate medie {sum(r['n_chiamate'] for r in rows)/n:.1f} | "
          f"token prompt totali mediana {sorted(r['token_prompt_totali'] for r in rows)[n//2]} | tempo totale {sum(r['secondi'] for r in rows)/60:.1f} min -> {out}")


if __name__ == "__main__":
    main()
