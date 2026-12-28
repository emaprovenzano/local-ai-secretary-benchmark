# Configurations
* `models/`: run registries, one JSON per study (`models-2.8b.json` reasoning configurations, `models-conteggi*.json` counting tools, `models-ram.json` production-setting memory run, `models-vincolato.json` constrained output, `models-spark26.json` one candidate). The registry of the main comparison is `datasets/v2/models.json` (kept inside the dataset because its hash is part of the dataset manifest).
* `agent-profiles/`: agent framework profiles used in study 10 (configuration files and system-prompt overrides).

Field meanings: see [`docs/data-dictionary.md`](../docs/data-dictionary.md).
