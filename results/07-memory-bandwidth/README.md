# 07 Memory and bandwidth
**Question.** How much memory does a production-style configuration use, and how much throughput is lost when other processes compete for memory bandwidth?
**Method.** `ram-test/`: the full v2 dataset with context 32,768 and a 2 GiB prompt cache while `memwatch.sh` samples memory every 5 s; `ram-test/banda.json`: results of the synthetic bandwidth stress (increasing numbers of memory-hungry processes alongside the model). Code: `src/memory-bandwidth/`, `src/serving-and-speed/ram-test.sh`.
**Contents.** `memwatch-<run>.csv` for every run in the project (samples every 5 s), `ram-test*.log`.
**Derived table.** `../tidy/memory_runs.csv` (min/max per run).
