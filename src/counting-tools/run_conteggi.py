#!/usr/bin/env python3
"""Esperimento "conteggi nel codice" (vedi CONTEGGI.md): stesse domande di conteggio di v2 / v2-64k (L01 L03 L04 L07 L09 P05 P07),
stesso prompt, stesso grader, ma con due strumenti (file_grep, file_count_by) a disposizione del modello.

Riusa tutto run_v2.py (server gestito, controlli, meta, summary) senza modificarlo: sostituisce solo
(1) le domande (solo conteggi), (2) gli strumenti (conteggi_tools.py) anche per le domande non "tool",
(3) il voto, dato sull'ULTIMO messaggio del modello (non su quelli intermedi con le chiamate).

Uso: run_conteggi.py <label> [--rep N] [--dataset v2-64k] [--dry-run] [--only s1-L04,...] [--resume] [--no-server --url URL]
     (default: --models configs/models-conteggi.json, --results-dir results/v2-conteggi; per v2-64k --results-dir results/v2-conteggi-64k)
Il ctx viene da run_v2 (24576 per v2, 65536 per v2-64k): identico ai run di confronto senza strumenti."""
import os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_v2 as R
from conteggi_tools import TOOLS, conteggi_result

CNT = {"L01", "L03", "L04", "L07", "L09", "P05", "P07"}  # = question_types.json "conteggio"
TOOL_TURNS_CNT = 6  # turni massimi (run_v2 ne ha 4 per le domande tool)
RES_CHARS = 2000    # risultato dello strumento salvato nella riga (per l'audit)

_load, _build, _params, _make_row = R.load_dataset, R.build_payload, R.params_components, R.make_row


def load_dataset(v2dir=R.V2):
    qs, _ = _load(v2dir)
    return [q for q in qs if q["template"] in CNT], TOOLS


def build_payload(q, entry, rep, tools):
    p = _build(q, entry, rep, tools)
    p["tools"] = tools
    return p


def params_components(entry, rep, gsha, v2dir=R.V2):
    comp = _params(entry, rep, gsha, v2dir)
    comp.update({"conteggi_tools_sha256": R.sha_file(os.path.join(HERE, "conteggi_tools.py")),
                 "conteggi_runner_sha256": R.sha_file(os.path.abspath(__file__)),
                 "conteggi_tool_turns": TOOL_TURNS_CNT, "conteggi_templates": sorted(CNT)})
    return comp


def run_q(q, payload, url):
    """Come run_v2.run_q ma con gli strumenti dei conteggi, per ogni domanda."""
    p = dict(payload)
    p["messages"] = list(payload["messages"])
    allowed = set(q["context_files"])
    turns, calls, dt = [], [], 0.0
    for t in range(TOOL_TURNS_CNT):
        d, x = R.post(url, p)
        dt += x
        turns.append(d)
        m = d["choices"][0]["message"]
        tcs = m.get("tool_calls") or []
        n0 = len(calls)
        for tc in tcs:
            a = tc["function"].get("arguments")
            try:
                args = a if isinstance(a, dict) else json.loads(a or "{}")
            except Exception:
                args = {"_invalid_json": a}
            calls.append({"name": tc["function"]["name"], "arguments": args, "turn": t})
        if not tcs:
            break
        p["messages"].append({"role": "assistant", "content": m.get("content") or "", "tool_calls": tcs})
        for i, tc in enumerate(tcs):
            res = conteggi_result(tc["function"]["name"], calls[n0 + i]["arguments"], q["_sc"], allowed)
            txt = json.dumps(res, ensure_ascii=False)
            calls[n0 + i]["result"] = txt[:RES_CHARS]
            p["messages"].append({"role": "tool", "tool_call_id": tc.get("id") or f"call_{t}_{i}", "content": txt})
    return turns, calls, dt


def make_row(q, rep, phash, turns, calls, dt, err=""):
    row = _make_row(q, rep, phash, turns, calls, dt, err)
    if err:
        return row
    final = R.strip_think(turns[-1]["choices"][0]["message"].get("content"))
    ok, det = R.grade(q, answer=final, calls=[], finish=row["finish"])
    row.update({"ok": int(ok), "detail": det, "answer_all_turns": row["answer"], "answer": final,
                "n_tool_calls": len(calls), "tool_turns": len(turns) - 1})
    return row


R.load_dataset, R.build_payload, R.params_components, R.run_q, R.make_row = load_dataset, build_payload, params_components, run_q, make_row


def main(argv):
    args = list(argv)
    if "--models" not in args:
        args += ["--models", os.path.join(R.D, "configs", "models-conteggi.json")]
    if "--results-dir" not in args:
        args += ["--results-dir", os.path.join(R.D, "results", "v2-conteggi" + ("-64k" if "v2-64k" in args else ""))]
    return R.main(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
