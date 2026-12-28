# Environment records
* `models.sha256`: SHA-256 and file name of every model file used (the files are not redistributed).
* `manifest.log`: one line per benchmark and server start: time, label, model, command, llama.cpp commit, memory settings, snapshot file name.
* `snapshots/`: the environment snapshot taken at each start: kernel, CPU, memory, GPU memory registers, driver, llama.cpp commit, relevant variables, declared BIOS settings, model hash. Hardware summary: [`docs/hardware-software.md`](../docs/hardware-software.md).
