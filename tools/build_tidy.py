#!/usr/bin/env python3
"""Build the tidy (one-row-per-observation) CSV tables in results/tidy/ from the raw result files, and check them against the originals.

Raw files are never modified.  Every tidy table is derived by this script only (do not edit tables by hand).
Usage: python3 tools/build_tidy.py [--agent-logs DIR]
  --agent-logs DIR   directory with the raw proxy logs of the agent runs (*.jsonl, not shipped in the repository because of their size);
                     without it, results/tidy/agent_requests.csv is left as it is.
Conventions: snake_case column names, units in the name, ISO-8601 dates, '.' decimal separator, missing value = empty cell, passed = 0/1."""
import ast, collections, csv, glob, json, os, re, statistics, sys, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RES = os.path.join(ROOT, "results"); OUT = os.path.join(RES, "tidy"); os.makedirs(OUT, exist_ok=True)
DOC = {}; problems = []


def write(name, cols, rows, desc):
    with open(os.path.join(OUT, name), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(cols); w.writerows(rows)
    DOC[name] = (desc, cols, len(rows)); print(f"{name}: {len(rows)} rows")


def jl(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
def rel(p): return os.path.relpath(p, RES)
def s(x): return "" if x is None else x
def r(x, n=3): return "" if x in (None, "") else round(x, n)


# ---- 1. quality (run_v2 family): studies 03, 04, 05, 06, 09
Q = ["study", "run", "label", "rep", "official", "uid", "scenario", "template", "kind", "skill", "passed", "finish_reason", "turns", "tool_calls", "seconds",
     "prompt_tokens", "completion_tokens", "prompt_tokens_per_s", "generation_tokens_per_s", "error"]
qa, qr = [], []
for d in ("03-quality-v2", "04-reasoning-configs", "05-long-context-64k", "06-counting-tools", "09-constrained-output"):
    for p in sorted(glob.glob(f"{RES}/{d}/**/*.jsonl", recursive=True)):
        mp = p[:-6] + ".meta.json"
        if not os.path.exists(mp): continue
        meta = json.load(open(mp)); rows = jl(p); study = rel(p).split("/")[0]; run = rel(p)[:-6]
        for x in rows:
            u, t = x.get("usage") or {}, x.get("timings") or {}
            qa.append([study, run, meta["label"], meta["rep"], int(bool(meta.get("official"))), x["uid"], x["scenario"], x["template"], x["kind"], x["skill"], int(x["ok"]), x.get("finish", ""),
                       x.get("turns", ""), len(x.get("calls") or []), r(x.get("seconds"), 1), s(u.get("prompt_tokens")), s(u.get("completion_tokens")), r(t.get("prompt_per_second"), 1), r(t.get("predicted_per_second"), 1), s(x.get("error"))])
        T, srv, hs = meta.get("totals", {}), meta.get("server", {}), meta.get("host", {})
        qr.append([study, run, meta["label"], meta["rep"], int(bool(meta.get("official"))), int(bool(meta.get("complete"))), ";".join(meta["only"]) if isinstance(meta.get("only"), list) else s(meta.get("only")),
                   meta.get("start", ""), meta.get("end", ""), T.get("n", ""), T.get("ok", ""), T.get("errors", ""), T.get("truncated", ""), T.get("seconds", ""), T.get("tok_in", ""), T.get("tok_out", ""),
                   srv.get("n_ctx", ""), (meta.get("llama_cpp") or {}).get("commit", ""), (meta.get("sha256") or {}).get("gguf", ""), meta.get("params_hash", ""), len(meta.get("regrades") or []),
                   hs.get("BIOS_UMA", ""), hs.get("BIOS_POWER", "")])
        if meta.get("complete") and not meta.get("only") and T.get("n") is not None:  # check against the original metadata
            got = (len(rows), sum(int(x["ok"]) for x in rows))
            if got != (T["n"], T["ok"]): problems.append(f"{run}: rows/passed {got} != meta totals {(T['n'], T['ok'])}")
write("quality_answers.csv", Q, qa, "One row per answered question of every run of the v2 harness (studies 03, 04, 05, 06, 09). `official` = run flagged official in its meta.json.")
write("quality_runs.csv", ["study", "run", "label", "rep", "official", "complete", "only_subset", "start", "end", "questions", "passed", "errors", "truncated", "seconds_total", "prompt_tokens_total", "completion_tokens_total",
                          "n_ctx", "llama_cpp_commit", "gguf_sha256", "params_hash", "regrade_count", "bios_uma", "bios_power"], qr,
      "One row per run (from `*.meta.json`). `only_subset` is non-empty for partial runs that re-asked selected questions.")
# cross-check with the original summary.csv of the quality-v2 study
want = {(x["label"], int(x["rep"])): (int(x["ok"]), int(x["n"])) for x in csv.DictReader(open(f"{RES}/03-quality-v2/summary.csv"))}
have = {(x[2], x[3]): (x[10], x[9]) for x in qr if x[0] == "03-quality-v2" and x[4] == 1 and x[5] == 1 and x[6] == ""}
for k, v in want.items():
    if k in have and have[k] != v: problems.append(f"03-quality-v2/summary.csv {k}: {v} != meta {have[k]}")
    if k not in have: problems.append(f"03-quality-v2/summary.csv {k}: no matching official run found")

# ---- 2. quality v1 (historic, before the dataset freeze)
v1 = []
for p in sorted(glob.glob(f"{RES}/02-quality-v1/*.jsonl")):
    for x in jl(p):
        v1.append([os.path.basename(p)[:-6], x["id"], x["kind"], x["skill"], x.get("rep", 0), int(x["ok"]), r(x.get("seconds"), 1), s(x.get("tok_in")), s(x.get("tok_out")), r(x.get("pp_tps"), 1), r(x.get("tg_tps"), 1), x.get("finish", ""), x.get("turns", ""), s(x.get("error"))])
write("quality_v1_answers.csv", ["model_run", "question_id", "kind", "skill", "rep", "passed", "seconds", "prompt_tokens", "completion_tokens", "prompt_tokens_per_s", "generation_tokens_per_s", "finish_reason", "turns", "error"], v1,
      "Historic first dataset (29 questions, before the freeze); kept for transparency, not used for the final comparison.")

# ---- 3. KB retrieval
TY = {"lookup": "lookup", "parafrasi": "paraphrase", "incidente": "incident", "decisione": "decision", "due-passaggi": "two-step", "assente": "absent"}
CO = {"s": "190 notes", "xl": "715 notes", "xl-regola": "715 notes + two-step rule", "prova": "pilot"}
kb = []
for p in sorted(glob.glob(f"{RES}/08-kb-retrieval/*.jsonl")):
    m = re.match(r"(.+)-(grep|fts|ftsp|full)-r(\d+)$", os.path.basename(p)[:-6])
    if not m: problems.append(f"unparsed kb file {p}"); continue
    for x in jl(p):
        kb.append([CO.get(m[1], m[1]), {"ftsp": "fts+"}.get(m[2], m[2]), int(m[3]), x["id"], TY.get(x["tipo"], x["tipo"]), int(x["ok"]), x["n_chiamate"], x["token_prompt_totali"], x["token_generati"], x["ctx_ultimo"], r(x["secondi"], 1), s(x["err"])])
write("kb_retrieval_answers.csv", ["corpus", "method", "rep", "question_id", "question_type", "passed", "tool_calls", "prompt_tokens_total", "completion_tokens", "last_context_tokens", "seconds", "error"], kb,
      "One row per question of the knowledge-base retrieval study (methods: grep, fts, fts+ = FTS5 with model-written summaries, full = whole KB in the prompt).")

# ---- 4. agents v3 tasks
ag = []
for p in sorted(glob.glob(f"{RES}/10-agents/v3-*/*/V*.json")):
    x = json.load(open(p)); ph, cfg = rel(p).split("/")[1:3]; m = re.match(r"(.+?)(?:-r(\d+))?$", cfg)
    ag.append([ph, m[1], int(m[2] or 0), x["id"], x["level"], x["points_max"], x["points"], int(bool(x["ok"])), r(x["seconds"], 1), int(bool(x["timeout"])), r(x.get("attesa_llama_s"), 1)])
write("agents_v3_tasks.csv", ["phase", "config", "rep", "task_id", "level", "points_max", "points", "passed", "seconds", "timeout", "llama_wait_seconds"], ag,
      "One row per task of the agent task set v3 (phases: v3-away = cloud reference, v3-home = local, v3-tuning = tuned configurations). `rep` 0 is the first run.")

# ---- 5. speed (llama-bench)
sp, probes = [], []
for x in csv.DictReader(open(f"{RES}/01-speed/all_results.csv")):
    if not x["avg_ts"]:  # llama-server probe (speculative-decoding test), not a llama-bench measurement
        t = ast.literal_eval(x["timings"]) if x["timings"] else {}
        probes.append([x["file"][:-5], t.get("prompt_n", ""), r(t.get("prompt_per_second"), 2), t.get("predicted_n", ""), r(t.get("predicted_per_second"), 2)]); continue
    npr, ng, dp = int(x["n_prompt"] or 0), int(x["n_gen"] or 0), int(x["n_depth"] or 0)
    test = (f"pp{npr}" if npr and not ng else f"tg{ng}" if ng and not npr else f"pp{npr}+tg{ng}") + (f"@d{dp}" if dp else "")
    sp.append([x["file"], os.path.basename(x["model_filename"]), x["model_type"], x["model_size"], x["model_n_params"], x["backends"], x["gpu_info"] or x["cpu_info"], x["flash_attn"], x["n_batch"], x["n_ubatch"], x["n_threads"],
               x["n_gpu_layers"], test, npr, ng, dp, r(float(x["avg_ts"]), 2) if x["avg_ts"] else "", r(float(x["stddev_ts"]), 2) if x["stddev_ts"] else "", x["test_time"], x["build_commit"]])
write("speed_runs.csv", ["run_file", "model_file", "model_type", "model_size_bytes", "model_parameters", "backend", "device", "flash_attn", "n_batch", "n_ubatch", "n_threads", "n_gpu_layers", "test", "n_prompt", "n_gen", "n_depth",
                         "tokens_per_s_mean", "tokens_per_s_stddev", "test_time", "llama_cpp_commit"], sp, "One row per llama-bench measurement (test = pp<N> prompt processing, tg<N> token generation, @d<N> = with N tokens of context already filled).")

write("speed_server_probes.csv", ["run", "prompt_tokens", "prompt_tokens_per_s", "generated_tokens", "generation_tokens_per_s"], probes,
      "One row per llama-server request of the speculative-decoding probes (`spec-test.sh`); these rows are not llama-bench measurements.")

# ---- 6. memory
mem = []
for p in sorted(glob.glob(f"{RES}/07-memory-bandwidth/memwatch-*.csv")):
    R = list(csv.DictReader(open(p)))
    if not R: continue
    col = lambda k: [float(x[k]) for x in R if x.get(k) not in (None, "")]
    mem.append([os.path.basename(p)[len("memwatch-"):-4], len(R), len(R) * 5] + [f(col(k)) for k in ("vram_mib", "gtt_mib", "llama_rss_mib", "ct_anon_mib") for f in (min, max)])
write("memory_runs.csv", ["run", "samples", "duration_s_approx", "vram_mib_min", "vram_mib_max", "gtt_mib_min", "gtt_mib_max", "llama_rss_mib_min", "llama_rss_mib_max", "container_anon_mib_min", "container_anon_mib_max"], mem,
      "Minimum and maximum of the memory samples (every 5 s) taken in parallel to each run: GPU VRAM, GTT (host RAM mapped by the GPU), llama-server RSS, container anonymous memory.")

# ---- 7. agent requests (proxy logs; optional)
if "--agent-logs" in sys.argv:
    d = sys.argv[sys.argv.index("--agent-logs") + 1]; rq = []
    for p in sorted(glob.glob(f"{d}/*.jsonl")):
        for x in jl(p):
            b = x.get("body") or {}
            if "messages" not in b: continue
            u, t = x.get("usage") or {}, x.get("timings") or {}; tc = (x.get("risposta") or {}).get("tool_calls") or []
            rq.append([x["run_id"], dt.datetime.fromtimestamp(x["ts"], dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), x.get("status", ""), s(u.get("prompt_tokens")), s((u.get("prompt_tokens_details") or {}).get("cached_tokens")),
                       s(u.get("completion_tokens")), r(t.get("prompt_ms"), 1), r(t.get("predicted_ms"), 1), r(x.get("ttft_s"), 3), r(x.get("durata_s"), 2), x.get("finish_reason", ""), len(b["messages"]), len(b.get("tools") or []),
                       ";".join(str((c.get("function") or c).get("name")) for c in tc)])
    write("agent_requests.csv", ["run_id", "timestamp_utc", "http_status", "prompt_tokens", "cached_prompt_tokens", "completion_tokens", "prompt_ms", "generation_ms", "time_to_first_token_s", "duration_s", "finish_reason",
                                 "messages_in_request", "tools_in_request", "tool_calls"], rq, "One row per model request recorded by the logging proxy during the agent runs (raw logs not shipped; see results/10-agents/README.md).")

if "agent_requests.csv" not in DOC and os.path.exists(os.path.join(OUT, "agent_requests.csv")):  # kept from an earlier build (raw logs not shipped)
    with open(os.path.join(OUT, "agent_requests.csv")) as fh: rd = csv.reader(fh); hdr = next(rd); n = sum(1 for _ in rd)
    DOC["agent_requests.csv"] = ("One row per model request recorded by the logging proxy during the agent runs (raw logs not shipped; see results/10-agents/README.md).", hdr, n)

# ---- data dictionary
with open(os.path.join(OUT, "README.md"), "w") as fh:
    fh.write("# Tidy tables (generated)\n\nGenerated by `tools/build_tidy.py` from the raw files in the sibling folders. **Do not edit by hand**; regenerate instead.\n"
             "Conventions: `snake_case` column names, units in the name, dates ISO-8601, `.` as decimal separator, empty cell = missing value, `passed` = 1 or 0.\n\n")
    for n, (desc, cols, nr) in sorted(DOC.items()): fh.write(f"## `{n}`  ({nr} rows)\n{desc}\n\nColumns: " + ", ".join(f"`{c}`" for c in cols) + "\n\n")
if problems:
    print("\nINCONSISTENCIES WITH THE ORIGINAL FILES:"); [print(" -", x) for x in problems]; sys.exit(1)
print("\nAll consistency checks passed.")
