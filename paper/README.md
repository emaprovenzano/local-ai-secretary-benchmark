# Paper
**Choosing a Local LLM for a Personal Secretary Agent on an Integrated GPU: a Reproducible Evaluation**

* [`paper.md`](paper.md): the paper (version 1.0).
* [`make_tables.py`](make_tables.py): fills every table of `paper.md` from `../results/tidy/*.csv` (tables live between `<!-- table:NAME -->` markers and are never edited by hand). `python3 paper/make_tables.py --check` is part of `tools/check_all.sh`.
* [`make_figures.py`](make_figures.py) & [`figures/`](figures/): generates the SVG charts embedded in the root [`README.md`](../README.md) from `../results/tidy/*.csv` and `../results/07-memory-bandwidth/ram-test/banda.json` (checked by `python3 paper/make_figures.py --check` in `tools/check_all.sh`).
