| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| qwen35moe 35B.A3B Q3_K - Medium |  15.68 GiB |    34.66 B | CPU        |      10 |           pp512 |         84.82 ± 2.18 |
| qwen35moe 35B.A3B Q3_K - Medium |  15.68 GiB |    34.66 B | CPU        |      10 |           tg128 |         15.83 ± 0.01 |
| qwen35moe 35B.A3B Q3_K - Medium |  15.68 GiB |    34.66 B | CPU        |      10 |   pp512 @ d4096 |         72.94 ± 3.63 |
| qwen35moe 35B.A3B Q3_K - Medium |  15.68 GiB |    34.66 B | CPU        |      10 |   tg128 @ d4096 |         14.50 ± 0.02 |

build: c83f3058b (11558)
