# Experts in RAM computed by the card and the CPU together

`basalt-bench -o json` as written, one report for each run, in the order main, this change, this change, main. Each number in
the tables is the mean of a run's three repetitions, and the last three rows are the engine's count of the whole run. The
draft policy sizes a window by what its rows have cost, so the windows of two builds are not equally wide. The
`.log` beside a report holds the start's lines about placement and pinned memory, and that count. (`hits` and `lookups` in a
report leave out the experts that the card reads from RAM.)

- main: `c65088338e`
- this change: `3304940726`
- Windows x64, driver 617.42, one RTX 5090 at 402 W, 96 GB of RAM. Nothing else ran on the card.
- A smaller card is this one with less of its VRAM in use, and less RAM is this PC with a larger reserve.

## `copies120`: 120 copies a layer

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json --expert-cache 3480

Experts on the card, all layers together: 3480, 3480, 3480, 3480

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 166.9 | 186.8 | 184.0 | 167.2 |
| conversation, ms per window | 9.62 | 9.02 | 9.13 | 9.38 |
| conversation, rows per window | 1.90 | 2.14 | 2.20 | 1.84 |
| conversation, tokens per window | 1.61 | 1.69 | 1.68 | 1.57 |
| structured, tok/s | 678.4 | 851.0 | 836.4 | 669.1 |
| structured, ms per window | 24.27 | 19.76 | 19.00 | 24.88 |
| structured, rows per window | 16.73 | 17.12 | 16.23 | 16.91 |
| structured, tokens per window | 16.49 | 16.85 | 15.95 | 16.68 |
| prose, tok/s | 204.9 | 213.5 | 217.3 | 196.5 |
| prose, ms per window | 7.59 | 7.32 | 7.28 | 7.84 |
| prose, rows per window | 1.96 | 2.06 | 2.16 | 1.95 |
| prose, tokens per window | 1.56 | 1.56 | 1.58 | 1.54 |
| in VRAM, % of the run's experts | 78.1 | 77.5 | 77.5 | 77.8 |
| read from RAM by the card, % of the run's experts | 0.0 | 12.6 | 12.6 | 0.0 |
| computed by the CPU, % of the run's experts | 21.9 | 9.9 | 9.8 | 22.2 |

## `copies40`: 40 copies a layer

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json --expert-cache 1160

Experts on the card, all layers together: 1160, 1160, 1160, 1160

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 100.4 | 125.5 | 124.0 | 94.7 |
| conversation, ms per window | 13.43 | 11.67 | 11.68 | 14.16 |
| conversation, rows per window | 1.46 | 1.66 | 1.67 | 1.46 |
| conversation, tokens per window | 1.35 | 1.46 | 1.45 | 1.34 |
| structured, tok/s | 224.1 | 337.3 | 338.1 | 223.4 |
| structured, ms per window | 62.36 | 43.74 | 43.35 | 62.24 |
| structured, rows per window | 14.29 | 15.12 | 14.98 | 14.19 |
| structured, tokens per window | 14.01 | 14.78 | 14.69 | 13.93 |
| prose, tok/s | 125.3 | 145.9 | 147.0 | 128.4 |
| prose, ms per window | 10.02 | 9.07 | 9.13 | 10.22 |
| prose, rows per window | 1.37 | 1.57 | 1.54 | 1.47 |
| prose, tokens per window | 1.26 | 1.32 | 1.34 | 1.31 |
| in VRAM, % of the run's experts | 43.6 | 43.5 | 43.6 | 42.7 |
| read from RAM by the card, % of the run's experts | 0.0 | 33.3 | 33.2 | 0.0 |
| computed by the CPU, % of the run's experts | 56.4 | 23.2 | 23.2 | 57.3 |

## `copies120-2workers`: 120 copies a layer, two CPU workers

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json --expert-cache 3480 --pool-workers 2

Experts on the card, all layers together: 3480, 3480, 3480, 3480

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 132.8 | 184.3 | 182.7 | 127.6 |
| conversation, ms per window | 11.23 | 9.07 | 9.00 | 12.60 |
| conversation, rows per window | 1.71 | 2.12 | 2.14 | 1.97 |
| conversation, tokens per window | 1.49 | 1.67 | 1.65 | 1.61 |
| structured, tok/s | 481.6 | 801.4 | 830.8 | 487.2 |
| structured, ms per window | 32.78 | 19.33 | 20.30 | 33.18 |
| structured, rows per window | 16.00 | 15.84 | 17.18 | 16.42 |
| structured, tokens per window | 15.82 | 15.57 | 16.90 | 16.20 |
| prose, tok/s | 160.8 | 217.7 | 220.2 | 159.8 |
| prose, ms per window | 9.21 | 7.19 | 7.28 | 9.33 |
| prose, rows per window | 1.79 | 2.04 | 2.09 | 1.86 |
| prose, tokens per window | 1.48 | 1.57 | 1.61 | 1.49 |
| in VRAM, % of the run's experts | 78.3 | 77.8 | 78.0 | 78.0 |
| read from RAM by the card, % of the run's experts | 0.0 | 14.5 | 14.3 | 0.0 |
| computed by the CPU, % of the run's experts | 21.7 | 7.8 | 7.7 | 22.0 |
