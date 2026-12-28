# Datasets
Synthetic, Italian-language, generated with fixed seeds. Details and design: [`docs/datasets.md`](../docs/datasets.md).

| Folder | What it is | Integrity check |
|---|---|---|
| `v1/` | historic 29-question dataset (one scenario) | none (pre-freeze) |
| `v2/` | frozen: 87 questions = 3 scenarios x 29 templates, `models.json` registry, tools, question types | `cd v2 && sha256sum -c MANIFEST.sha256` |
| `v2-64k/` | long-context variant (logs padded to ~40k tokens), 39 questions | `cd v2-64k && sha256sum -c MANIFEST.sha256` |
| `v3/` | agent task set: 31 tasks, 100 points, workspace | `cd v3 && sha256sum -c MANIFEST.sha256` |
| `kb-retrieval/` | knowledge bases of 190 and 715 notes, 33 questions, summaries, ground truth | `cd kb-retrieval/corpus-190 && sha256sum -c MANIFEST.sha256` (also `corpus-715`) |
| `archive/` | compressed freezes of each grader version, the v1 state and one generator snapshot, with SHA-256 files | `sha256sum -c *.sha256` |

Frozen folders are byte-identical to the originals; do not edit them (see `reproduce/PROVENANCE.csv`).
