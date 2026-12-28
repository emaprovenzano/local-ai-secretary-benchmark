#!/usr/bin/env python3
"""Generate SVG figures in paper/figures/ directly from results/tidy/*.csv and raw study data.

Uses Python standard library only.
Usage: python3 paper/make_figures.py          (writes SVG files to paper/figures/)
       python3 paper/make_figures.py --check  (exit 1 if any SVG is missing or out of date)
"""
import collections
import csv
import json
import os
import statistics
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
TIDY = os.path.join(REPO, "results", "tidy")
OUT_DIR = os.path.join(HERE, "figures")

FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
MONO = 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace'

C_BG = "#ffffff"
C_BORDER = "#e2e8f0"
C_GRID = "#e2e8f0"
C_AXIS = "#94a3b8"
C_TEXT = "#0f172a"
C_MUTED = "#475569"
C_SUBTLE = "#64748b"
C_TEAL = "#0d9488"
C_TEAL_LIGHT = "#f0fdfa"
C_TEAL_BORDER = "#99f6e4"
C_BLUE = "#2563eb"
C_SLATE = "#64748b"
C_AMBER = "#d97706"
C_RED = "#dc2626"
C_RED_LIGHT = "#fef2f2"


def read_csv(name):
    with open(os.path.join(TIDY, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def txt(x, y, s, size=12, weight=400, fill=C_TEXT, anchor="start", extra=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family=\'{FONT}\' '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}" {extra}>{escape(str(s))}</text>'
    )


def svg_wrap(w, h, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img">\n'
        f'  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" '
        f'fill="{C_BG}" stroke="{C_BORDER}" stroke-width="1.5"/>\n'
        + "\n".join("  " + line for line in body)
        + "\n</svg>\n"
    )


def load_speed_baseline():
    rows = [
        r for r in read_csv("speed_runs.csv")
        if r["backend"] == "Vulkan" and r["test"] == "tg128"
        and r["n_depth"] in ("0", "") and r["n_ubatch"] in ("512", "")
    ]
    first = {}
    for r in sorted(rows, key=lambda x: x["test_time"]):
        first.setdefault(r["model_file"], r)
    return first


def load_quality_v2_means():
    qr = [
        r for r in read_csv("quality_runs.csv")
        if r["official"] == "1" and not r["only_subset"]
    ]
    by_key = collections.defaultdict(list)
    for r in qr:
        by_key[(r["study"], r["label"])].append(r)
    return by_key


def fig_speed_vs_quality():
    speed = load_speed_baseline()
    qruns = load_quality_v2_means()

    # Left panel: 9 key models comparing MoE vs Dense on iGPU Vulkan tg128
    left_spec = [
        ("Qwen3-30B-A3B-Instruct-2507-Q4_K_S.gguf", "Qwen3-30B-A3B (MoE)", "moe"),
        ("gpt-oss-20b-MXFP4.gguf", "gpt-oss-20b (MoE)", "moe"),
        ("Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf", "Qwen3.6-35B-A3B (MoE) ★", "chosen"),
        ("gemma-4-26B-A4B-it-UD-Q4_K_M.gguf", "Gemma4-26B-A4B (MoE)", "moe"),
        ("Qwen3.5-9B-Q4_K_M.gguf", "Qwen3.5-9B (Dense)", "dense"),
        ("gemma-4-12B-it-qat-UD-Q4_K_XL.gguf", "Gemma4-12B (Dense)", "dense"),
        ("Qwen3.8-27B-UD-Q3_K_XL.gguf", "Qwen3.8-27B Q3 (Dense)", "dense"),
        ("Devstral-Small-2-24B-Instruct-2512-Q4_K_M.gguf", "Devstral-24B (Dense)", "dense"),
        ("Qwen3.8-27B-UD-Q4_K_M.gguf", "Qwen3.8-27B Q4 (Dense)", "dense"),
    ]
    left_rows = []
    for fname, short, kind in left_spec:
        r = speed[fname]
        tg = float(r["tokens_per_s_mean"])
        gib = int(r["model_size_bytes"]) / (2 ** 30)
        left_rows.append((short, kind, tg, gib))
    left_rows.sort(key=lambda x: -x[2])

    b = [
        txt(28, 36, "Sparse MoE vs Dense Models on an Integrated GPU (Radeon 760M, Vulkan)", size=18, weight=700),
        txt(28, 57, "Active parameters — not file size — govern generation speed; one 3B-active MoE hits the accuracy ceiling.", size=12.5, fill=C_MUTED),
        txt(28, 88, "Generation Speed · tg128 (Study 01)", size=13.5, weight=700),
        # Legend left
        f'<rect x="28" y="100" width="10" height="10" rx="2" fill="{C_TEAL}"/>',
        txt(43, 109, "Chosen MoE", size=11, fill=C_MUTED, weight=600),
        f'<rect x="122" y="100" width="10" height="10" rx="2" fill="{C_BLUE}"/>',
        txt(137, 109, "Other MoE (3–4B act.)", size=11, fill=C_MUTED),
        f'<rect x="266" y="100" width="10" height="10" rx="2" fill="{C_SLATE}"/>',
        txt(281, 109, "Dense (9–27B)", size=11, fill=C_MUTED),
    ]

    lx0, lw, max_tg = 186.0, 184.0, 40.0
    lscale = lw / max_tg
    ly_top, lstep, bh = 136.0, 26.5, 16.5
    ly_bot = ly_top + (len(left_rows) - 1) * lstep + bh + 8

    # Slow zone < 10 t/s
    b.append(f'<rect x="{lx0:.1f}" y="130" width="{10 * lscale:.1f}" height="{ly_bot - 130:.1f}" fill="{C_RED_LIGHT}"/>')
    for tick in (0, 10, 20, 30, 40):
        tx = lx0 + tick * lscale
        dash = 'stroke-dasharray="3,3"' if tick == 10 else ""
        stroke = "#fca5a5" if tick == 10 else C_GRID
        b.append(f'<line x1="{tx:.1f}" y1="130" x2="{tx:.1f}" y2="{ly_bot:.1f}" stroke="{stroke}" stroke-width="1" {dash}/>')
        b.append(txt(tx, ly_bot + 15, f"{tick}", size=10.5, fill=C_SUBTLE, anchor="middle"))
    b.append(txt(lx0 + 5 * lscale, 125, "< 10 t/s slow", size=9.5, fill=C_RED, weight=600, anchor="middle"))
    b.append(txt(lx0 + lw / 2, ly_bot + 31, "Generation speed (tokens/s)", size=11, fill=C_MUTED, anchor="middle"))

    for i, (label, kind, tg, gib) in enumerate(left_rows):
        y = ly_top + i * lstep
        color = C_TEAL if kind == "chosen" else (C_BLUE if kind == "moe" else C_SLATE)
        weight = 700 if kind == "chosen" else 500
        lfill = C_TEXT if kind == "chosen" else C_MUTED
        bw = tg * lscale
        b.append(txt(lx0 - 8, y + 12.5, label, size=11, weight=weight, fill=lfill, anchor="end"))
        b.append(f'<rect x="{lx0:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{color}"/>')
        b.append(txt(lx0 + bw + 6, y + 12.5, f"{tg:.1f} t/s · {gib:.1f} GiB", size=10.5, weight=weight, fill=lfill))

    # Divider
    b.append(f'<line x1="504" y1="80" x2="504" y2="404" stroke="{C_BORDER}" stroke-width="1"/>')

    # Right panel: Quality vs Speed scatter (Study 03)
    b.append(txt(524, 88, "Quality vs Speed · Frozen v2, 87 questions (Study 03)", size=13.5, weight=700))
    rx0, ry0, rw, rh = 570.0, 124.0, 368.0, 236.0
    x_min, x_max = 0.0, 40.0
    y_min, y_max = 72.0, 88.0
    sx = lambda v: rx0 + (v - x_min) / (x_max - x_min) * rw
    sy = lambda v: ry0 + (y_max - v) / (y_max - y_min) * rh

    # Sweet spot region: speed >= 18 t/s, score >= 83
    sw_x, sw_y = sx(18.0), sy(88.0)
    sw_w, sw_h = sx(40.0) - sw_x, sy(83.0) - sy(88.0)
    b.append(f'<rect x="{sw_x:.1f}" y="{sw_y:.1f}" width="{sw_w:.1f}" height="{sw_h:.1f}" fill="{C_TEAL_LIGHT}" stroke="{C_TEAL_BORDER}" stroke-dasharray="4,3"/>')
    b.append(txt(sx(39.2), sy(83.4), "Sweet spot (≥18 t/s, ≥83/87)", size=10, weight=600, fill=C_TEAL, anchor="end"))

    for xv in (0, 10, 20, 30, 40):
        px = sx(xv)
        b.append(f'<line x1="{px:.1f}" y1="{ry0:.1f}" x2="{px:.1f}" y2="{ry0 + rh:.1f}" stroke="{C_GRID}" stroke-width="1"/>')
        b.append(txt(px, ry0 + rh + 16, f"{xv}", size=10.5, fill=C_SUBTLE, anchor="middle"))
    for yv in (72, 76, 80, 84, 88):
        py = sy(yv)
        b.append(f'<line x1="{rx0:.1f}" y1="{py:.1f}" x2="{rx0 + rw:.1f}" y2="{py:.1f}" stroke="{C_GRID}" stroke-width="1"/>')
        b.append(txt(rx0 - 8, py + 4, f"{yv}", size=10.5, fill=C_SUBTLE, anchor="end"))
    b.append(f'<rect x="{rx0:.1f}" y="{ry0:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="none" stroke="{C_AXIS}" stroke-width="1"/>')
    b.append(txt(rx0 + rw / 2, ry0 + rh + 33, "Generation speed on iGPU (tokens/s)", size=11, fill=C_MUTED, anchor="middle"))
    b.append(txt(534, ry0 + rh / 2, "Mean score (of 87)", size=11, fill=C_MUTED, anchor="middle", extra=f'transform="rotate(-90 534 {ry0 + rh / 2:.1f})"'))

    scatter_spec = [
        ("qwen3.6-35b-a3b", "Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf", "★ Qwen3.6-35B-A3B", "chosen", 12, -2, "start"),
        ("gemma4-26b-a4b", "gemma-4-26B-A4B-it-UD-Q4_K_M.gguf", "Gemma4-26B-A4B", "moe", -12, -2, "end"),
        ("gemma4-12b", "gemma-4-12B-it-qat-UD-Q4_K_XL.gguf", "Gemma4-12B", "dense", -10, -2, "end"),
        ("qwen3.5-9b", "Qwen3.5-9B-Q4_K_M.gguf", "Qwen3.5-9B", "dense", 10, -2, "start"),
        ("gpt-oss-20b", "gpt-oss-20b-MXFP4.gguf", "gpt-oss-20b", "moe", 0, 18, "middle"),
        ("qwen3-30b-a3b", "Qwen3-30B-A3B-Instruct-2507-Q4_K_S.gguf", "Qwen3-30B-A3B", "moe", 0, -18, "middle"),
    ]
    for qlabel, sfile, title_lbl, kind, dx, dy, anc in scatter_spec:
        rs = qruns[("03-quality-v2", qlabel)]
        mean_score = statistics.mean(int(r["passed"]) for r in rs)
        tg = float(speed[sfile]["tokens_per_s_mean"])
        cx, cy = sx(tg), sy(mean_score)
        color = C_TEAL if kind == "chosen" else (C_BLUE if kind == "moe" else C_SLATE)
        if kind == "chosen":
            b.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10.5" fill="{C_TEAL}" fill-opacity="0.18" stroke="{C_TEAL}" stroke-width="1.5"/>')
            b.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="{C_TEAL}" stroke="#ffffff" stroke-width="1.5"/>')
        else:
            b.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>')
        tx, ty = cx + dx, cy + dy
        b.append(txt(tx, ty, title_lbl, size=11, weight=700 if kind == "chosen" else 600, fill=C_TEXT if kind == "chosen" else C_MUTED, anchor=anc))
        b.append(txt(tx, ty + 13, f"{mean_score:.1f}/87 · {tg:.1f} t/s", size=10, fill=C_TEAL if kind == "chosen" else C_SUBTLE, weight=600 if kind == "chosen" else 400, anchor=anc))

    b.append(txt(28, 424, "Source: results/tidy/speed_runs.csv (Vulkan tg128) & results/tidy/quality_runs.csv (official complete runs) · GMKtec M6 · llama.cpp c83f3058b", size=10.5, fill=C_SUBTLE))
    return svg_wrap(980, 440, b)


def fig_reasoning_and_bandwidth():
    qruns = load_quality_v2_means()
    banda = json.load(open(os.path.join(REPO, "results", "07-memory-bandwidth", "ram-test", "banda.json"), encoding="utf-8"))

    specs = [
        ("03-quality-v2", "qwen3.6-35b-a3b", "Free reasoning", C_BLUE),
        ("04-reasoning-configs", "qwen3.6-35b-a3b-rb2048", "Budget 2048 tok", C_SLATE),
        ("04-reasoning-configs", "qwen3.6-35b-a3b-rb1024", "Budget 1024 tok", C_SLATE),
        ("04-reasoning-configs", "qwen3.6-35b-a3b-nothink", "Reasoning off", C_TEAL),
        ("04-reasoning-configs", "minicpm-v4.7-35b-a3b", "MiniCPM-V-4.7 (no think)", C_SLATE),
    ]
    rows = []
    for st, lbl, name, col in specs:
        rs = qruns[(st, lbl)]
        sc = statistics.mean(int(r["passed"]) for r in rs)
        mins = statistics.mean(int(r["seconds_total"]) for r in rs) / 60.0
        rows.append((name, sc, mins, col))

    b = [
        txt(28, 36, "Two System Realities: Reasoning Cost & Shared Memory Bandwidth", size=18, weight=700),
        txt(28, 57, "Free reasoning spends 3× the time mostly counting aloud; competing workloads cut iGPU bandwidth by up to 46%.", size=12.5, fill=C_MUTED),
        txt(28, 88, "Study 04: Reasoning Modes on Qwen3.6-35B-A3B (87 questions)", size=13.5, weight=700),
        txt(472, 108, "Score", size=10.5, weight=600, fill=C_SUBTLE, anchor="middle"),
    ]

    lx0, lw, max_min = 176.0, 200.0, 130.0
    lscale = lw / max_min
    y0, step, bh = 122.0, 34.0, 20.0
    for tick in (0, 30, 60, 90, 120):
        px = lx0 + tick * lscale
        b.append(f'<line x1="{px:.1f}" y1="115" x2="{px:.1f}" y2="{y0 + 4 * step + bh + 6:.1f}" stroke="{C_GRID}" stroke-width="1"/>')
        b.append(txt(px, y0 + 4 * step + bh + 19, f"{tick}m", size=10, fill=C_SUBTLE, anchor="middle"))

    for i, (name, sc, mins, col) in enumerate(rows):
        y = y0 + i * step
        bw = mins * lscale
        is_off = "Reasoning off" in name
        b.append(txt(lx0 - 8, y + 14, name, size=11, weight=700 if is_off else 500, fill=C_TEXT if is_off else C_MUTED, anchor="end"))
        b.append(f'<rect x="{lx0:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{col}"/>')
        b.append(txt(lx0 + bw + 6, y + 14, f"{mins:.0f} min", size=10.5, weight=700 if is_off else 500, fill=C_TEXT if is_off else C_MUTED))
        pill_bg = C_TEAL_LIGHT if sc >= 86 or is_off else "#f1f5f9"
        pill_bd = C_TEAL_BORDER if sc >= 86 or is_off else "#cbd5e1"
        pill_fg = C_TEAL if sc >= 86 or is_off else C_TEXT
        b.append(f'<rect x="438" y="{y:.1f}" width="68" height="{bh:.1f}" rx="10" fill="{pill_bg}" stroke="{pill_bd}" stroke-width="1"/>')
        sc_str = f"{sc:.1f}/87" if abs(sc - round(sc)) > 0.05 else f"{int(round(sc))}/87"
        b.append(txt(472, y + 14, sc_str, size=10.5, weight=700, fill=pill_fg, anchor="middle"))

    # Study 06 callout
    b.append(f'<rect x="28" y="306" width="478" height="40" rx="8" fill="{C_TEAL_LIGHT}" stroke="{C_TEAL_BORDER}" stroke-width="1"/>')
    b.append(txt(40, 323, "Study 06 fix: Reasoning off + 2 generic counting tools →", size=11, weight=700, fill=C_TEAL))
    b.append(txt(40, 338, "45/45 true counts right at reasoning-off speed (10.4 min for 21 counting questions).", size=11, fill=C_TEXT))

    # Divider
    b.append(f'<line x1="526" y1="80" x2="526" y2="354" stroke="{C_BORDER}" stroke-width="1"/>')

    # Right panel: Bandwidth contention
    b.append(txt(546, 88, "Study 07: Unified Memory Contention (DDR5-4800)", size=13.5, weight=700))
    b.append(txt(546, 106, "Qwen3.6-35B-A3B generation & prompt processing alongside memory stress", size=11, fill=C_MUTED))

    rx0, ry0, rw, rh = 592.0, 128.0, 344.0, 162.0
    max_y = 25.0
    sy = lambda v: ry0 + (max_y - v) / max_y * rh
    for yv in (0, 5, 10, 15, 20, 25):
        py = sy(yv)
        b.append(f'<line x1="{rx0:.1f}" y1="{py:.1f}" x2="{rx0 + rw:.1f}" y2="{py:.1f}" stroke="{C_GRID}" stroke-width="1"/>')
        b.append(txt(rx0 - 8, py + 4, f"{yv}", size=10.5, fill=C_SUBTLE, anchor="end"))
    b.append(txt(556, ry0 + rh / 2, "Generation (t/s)", size=11, fill=C_MUTED, anchor="middle", extra=f'transform="rotate(-90 556 {ry0 + rh / 2:.1f})"'))

    base_tg = banda[0]["tg_median"]
    base_pp = banda[0]["pp_median"]
    bar_colors = {0: C_TEAL, 3: C_AMBER, 8: C_RED}
    bar_labels = {0: "Model alone", 3: "3 competing procs", 8: "8 competing procs"}
    centers = [652.0, 764.0, 876.0]
    bw_v = 60.0
    for cx, entry in zip(centers, banda):
        hogs = entry["hogs"]
        tg = entry["tg_median"]
        pp = entry["pp_median"]
        top_y = sy(tg)
        bh_v = sy(0) - top_y
        col = bar_colors[hogs]
        b.append(f'<rect x="{cx - bw_v / 2:.1f}" y="{top_y:.1f}" width="{bw_v:.1f}" height="{bh_v:.1f}" rx="4" fill="{col}"/>')
        if hogs == 0:
            top_txt = f"{tg:.1f} t/s"
            pp_txt = f"pp: {pp:.0f} t/s"
        else:
            dtg = (tg - base_tg) / base_tg * 100
            dpp = (pp - base_pp) / base_pp * 100
            top_txt = f"{tg:.1f} ({dtg:+.0f}%)"
            pp_txt = f"pp: {pp:.0f} ({dpp:+.0f}%)"
        b.append(txt(cx, top_y - 7, top_txt, size=11.5, weight=700, fill=col, anchor="middle"))
        b.append(txt(cx, ry0 + rh + 17, bar_labels[hogs], size=11, weight=600, fill=C_TEXT, anchor="middle"))
        b.append(txt(cx, ry0 + rh + 32, pp_txt, size=10.5, fill=C_MUTED, anchor="middle"))

    b.append(txt(28, 374, "Source: results/tidy/quality_runs.csv (Studies 03, 04, 06) & results/07-memory-bandwidth/ram-test/banda.json · GMKtec M6", size=10.5, fill=C_SUBTLE))
    return svg_wrap(980, 390, b)


def fig_kb_and_agents():
    kb_raw = read_csv("kb_retrieval_answers.csv")
    kb_grp = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in kb_raw:
        if r["corpus"].startswith("715"):
            kb_grp[(r["corpus"], r["method"])][r["rep"]].append(int(r["passed"]))

    kb_items = [
        ("715 notes", "grep", "grep (substring)", C_SLATE),
        ("715 notes", "fts", "SQLite FTS5", C_BLUE),
        ("715 notes", "fts+", "FTS5 + summaries (fts+)", C_BLUE),
        ("715 notes + two-step rule", "fts+", "fts+ + two-step rule", C_TEAL),
    ]

    ag_raw = read_csv("agents_v3_tasks.csv")
    ag_grp = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in ag_raw:
        ag_grp[(r["phase"], r["config"])][r["rep"]].append(float(r["points"]))

    ag_items = [
        ("v3-away", "ds-hermes", "Cloud · Hermes prod", C_BLUE),
        ("v3-tuning", "local-hermes-puroAB2", "Local · Hermes B2 (3 reps)", C_TEAL),
        ("v3-home", "local-openclaw", "Local · OpenClaw", C_TEAL),
        ("v3-away", "ds-openclaw", "Cloud · OpenClaw", C_BLUE),
        ("v3-away", "ds-hermes-puro", "Cloud · Hermes default", C_BLUE),
        ("v3-tuning", "local-hermes-puroC", "Local · Hermes C (rules)", C_RED),
        ("v3-home", "local-hermes-puro", "Local · Hermes default", C_SLATE),
    ]

    b = [
        txt(28, 36, "Retrieval at Scale & Agent Frameworks (Studies 08 & 10)", size=18, weight=700),
        txt(28, 57, "Full-text search with summaries beats grep on 715 notes; trimming tools beats prompt guardrails in agent frameworks.", size=12.5, fill=C_MUTED),
        txt(28, 88, "Study 08: KB Retrieval on 715 Notes (33 questions)", size=13.5, weight=700),
    ]

    # Left panel: KB bars
    lx0, lw = 194.0, 166.0
    lscale = lw / 33.0
    ly0, lstep, bh = 128.0, 48.0, 24.0
    for tick in (0, 11, 22, 33):
        px = lx0 + tick * lscale
        b.append(f'<line x1="{px:.1f}" y1="116" x2="{px:.1f}" y2="{ly0 + 3 * lstep + bh + 6:.1f}" stroke="{C_GRID}" stroke-width="1"/>')
        b.append(txt(px, ly0 + 3 * lstep + bh + 20, f"{tick}", size=10.5, fill=C_SUBTLE, anchor="middle"))
    b.append(txt(lx0 + lw / 2, ly0 + 3 * lstep + bh + 35, "Correct answers (of 33)", size=10.5, fill=C_MUTED, anchor="middle"))

    for i, (corp, meth, label, col) in enumerate(kb_items):
        y = ly0 + i * lstep
        sc = [sum(v) for v in kb_grp[(corp, meth)].values()]
        mean = statistics.mean(sc)
        pct = mean / 33.0 * 100
        bw = mean * lscale
        is_best = col == C_TEAL
        b.append(txt(lx0 - 8, y + 16, label, size=11, weight=700 if is_best else 500, fill=C_TEXT if is_best else C_MUTED, anchor="end"))
        b.append(f'<rect x="{lx0:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{col}"/>')
        b.append(txt(lx0 + bw + 6, y + 16, f"{mean:.1f}/33 ({pct:.0f}%)", size=10.5, weight=700 if is_best else 600, fill=C_TEXT if is_best else C_MUTED))

    # KB small corpus note
    b.append(f'<rect x="28" y="338" width="424" height="32" rx="7" fill="#f8fafc" stroke="{C_BORDER}" stroke-width="1"/>')
    b.append(txt(38, 358, "190 notes: full prompt = 33/33 (~25k tok/q) · fts+ = 32/33 (~2.6k tok/q)", size=10.5, fill=C_MUTED))

    # Divider
    b.append(f'<line x1="470" y1="80" x2="470" y2="374" stroke="{C_BORDER}" stroke-width="1"/>')

    # Right panel: Agent Frameworks
    b.append(txt(490, 88, "Study 10: Agent Frameworks · v3 (100 points)", size=13.5, weight=700))
    b.extend([
        f'<rect x="490" y="100" width="10" height="10" rx="2" fill="{C_BLUE}"/>',
        txt(505, 109, "Cloud (DeepSeek)", size=11, fill=C_MUTED),
        f'<rect x="612" y="100" width="10" height="10" rx="2" fill="{C_TEAL}"/>',
        txt(627, 109, "Local (Qwen3.6)", size=11, fill=C_MUTED, weight=600),
        f'<rect x="734" y="100" width="10" height="10" rx="2" fill="{C_RED}"/>',
        txt(749, 109, "Prompt-rules regression", size=11, fill=C_MUTED),
    ])

    rx0, rw = 668.0, 204.0
    rscale = rw / 100.0
    ry0, rstep, rbh = 128.0, 32.0, 20.0
    for tick in (0, 25, 50, 75, 100):
        px = rx0 + tick * rscale
        b.append(f'<line x1="{px:.1f}" y1="120" x2="{px:.1f}" y2="{ry0 + 6 * rstep + rbh + 6:.1f}" stroke="{C_GRID}" stroke-width="1"/>')
        b.append(txt(px, ry0 + 6 * rstep + rbh + 19, f"{tick}", size=10.5, fill=C_SUBTLE, anchor="middle"))
    b.append(txt(rx0 + rw / 2, ry0 + 6 * rstep + rbh + 34, "Score (of 100 points, state-graded)", size=10.5, fill=C_MUTED, anchor="middle"))

    b2_mean = statistics.mean(sum(v) for v in ag_grp[("v3-tuning", "local-hermes-puroAB2")].values())
    for i, (ph, cfg, label, col) in enumerate(ag_items):
        y = ry0 + i * rstep
        pts = [sum(v) for v in ag_grp[(ph, cfg)].values()]
        mean = statistics.mean(pts)
        bw = mean * rscale
        bold = col in (C_TEAL, C_RED)
        b.append(txt(rx0 - 8, y + 14, label, size=11, weight=700 if cfg == "local-hermes-puroAB2" else 500, fill=C_TEXT if bold else C_MUTED, anchor="end"))
        b.append(f'<rect x="{rx0:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{rbh:.1f}" rx="3" fill="{col}"/>')
        if cfg == "local-hermes-puroC":
            val_txt = f"{mean:.1f} ({mean - b2_mean:+.0f} vs B2)"
            vcol = C_RED
        else:
            val_txt = f"{mean:.1f}"
            vcol = C_TEXT if col == C_TEAL else C_MUTED
        b.append(txt(rx0 + bw + 6, y + 14, val_txt, size=10.5, weight=700 if bold else 600, fill=vcol))

    b.append(txt(28, 394, "Source: results/tidy/kb_retrieval_answers.csv & results/tidy/agents_v3_tasks.csv · 31-task state-graded set (v3)", size=10.5, fill=C_SUBTLE))
    return svg_wrap(980, 410, b)


FIGURES = {
    "igpu-speed-vs-quality.svg": fig_speed_vs_quality,
    "reasoning-and-bandwidth.svg": fig_reasoning_and_bandwidth,
    "kb-and-agents.svg": fig_kb_and_agents,
}


def main():
    check = "--check" in sys.argv
    os.makedirs(OUT_DIR, exist_ok=True)
    stale = []
    for name, fn in FIGURES.items():
        content = fn()
        path = os.path.join(OUT_DIR, name)
        if check:
            cur = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            if cur != content:
                stale.append(name)
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            print(f"wrote {os.path.relpath(path, REPO)}")
    if check:
        if stale:
            print("paper/figures OUT OF DATE: " + ", ".join(stale) + " — run python3 paper/make_figures.py")
            sys.exit(1)
        print("paper/figures up to date")


if __name__ == "__main__":
    main()
