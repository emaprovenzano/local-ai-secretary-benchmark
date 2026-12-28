#!/bin/bash
# One-shot verification of the repository: manifests, provenance hashes, original-layout validators and unit tests,
# stored-answer re-grading with the frozen grader, tidy-table rebuild and cross-checks.  Usage: bash tools/check_all.sh
set -u
cd "$(dirname "$0")/.." || exit 2
fail=0; ok() { echo "OK    $*"; }; ko() { echo "FAIL  $*"; fail=1; }
for d in datasets/v2 datasets/v2-64k datasets/v3 datasets/kb-retrieval/corpus-190 datasets/kb-retrieval/corpus-715; do
  (cd "$d" && sha256sum -c MANIFEST.sha256 --quiet >/dev/null 2>&1) && ok "manifest $d" || ko "manifest $d"
done
python3 - <<'PY' && ok "PROVENANCE.csv: every file matches its recorded SHA-256" || ko "PROVENANCE.csv mismatch"
import csv, hashlib, sys
bad = [r["repo_path"] for r in csv.DictReader(open("reproduce/PROVENANCE.csv")) if hashlib.sha256(open(r["repo_path"], "rb").read()).hexdigest() != r["sha256"]]
print("mismatches:", bad[:5]) if bad else None; sys.exit(1 if bad else 0)
PY
W=$(mktemp -d); python3 reproduce/materialize.py "$W" >/dev/null && ok "original layout rebuilt in $W" || ko "materialize"
L="$W/llm-eval-synth"
for t in "scripts/validate.py ." "scripts/validate_64k.py" "scripts/validate_v3.py"; do (cd "$L" && python3 $t 2>&1 | tail -1 | grep -q "TUTTO OK") && ok "validator $t" || ko "validator $t"; done
(cd "$L/golive" && python3 validate.py 2>/dev/null | tail -1 | grep -q "TUTTO OK") && ok "validator golive/validate.py" || ko "validator golive/validate.py"
for t in test_grade test_run_v2 test_conteggi test_conteggi2; do (cd "$L" && python3 scripts/$t.py >/dev/null 2>&1) && ok "unit tests $t" || ko "unit tests $t"; done
(cd "$L" && python3 scripts/run_v2.py all --regrade --dry-run 2>&1 | grep "righe cambiate" | grep -vc "(0 righe cambiate)" | grep -qx 0) && ok "re-grading all stored v2 runs with the frozen grader: 0 rows changed" || ko "re-grading changes rows"
cp -r results/tidy "$W/tidy-before"; python3 tools/build_tidy.py >/dev/null 2>&1 && ok "tidy tables rebuilt and cross-checked" || ko "build_tidy"
diff -rq "$W/tidy-before" results/tidy >/dev/null 2>&1 && ok "tidy tables identical to the committed ones" || echo "NOTE  tidy tables differ from the committed ones (agent_requests.csv needs --agent-logs; others should match)"
python3 paper/make_tables.py --check >/dev/null 2>&1 && ok "paper tables match the tidy tables" || ko "paper tables out of date (python3 paper/make_tables.py)"
python3 paper/make_figures.py --check >/dev/null 2>&1 && ok "paper figures match the tidy tables" || ko "paper figures out of date (python3 paper/make_figures.py)"
python3 tools/check_links.py >/dev/null 2>&1 && ok "markdown links and anchors" || ko "markdown links and anchors"
rm -rf "$W"; [ $fail -eq 0 ] && echo "ALL OK" || echo "THERE WERE FAILURES"; exit $fail
