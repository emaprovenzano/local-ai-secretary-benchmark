| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |      10 |           pp512 |         58.94 ± 0.23 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |      10 |           tg128 |         21.07 ± 1.04 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |      10 |   pp512 @ d4096 |         51.11 ± 0.37 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |      10 |   tg128 @ d4096 |         16.98 ± 0.01 |

build: c83f3058b (11558)
