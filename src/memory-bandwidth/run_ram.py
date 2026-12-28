#!/usr/bin/env python3
"""Misura della RAM con le opzioni di produzione (MISURA-RAM.md): run_v2.py con ctx 32768 invece di 24576.
Riusa run_v2 senza modificarlo (stesso dataset v2, stesse 87 domande, stesso grader); la config del server è in configs/models-ram.json
(--cache-ram 2048). Uso: run_ram.py qwen3.6-35b-a3b-nothink-ram --rep 0 [--dry-run]  (risultati in results/v2-ram/)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_v2 as R
R.CTX = 32768
a = list(sys.argv[1:])
if "--models" not in a: a += ["--models", os.path.join(R.D, "configs", "models-ram.json")]
if "--results-dir" not in a: a += ["--results-dir", os.path.join(R.D, "results", "v2-ram")]
sys.exit(R.main(a))
