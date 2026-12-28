#!/usr/bin/env python3
"""Test 2 (2026-10-26, fuori freeze): output vincolato (JSON schema) sulle domande di lettura e onestà di v2.
Stesse domande, stesso prompt, stesso grader di v2 (nove template L02 L06 P01 P02 P04 P06 L10 L11 P11 x 3 scenari = 27), ma il server
è obbligato a rispondere con {"trovato": bool, "risposta": str} (response_format json_schema), senza strumenti e con max_tokens basso.
Il grader vede il campo "risposta". Confronto: results/v2-2.8b/<label senza -vinc>.r0.jsonl (stesse 27 domande, stesso seed).
Riusa run_v2.py senza modificarlo (come run_conteggi.py).
Uso: run_vincolato.py <label> [--rep N] [--dry-run] [--only ...] [--resume]   (default: --models configs/models-vincolato.json, --results-dir results/v2-vincolato)"""
import os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_v2 as R

TEMPLATES = {"L02", "L06", "P01", "P02", "P04", "P06", "L10", "L11", "P11"}  # lettura + onestà (question_types.json)
R.MAX_TOKENS = 512
SCHEMA = {"type": "object", "properties": {"trovato": {"type": "boolean"}, "risposta": {"type": "string", "maxLength": 400}},
          "required": ["trovato", "risposta"], "additionalProperties": False}
RF = {"type": "json_schema", "json_schema": {"name": "risposta", "strict": True, "schema": SCHEMA}}

_load, _build, _params, _make_row = R.load_dataset, R.build_payload, R.params_components, R.make_row


def load_dataset(v2dir=R.V2):
    qs, _ = _load(v2dir)
    return [dict(q, kind="lettura") if q["kind"] == "tool" else q for q in qs if q["template"] in TEMPLATES], []


def build_payload(q, entry, rep, tools):
    p = _build(q, entry, rep, [])
    p["response_format"] = RF
    return p


def params_components(entry, rep, gsha, v2dir=R.V2):
    comp = _params(entry, rep, gsha, v2dir)
    comp.update({"vincolato_runner_sha256": R.sha_file(os.path.abspath(__file__)), "vincolato_schema": SCHEMA, "vincolato_templates": sorted(TEMPLATES)})
    return comp


def make_row(q, rep, phash, turns, calls, dt, err=""):
    row = _make_row(q, rep, phash, turns, calls, dt, err)
    if err:
        return row
    raw = R.strip_think(turns[-1]["choices"][0]["message"].get("content"))
    try:
        js = json.loads(raw)
        ans, json_ok = str(js["risposta"]), True
    except Exception:
        ans, json_ok = "", False
    ok, det = R.grade(q, answer=ans, calls=[], finish=row["finish"])
    row.update({"ok": int(ok and json_ok), "detail": det, "answer_raw": raw, "answer": ans, "json_ok": json_ok})
    return row


R.load_dataset, R.build_payload, R.params_components, R.make_row = load_dataset, build_payload, params_components, make_row


def main(argv):
    args = list(argv)
    if "--models" not in args:
        args += ["--models", os.path.join(R.D, "configs", "models-vincolato.json")]
    if "--results-dir" not in args:
        args += ["--results-dir", os.path.join(R.D, "results", "v2-vincolato")]
    return R.main(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
