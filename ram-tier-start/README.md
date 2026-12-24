# Start of a big RAM tier under host VMM

The reports are `basalt-bench -o json` as written, one for each run. The `.log` beside a report holds the start's lines
about placement and pinned memory. Ready is the time from the launch of `basalt-bench` to the engine log's line that everything is loaded.

| Run | Build | Pinned | Ready, s |
| --- | --- | ---: | ---: |
| `1_M` | 3ee1e4fb6d, main | 46.22 GiB | 31.09 |
| `2_A` | 8e155cd1e3, the range alone | 46.22 GiB | 22.31 |
| `3_B` | 3d23ac08ce, both changes | 46.22 GiB | 14.50 |
| `4_B` | 3d23ac08ce, both changes | 46.22 GiB | 14.10 |
| `5_A` | 8e155cd1e3, the range alone | 46.22 GiB | 21.81 |
| `6_M` | 3ee1e4fb6d, main | 46.22 GiB | 30.01 |

    basalt-bench --model Mistral-5-Nano-Preview-MXFP4.basalt --kv int8 --seed 1 -t conv,struct,prose -p 16384,65536 -r 3 -o json

Windows x64, driver 617.42, one RTX 5090 at 402 W, 96 GB of RAM. The runs followed each other with nothing else on the card.

Started with four slots and stopped once ready, in the same order of builds, s: 29.58, 21.94, 14.34, 14.16, 22.38, 29.96

A checksum over every layer the tier holds in RAM, taken once the start is ready with a local addition that is in none of
the commits, is the same on main and with both changes: `c89a167182ae4861` over 46.219 GiB, and `661c8b3844f5e8b3` over 26.901 GiB
with a RAM budget of 36 GiB, which leaves 298 of 512 experts per layer in RAM.
