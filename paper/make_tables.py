#!/usr/bin/env python3
"""Fill the tables of paper/paper.md from results/tidy/*.csv (the paper contains no hand-typed table numbers).

Each table lives between `<!-- table:NAME -->` and `<!-- /table -->` in paper.md and is replaced on every run.
Usage: python3 paper/make_tables.py            (rewrites paper/paper.md in place, prints the tables it filled)
       python3 paper/make_tables.py --check    (exit 1 if paper.md is not up to date)"""
import collections, csv, math, os, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE); TIDY = os.path.join(REPO, "results", "tidy")
rd = lambda n: list(csv.DictReader(open(os.path.join(TIDY, n))))


def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d * 100, (c + h) / d * 100)


def md(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


f1 = lambda x: f"{x:.1f}"
QR = rd("quality_runs.csv"); QA = rd("quality_answers.csv")
full = lambda r: r["official"] == "1" and not r["only_subset"]


def runs(study, label, n_questions=None):
    return sorted([r for r in QR if r["study"] == study and r["label"] == label and full(r)
                   and (n_questions is None or int(r["questions"]) == n_questions)], key=lambda r: int(r["rep"]))


def answers(run_ids):
    return [a for a in QA if a["run"] in run_ids]


def quality_row(study, label, n=None, name=None):
    rs = runs(study, label, n)
    if not rs: return None
    ans = answers({r["run"] for r in rs}); k = sum(int(a["passed"]) for a in ans); tot = len(ans)
    lo, hi = wilson(k, tot)
    by_uid = collections.defaultdict(list)
    for a in ans: by_uid[a["uid"]].append(int(a["passed"]))
    passk = sum(all(v) for v in by_uid.values()) if len(rs) > 1 else ""
    mins = statistics.mean(int(r["seconds_total"]) for r in rs) / 60
    return [name or label, len(rs), " / ".join(r["passed"] for r in rs), f1(statistics.mean(int(r["passed"]) for r in rs)),
            f"{rs[0]['questions']}", f"{k / tot * 100:.1f} ({lo:.1f}-{hi:.1f})", passk, f"{mins:.0f}", sum(int(r["truncated"]) for r in rs)]


QHEAD = ["Configuration", "Reps", "Score per rep", "Mean", "Questions", "% correct (Wilson 95%)", "pass^k", "Minutes per run", "Truncated (all reps)"]


def t_quality_v2():
    labels = sorted({r["label"] for r in QR if r["study"] == "03-quality-v2" and full(r)})
    rows = [quality_row("03-quality-v2", l) for l in labels]
    rows = sorted([r for r in rows if r], key=lambda r: -float(r[3]))
    return md(QHEAD, rows)


def t_reasoning():
    rows = [quality_row("03-quality-v2", "qwen3.6-35b-a3b", name="qwen3.6 free reasoning (study 03)")]
    for l, n in [("qwen3.6-35b-a3b-rb2048", "qwen3.6 budget 2048"), ("qwen3.6-35b-a3b-rb1024", "qwen3.6 budget 1024"),
                 ("qwen3.6-35b-a3b-nothink", "qwen3.6 reasoning off"), ("minicpm-v4.7-35b-a3b", "minicpm-v4.7 (no reasoning mode)")]:
        rows.append(quality_row("04-reasoning-configs", l, name=n))
    return md(QHEAD, [r for r in rows if r])


def t_addendum():
    labels = sorted({r["label"] for r in QR if r["study"] == "04-reasoning-configs" and "addendum" in r["run"] and full(r)})
    rows = []
    for l in labels:
        rs = [r for r in QR if r["label"] == l and "addendum" in r["run"] and full(r)]
        ids = {r["run"] for r in rs}; row = quality_row("04-reasoning-configs", l)
        if row: rows.append(row)
    return md(QHEAD, rows) if rows else "_No addendum run in the tidy tables yet._"


def t_kinds():
    fin = ["qwen3.6-35b-a3b", "gemma4-26b-a4b", "gemma4-12b", "gpt-oss-20b"]
    kinds = sorted({a["kind"] for a in QA if a["study"] == "03-quality-v2"})
    head = ["Question kind"] + fin; rows = []
    for k in kinds:
        row = [k]
        for l in fin:
            ids = {r["run"] for r in runs("03-quality-v2", l)}
            a = [int(x["passed"]) for x in QA if x["run"] in ids and x["kind"] == k]
            row.append(f"{sum(a)}/{len(a)}")
        rows.append(row)
    return md(head, rows)


def t_long_context():
    rows = []
    for l, n in [("qwen3.6-35b-a3b", "qwen3.6 free reasoning"), ("qwen3.6-35b-a3b-nothink", "qwen3.6 reasoning off"), ("minicpm-v4.7-35b-a3b", "minicpm-v4.7")]:
        r64 = runs("05-long-context-64k", l)
        if not r64: continue
        a64 = answers({r["run"] for r in r64}); uids = {a["uid"] for a in a64}
        st = "03-quality-v2" if l == "qwen3.6-35b-a3b" else "04-reasoning-configs"
        r12 = runs(st, l); a12 = [a for a in answers({r["run"] for r in r12}) if a["uid"] in uids]
        k12 = sum(int(a["passed"]) for a in a12)
        rows.append([n, f"{sum(int(a['passed']) for a in a64)}/{len(a64)}", f"{int(r64[0]['seconds_total']) / 60:.0f}",
                     f"{k12}/{len(a12)} ({len(r12)} reps)", f"{statistics.mean(int(r['seconds_total']) for r in r12) / 60:.0f} (all 87 questions)"])
    return md(["Configuration", "64k context: correct", "64k: minutes", "Same questions at 24k context", "24k: minutes per run"], rows)


def t_counting():
    rows = []
    for st_label, n in [("qwen3.6-35b-a3b-nothink-cnt", "round 1 (2 tools)"), ("qwen3.6-35b-a3b-nothink-cnt2", "round 2 (5 tools + prompt sentence)")]:
        for ctx in ("24576", "65536"):
            rs = [r for r in QR if r["study"] == "06-counting-tools" and r["label"] == st_label and r["n_ctx"] == ctx and full(r)]
            if not rs: continue
            k = sum(int(r["passed"]) for r in rs); t = sum(int(r["questions"]) for r in rs)
            rows.append([n, "24k (v2)" if ctx == "24576" else "64k (v2-64k)", len(rs), " / ".join(f"{r['passed']}/{r['questions']}" for r in rs),
                         f"{k}/{t}", f"{statistics.mean(int(r['seconds_total']) for r in rs) / 60:.1f}"])
    return md(["Tools", "Dataset", "Reps", "Per rep", "Total", "Minutes per run"], rows)


def t_speed():
    S = [r for r in rd("speed_runs.csv") if r["n_depth"] in ("0", "") and r["test"] in ("pp512", "tg128") and r["n_ubatch"] in ("512", "")]
    best = {}
    for r in sorted(S, key=lambda r: r["test_time"]):
        key = (r["model_file"], r["backend"], r["test"]); best.setdefault(key, r)  # first (baseline) measurement
    models = sorted({k[0] for k in best}, key=lambda m: -float(best.get((m, "Vulkan", "tg128"), {"tokens_per_s_mean": 0})["tokens_per_s_mean"]))
    g = lambda m, b, t: (f1(float(best[(m, b, t)]["tokens_per_s_mean"])) if (m, b, t) in best else "")
    size = lambda m: next(f"{int(r['model_size_bytes']) / 2**30:.1f}" for r in S if r["model_file"] == m)
    rows = [[m.replace(".gguf", ""), size(m), g(m, "Vulkan", "pp512"), g(m, "Vulkan", "tg128"), g(m, "CPU", "pp512"), g(m, "CPU", "tg128")] for m in models]
    return md(["Model file", "Size GiB", "iGPU pp512 t/s", "iGPU tg128 t/s", "CPU pp512 t/s", "CPU tg128 t/s"], rows)


def t_memory():
    M = rd("memory_runs.csv"); g = collections.defaultdict(list)
    for r in M:
        name = re.sub(r"-(r\d|resume)?-?\d{4}-\d{6}$", "", r["run"]); name = re.sub(r"-r\d$", "", name)
        g[name].append(r)
    rows = []
    for n, rs in sorted(g.items()):
        mx = lambda c: max(float(r[c]) for r in rs) / 1024
        rows.append([n, len(rs), f"{mx('vram_mib_max'):.1f}", f"{mx('gtt_mib_max'):.1f}", f"{mx('llama_rss_mib_max'):.1f}", f"{mx('container_anon_mib_max'):.1f}"])
    return md(["Run family", "Runs", "VRAM max GiB", "GTT max GiB", "llama-server RSS max GiB", "Container anon max GiB"], rows)


def t_kb():
    K = rd("kb_retrieval_answers.csv"); g = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in K:
        if r["corpus"] == "pilot": continue
        g[(r["corpus"], r["method"])][r["rep"]].append(r)
    rows = []
    for (c, m), reps in sorted(g.items()):
        sc = [sum(int(x["passed"]) for x in v) for v in reps.values()]; n = len(next(iter(reps.values())))
        secs = statistics.median(float(x["seconds"]) for v in reps.values() for x in v if x["seconds"])
        tok = statistics.median(float(x["prompt_tokens_total"]) for v in reps.values() for x in v if x["prompt_tokens_total"])
        rows.append([c, m, len(sc), " / ".join(str(s) for s in sc), f"{statistics.mean(sc):.1f}/{n}", f"{secs:.0f}", f"{tok:.0f}"])
    return md(["Corpus", "Method", "Reps", "Correct per rep", "Mean", "Median s per question", "Median prompt tokens per question"], rows)


def t_constrained():
    rows = []
    for r in sorted([r for r in QR if r["study"] == "09-constrained-output" and full(r)], key=lambda r: (r["label"], r["rep"])):
        a = answers({r["run"]}); uids = {x["uid"] for x in a}
        free = [x for x in answers({f["run"] for f in runs("04-reasoning-configs", "qwen3.6-35b-a3b-nothink")}) if x["uid"] in uids]
        tok = lambda xs: statistics.median(float(x["completion_tokens"]) for x in xs if x["completion_tokens"])
        rows.append(["JSON-schema constrained", r["rep"], f"{r['passed']}/{r['questions']}", f"{tok(a):.0f}"])
        rows.append(["free answer, same questions (study 04, reasoning off)", "0", f"{sum(int(x['passed']) for x in free)}/{len(free)}", f"{tok(free):.0f}"])
    return md(["Answer format (Qwen3.6, reasoning off)", "Rep", "Correct", "Median generated tokens"], rows)


def t_agents():
    A = rd("agents_v3_tasks.csv"); g = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in A: g[(r["phase"], r["config"])][r["rep"]].append(r)
    phase = {"v3-away": "cloud reference", "v3-home": "local model", "v3-tuning": "local, tuned"}
    rows = []
    for (p, c), reps in sorted(g.items()):
        pts = [sum(float(x["points"]) for x in v) for v in reps.values()]
        mins = statistics.mean(sum(float(x["seconds"] or 0) for x in v) for v in reps.values()) / 60
        rows.append([phase.get(p, p), c, len(pts), " / ".join(f"{x:g}" for x in pts), f"{statistics.mean(pts):.1f}", f"{mins:.0f}"])
    return md(["Phase", "Configuration", "Reps", "Points per rep (of 100)", "Mean", "Minutes per run"], rows)


TABLES = {"quality-v2": t_quality_v2, "kinds": t_kinds, "reasoning": t_reasoning, "addendum": t_addendum, "long-context": t_long_context,
          "counting": t_counting, "speed": t_speed, "memory": t_memory, "kb": t_kb, "constrained": t_constrained, "agents": t_agents}

if __name__ == "__main__":
    p = os.path.join(HERE, "paper.md"); src = open(p).read(); new = src
    for name, fn in TABLES.items():
        # the body may be empty and can never cross another marker (an earlier version swallowed text between tables)
        pat = re.compile(rf"(<!-- table:{re.escape(name)} -->\n)(?:(?!<!-- /?table).)*?(<!-- /table -->)", re.S)
        if pat.search(new): new = pat.sub(lambda m: m.group(1) + fn() + "\n" + m.group(2), new)
    n_open, n_close = new.count("<!-- table:"), new.count("<!-- /table -->")
    if n_open != len(TABLES) or n_close != len(TABLES):
        sys.exit(f"ERROR: paper.md has {n_open} table markers and {n_close} closing markers, expected {len(TABLES)} each")
    if "--check" in sys.argv:
        print("paper.md tables up to date" if new == src else "paper.md tables OUT OF DATE: run python3 paper/make_tables.py"); sys.exit(0 if new == src else 1)
    open(p, "w").write(new); print(f"tables filled: {', '.join(n for n in TABLES if f'<!-- table:{n} -->' in new)}")
