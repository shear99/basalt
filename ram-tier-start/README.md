# Start of a big RAM tier under host VMM

The reports are `basalt-bench -o json` as written, one for each run. The `.log` beside a report holds the start's lines
about placement and pinned memory. Ready is the time from the launch of `basalt-bench` to the engine log's line that everything is loaded.

| Run | Build | Pinned | Ready, s |
| --- | --- | ---: | ---: |
| `1_M` | 9849d44c0, main | 46.33 GiB | 31.17 |
| `2_A` | cdf39cec6, the first commit | 46.33 GiB | 22.57 |
| `3_B` | 56abdfdbc, both commits | 46.33 GiB | 14.09 |
| `4_B` | 56abdfdbc, both commits | 46.33 GiB | 13.91 |
| `5_A` | cdf39cec6, the first commit | 46.33 GiB | 22.02 |
| `6_M` | 9849d44c0, main | 46.33 GiB | 27.81 |

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -p 16384,65536 -r 3 -o json

Windows x64, driver 617.42, one RTX 5090 at 402 W, 96 GB of RAM. The runs followed each other with nothing else on the card.

Started with four slots and stopped once ready, in the same order of builds, s: 28.16, 22.02, 13.96, 14.16, 21.98, 28.11

A checksum over every layer the tier holds in RAM, taken once the start is ready with a local addition that is in none of
the commits, is the same in the three builds: `c89a167182ae4861` over 46.219 GiB, and `661c8b3844f5e8b3` over 26.901 GiB
with a RAM budget of 36 GiB, which leaves 298 of 512 experts per layer in RAM.
