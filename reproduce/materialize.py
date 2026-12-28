#!/usr/bin/env python3
"""Rebuild the ORIGINAL working layout (llm-eval-synth/, bench/, hermes-bench/) from this repository, using PROVENANCE.csv.
The original scripts locate datasets and results with paths relative to their own folder (e.g. scripts/../v2), so they run unmodified
(and their recorded hashes stay valid) only in that layout.  Files are copied, never edited.
Usage: python3 reproduce/materialize.py [target_dir]      (default: ./_workdir, git-ignored)
Then:  cd <target_dir>/llm-eval-synth && python3 scripts/validate.py .      # expected: ALL OK"""
import csv, hashlib, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE)
T = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "_workdir"))
n = bad = 0
for r in csv.DictReader(open(os.path.join(HERE, "PROVENANCE.csv"))):
    src = os.path.join(REPO, r["repo_path"]); dst = os.path.join(T, r["original_path_under_home"])
    os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst); n += 1
    if hashlib.sha256(open(dst, "rb").read()).hexdigest() != r["sha256"]: bad += 1; print("HASH MISMATCH:", r["repo_path"])
print(f"{n} files materialized in {T}; hash mismatches: {bad}")
sys.exit(1 if bad else 0)
