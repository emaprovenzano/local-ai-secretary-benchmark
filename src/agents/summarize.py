#!/usr/bin/env python3
"""Riassume i run dello scenario da 6 turni dai log del proxy (logs/<run>-r<k>.jsonl) e dai turni del driver (results/<run>/turns-r<k>.json).
Uso: summarize.py run1 run2 run3 [oc ...]   -> results/<run>/summary.json + tabella a schermo.
Chiamata "principale" = richiesta con tools[] o system prompt > 3000 caratteri; le altre sono "ausiliarie" (es. titolo della sessione).
I token in cache sono prompt_cache_hit_tokens (DeepSeek) o prompt_tokens_details.cached_tokens (OpenAI/llama.cpp)."""
import glob, hashlib, json, os, re, statistics, sys

HB = os.path.expanduser("~/hermes-bench")


def sys_text(body):
    out = []
    for m in body.get("messages") or []:
        if m.get("role") in ("system", "developer"):
            c = m.get("content")
            out.append(c if isinstance(c, str) else json.dumps(c, ensure_ascii=False))
    return "\n".join(out)


def cached(u):
    if not u:
        return 0
    return u.get("prompt_cache_hit_tokens", (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)) or 0


def one_rep(run, k):
    reqs = [json.loads(l) for l in open(os.path.join(HB, "logs", f"{run}-r{k}.jsonl")) if '"POST"' in l]
    T = json.load(open(os.path.join(HB, "results", run, f"turns-r{k}.json")))
    rows, prefixes, first = [], [], None
    for t in T["turns"]:
        mine = [r for r in reqs if t["t_start"] <= r["ts"] <= t["t_end"]]
        main = [r for r in mine if (r.get("body") or {}).get("tools") or len(sys_text(r.get("body") or {})) > 3000]
        aux = [r for r in mine if r not in main]
        for r in main:
            b = r["body"]
            prefixes.append(hashlib.sha256((sys_text(b) + json.dumps(b.get("tools") or [], sort_keys=True)).encode()).hexdigest()[:12])
            if first is None:
                first = r
        u = [r.get("usage") or {} for r in mine]
        rows.append({"turno": t["turno"], "msg": t["msg"], "secondi": t["secondi"], "chiamate_principali": len(main), "chiamate_ausiliarie": len(aux),
                     "prompt_tokens": sum(x.get("prompt_tokens", 0) for x in u), "completion_tokens": sum(x.get("completion_tokens", 0) for x in u),
                     "cached_tokens": sum(cached(x) for x in u), "risposta": t["risposta"][:300],
                     "tool_chiamati": [c["name"] for r in main for c in ((r.get("risposta") or {}).get("tool_calls") or [])]})
    b = first["body"]
    s = sys_text(b)
    tools = sorted(x["function"]["name"] for x in b.get("tools") or [])
    tj = len(json.dumps(b.get("tools") or [], ensure_ascii=False))
    p1 = first["usage"]["prompt_tokens"]
    blk = re.search(r"<available_skills>(.*?)</available_skills>", s, re.S)
    later = rows[1:]
    hit = sum(r["cached_tokens"] for r in later)
    tot = sum(r["prompt_tokens"] for r in later)
    return {"run_id": f"{run}-r{k}", "prima_chiamata_prompt_tokens": p1, "tool_n": len(tools), "tool_nomi": tools, "tool_json_car": tj,
            "system_car": len(s), "skill_nell_indice": len(re.findall(r"^\s{4}- [\w.-]+:", blk.group(1), re.M)) if blk else 0,
            "stima_token_system": round(p1 * len(s) / (len(s) + tj)), "stima_token_tools": round(p1 * tj / (len(s) + tj)),
            "sezioni_system": [l.strip()[:60] for l in s.splitlines() if re.match(r"\s*(#{1,3} |<[a-z_]+>$)", l)],
            "turni": rows, "cache_hit_turni_2_6": round(hit / tot, 3) if tot else None,
            "totale_prompt": sum(r["prompt_tokens"] for r in rows), "totale_completion": sum(r["completion_tokens"] for r in rows),
            "totale_cached": sum(r["cached_tokens"] for r in rows), "chiamate_api": sum(r["chiamate_principali"] + r["chiamate_ausiliarie"] for r in rows),
            "prefissi_distinti": len(set(prefixes)), "chiamate_principali": len(prefixes),
            "secondi_totali": round(sum(r["secondi"] for r in rows), 1)}


def med(xs):
    xs = [x for x in xs if x is not None]
    return {"mediana": statistics.median(xs), "min": min(xs), "max": max(xs)} if xs else None


def main(runs):
    keys = ["prima_chiamata_prompt_tokens", "tool_n", "tool_json_car", "system_car", "skill_nell_indice", "stima_token_system", "stima_token_tools",
            "cache_hit_turni_2_6", "totale_prompt", "totale_completion", "totale_cached", "chiamate_api", "prefissi_distinti", "secondi_totali"]
    table = {}
    for run in runs:
        reps = sorted(int(re.search(r"-r(\d+)\.jsonl$", p).group(1)) for p in glob.glob(os.path.join(HB, "logs", f"{run}-r[1-9]*.jsonl")))
        R = [one_rep(run, k) for k in reps]
        S = {"run": run, "ripetizioni": len(R), **{k: med([r[k] for r in R]) for k in keys},
             "tool_nomi": R[0]["tool_nomi"], "tool_uguali_tra_ripetizioni": all(r["tool_nomi"] == R[0]["tool_nomi"] for r in R),
             "sezioni_system": R[0]["sezioni_system"],
             "per_turno_mediana": [{"turno": n + 1, **{k: statistics.median(r["turni"][n][k] for r in R) for k in
                                   ("prompt_tokens", "completion_tokens", "cached_tokens", "secondi", "chiamate_principali", "chiamate_ausiliarie")}}
                                   for n in range(6)],
             "ripetizioni_dettaglio": R}
        json.dump(S, open(os.path.join(HB, "results", run, "summary.json"), "w"), ensure_ascii=False, indent=1)
        table[run] = S
    print("| metrica | " + " | ".join(runs) + " |\n|---|" + "---|" * len(runs))
    for k in keys:
        cells = []
        for run in runs:
            v = table[run][k]
            cells.append("–" if v is None else f"{v['mediana']}" + ("" if v["min"] == v["max"] else f" ({v['min']}-{v['max']})"))
        print(f"| {k} | " + " | ".join(cells) + " |")
    for run in runs:
        print(f"\n{run}: {table[run]['tool_n']['mediana']} tool -> {', '.join(table[run]['tool_nomi'])}")
        print("  per turno (mediana prompt/completion/cache/s/chiamate):",
              [(t["turno"], t["prompt_tokens"], t["completion_tokens"], t["cached_tokens"], t["secondi"], t["chiamate_principali"] + t["chiamate_ausiliarie"])
               for t in table[run]["per_turno_mediana"]])


if __name__ == "__main__":
    main(sys.argv[1:])
