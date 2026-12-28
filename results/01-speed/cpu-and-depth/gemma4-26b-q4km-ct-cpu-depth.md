| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | CPU        |      10 |           pp512 |         60.22 ± 1.22 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | CPU        |      10 |           tg128 |         12.53 ± 2.14 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | CPU        |      10 |   pp512 @ d4096 |         51.02 ± 0.92 |
| gemma4 26B.A4B Q4_K - Medium   |  15.77 GiB |    25.23 B | CPU        |      10 |   tg128 @ d4096 |         12.34 ± 0.20 |

build: c83f3058b (11558)
