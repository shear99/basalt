# muse-draft-tree

Muse-Glimmer-1.5-30B NVFP4 before and after "spec: keep a draft tree that held where a copy parts from it".

- N: bcc4ba3ef
- A: bcc4ba3ef with that one patch. It is not committed there, so the JSON of A names bcc4ba3ef too.

`copy_bench.py` asks for edits of the repository's own files, taken from dab75a331. Three groups: small (the model picks the lines), block (a whole function), file (the whole file). `reply` is a hash of the answer; equal hashes are equal answers. The texts are left out.

```
python copy_bench.py --repo CHECKOUT --url URL --seeds 2 --out FILE [--label ""] [--greedy]
```

`num`: the file the model has read carries line numbers, the default. `bare`: it carries none (`--label ""`). `greedy`: temperature 0, else the requests sample. The number in front of a file name is the place in the run order; every run starts its server anew.

| folder | order | what one server answers |
| --- | --- | --- |
| edits | N A (two runs of another build) A N, so 1, 2, 5 and 6 | num, bare, num-greedy, bare-greedy, one after the other |
| fresh | N A A N | _1 bare, _2 bare greedy with one seed, _3 num, _4 bare again, one after the other |
| two-slots | N A A N | num and bare at the same time, two requests at once |
| bench | N A A N | `basalt-bench --kv int8 --seed 1 -t conv,struct,prose -r 3` |

On N the speed of `bare` depends on what the server answered first: 991 and 980 tokens/s for whole files where `num` came first (edits), 1235 where `bare` did (fresh, `_1`), and 1221 to 1224 after `num` there (`_4`).

Server: `--max-context 32768 --kv int8`, with `--max-running 2` for two-slots. One RTX 5090 at 402 W, Windows 11, driver 617.42, CUDA 13.4. Other programs held about 1 GiB of the card.
