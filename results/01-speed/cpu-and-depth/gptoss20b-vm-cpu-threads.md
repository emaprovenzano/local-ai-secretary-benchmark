| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |       6 |           pp512 |        55.07 ± 10.62 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |       6 |           tg128 |         20.23 ± 0.20 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |       8 |           pp512 |         57.85 ± 0.20 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |       8 |           tg128 |         19.57 ± 0.04 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |      10 |           pp512 |         61.72 ± 0.73 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CPU        |      10 |           tg128 |         20.15 ± 0.07 |

build: c83f3058b (11558)
