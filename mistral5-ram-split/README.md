# Experts in RAM computed by the card and the CPU together

`basalt-bench -o json` as written, one report for each run, in the order main, this change, this change, main. Each number in
the tables is the mean of a run's three repetitions, and the last three rows are the engine's count of the whole run. The
draft policy sizes a window by what its rows have cost, so the windows of two builds are not equally wide. The
`.log` beside a report holds the start's lines about placement and pinned memory, and that count. (`hits` and `lookups` in a
report leave out the experts that the card reads from RAM.)

- main: `3ee1e4fb6d`
- this change: `65d9bfceb9`
- Windows x64, driver 617.42, one RTX 5090 at 402 W, 96 GB of RAM. Nothing else ran on the card.
- A smaller card is this one with less of its VRAM in use, and less RAM is this PC with a larger reserve.

## `vram16`: Automatic placement in the VRAM of a 16 GB card

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json --vram-reserve-mib 17408

Experts on the card, all layers together: 2465, 2465, 2465, 2465

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 133.2 | 163.1 | 164.0 | 136.1 |
| conversation, ms per window | 11.50 | 9.80 | 9.72 | 10.89 |
| conversation, rows per window | 1.80 | 1.92 | 1.96 | 1.71 |
| conversation, tokens per window | 1.53 | 1.60 | 1.60 | 1.48 |
| structured, tok/s | 436.7 | 596.0 | 594.4 | 433.5 |
| structured, ms per window | 36.47 | 27.65 | 27.62 | 37.37 |
| structured, rows per window | 16.17 | 16.76 | 16.70 | 16.45 |
| structured, tokens per window | 15.96 | 16.51 | 16.45 | 16.23 |
| prose, tok/s | 169.5 | 189.9 | 192.9 | 170.0 |
| prose, ms per window | 8.45 | 7.70 | 7.84 | 8.37 |
| prose, rows per window | 1.71 | 1.80 | 1.90 | 1.71 |
| prose, tokens per window | 1.43 | 1.46 | 1.51 | 1.43 |
| in VRAM, % of the run's experts | 67.0 | 67.1 | 67.0 | 67.3 |
| read from RAM by the card, % of the run's experts | 0.0 | 18.7 | 18.7 | 0.0 |
| computed by the CPU, % of the run's experts | 33.0 | 14.1 | 14.3 | 32.7 |

## `ram64`: The whole 32 GB card in a PC with 64 GB of RAM: experts keep homes on the card, and temporary copies are made while drafting

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json --ram-reserve-mib 34816 --max-context 262144

Experts on the card, all layers together: 6206, 6206, 6206, 6206

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 213.6 | 225.3 | 221.9 | 204.5 |
| conversation, ms per window | 9.07 | 7.99 | 8.44 | 9.17 |
| conversation, rows per window | 2.76 | 2.42 | 2.72 | 2.70 |
| conversation, tokens per window | 1.95 | 1.80 | 1.87 | 1.88 |
| structured, tok/s | 689.8 | 725.7 | 748.3 | 684.9 |
| structured, ms per window | 23.32 | 22.89 | 23.53 | 25.50 |
| structured, rows per window | 16.49 | 17.11 | 18.16 | 17.83 |
| structured, tokens per window | 16.11 | 16.63 | 17.63 | 17.48 |
| prose, tok/s | 215.8 | 228.9 | 229.8 | 213.2 |
| prose, ms per window | 8.23 | 7.60 | 7.60 | 8.39 |
| prose, rows per window | 2.71 | 2.54 | 2.56 | 2.71 |
| prose, tokens per window | 1.78 | 1.74 | 1.75 | 1.79 |
| in VRAM, % of the run's experts | 89.3 | 88.9 | 88.8 | 89.0 |
| read from RAM by the card, % of the run's experts | 0.0 | 4.2 | 4.2 | 0.0 |
| computed by the CPU, % of the run's experts | 10.7 | 6.9 | 7.1 | 11.0 |

## `ram41`: RAM for only a part of the experts

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json --resident-budget-gib 41 --vram-reserve-mib 13312

Experts on the card, all layers together: 2784, 2784, 2784, 2784

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 102.2 | 131.9 | 133.0 | 102.7 |
| conversation, ms per window | 12.96 | 11.00 | 11.11 | 13.48 |
| conversation, rows per window | 1.54 | 1.74 | 1.75 | 1.60 |
| conversation, tokens per window | 1.32 | 1.45 | 1.48 | 1.38 |
| structured, tok/s | 313.5 | 434.8 | 427.6 | 309.6 |
| structured, ms per window | 44.70 | 34.58 | 33.60 | 43.66 |
| structured, rows per window | 14.29 | 15.39 | 14.74 | 13.85 |
| structured, tokens per window | 14.04 | 15.07 | 14.41 | 13.55 |
| prose, tok/s | 133.8 | 155.2 | 157.2 | 132.2 |
| prose, ms per window | 9.79 | 8.98 | 9.02 | 10.01 |
| prose, rows per window | 1.49 | 1.77 | 1.77 | 1.53 |
| prose, tokens per window | 1.31 | 1.39 | 1.42 | 1.32 |
| in VRAM, % of the run's experts | 70.3 | 70.0 | 69.9 | 70.2 |
| read from RAM by the card, % of the run's experts | 0.0 | 17.2 | 17.3 | 0.0 |
| computed by the CPU, % of the run's experts | 29.7 | 12.7 | 12.7 | 29.8 |

## `full`: The whole 32 GB card

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -r 3 -o json

Experts on the card, all layers together: 7743, 7743, 7743, 7743

| | main | this change | this change | main |
| --- | ---: | ---: | ---: | ---: |
| conversation, tok/s | 311.7 | 338.9 | 334.0 | 312.9 |
| conversation, ms per window | 5.98 | 5.88 | 6.06 | 6.06 |
| conversation, rows per window | 2.71 | 2.88 | 3.00 | 2.82 |
| conversation, tokens per window | 1.86 | 2.00 | 2.03 | 1.90 |
| structured, tok/s | 1612.7 | 1638.6 | 1588.7 | 1566.3 |
| structured, ms per window | 11.07 | 10.93 | 10.47 | 10.64 |
| structured, rows per window | 18.24 | 18.33 | 17.08 | 17.13 |
| structured, tokens per window | 17.89 | 17.96 | 16.70 | 16.71 |
| prose, tok/s | 315.6 | 321.4 | 326.3 | 325.1 |
| prose, ms per window | 5.56 | 5.59 | 5.56 | 5.60 |
| prose, rows per window | 2.69 | 2.86 | 2.81 | 2.81 |
| prose, tokens per window | 1.76 | 1.80 | 1.81 | 1.82 |
| in VRAM, % of the run's experts | 95.2 | 95.2 | 95.1 | 95.2 |
| read from RAM by the card, % of the run's experts | 0.0 | 1.3 | 1.5 | 0.0 |
| computed by the CPU, % of the run's experts | 4.8 | 3.5 | 3.5 | 4.8 |

## Other files

- `fixed-placements/`: a fixed number of copies, with a README of its own. Measured before main was merged in for the second time.
- `micro/`: `mistral5_kernels_parity` with its `bench moe_ring` lines, one file for each run, named after its commit. Its
  `gdp_gate_norm: q8_1 codes` check fails on main too.
- `quality/`: what `score.py` printed for pairs of runs of the full suite. `main` is 9c1682769, `c16960c6f` is this change on it, and
  `330494072` is this change after main was merged in for the first time. `main-more-copies` is `main` with 7,336 copies.
