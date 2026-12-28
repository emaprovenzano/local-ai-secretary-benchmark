| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| qwen3moe 30B.A3B Q4_K - Small  |  16.25 GiB |    30.53 B | CPU        |      10 |           pp512 |         70.89 ± 2.69 |
| qwen3moe 30B.A3B Q4_K - Small  |  16.25 GiB |    30.53 B | CPU        |      10 |           tg128 |         25.17 ± 4.11 |
| qwen3moe 30B.A3B Q4_K - Small  |  16.25 GiB |    30.53 B | CPU        |      10 |   pp512 @ d4096 |         44.55 ± 2.02 |
| qwen3moe 30B.A3B Q4_K - Small  |  16.25 GiB |    30.53 B | CPU        |      10 |   tg128 @ d4096 |         12.07 ± 0.00 |

build: c83f3058b (11558)
