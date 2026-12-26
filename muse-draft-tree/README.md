# muse-draft-tree

Muse-Glimmer-1.5-30B NVFP4 before and after "spec: keep a draft tree that held where a copy parts from it".

`copy_bench.py` asks for edits of the repository's own files, taken from dab75a331. Three groups: small (the model picks the lines), block (a whole function), file (the whole file). `reply` is a hash of the answer; equal hashes are equal answers. The texts are left out.

```
python copy_bench.py --repo CHECKOUT --url URL --seeds 2 --out FILE [--label ""] [--greedy]
python tables.py FOLDER...
```

`num`: the file the model has read carries line numbers, the default. `bare`: it carries none (`--label ""`). `greedy`: temperature 0, else the requests sample. The number in front of a file name is the place in the run order; every run starts its server anew. `tables.py` prints the speeds, the changes and one hash over the replies of each set.

Server: `--max-context 32768 --kv int8`, with `--max-running 2` for two-slots. One RTX 5090 at 402 W, Windows 11, driver 617.42, CUDA 13.4. Other programs held about 1 GiB of the card.

## `0c65d540c/`: two stamped commits

- N: a17557a0a (main)
- A: 0c65d540c, its child, the one commit of the pull request

Each was built from a clean worktree. `builds.txt` holds, for each build, the commit, `git status --short` before and after the build (empty), `--version`, the configure line and the sha256 of the binaries, then the version and the sha256 at every start of a server or a bench. Every JSON of `copy_bench.py` names under `build` the commit that its server gave in `/metrics`.

| folder | order | what one server answers |
| --- | --- | --- |
| edits | N A A N | num, bare, num-greedy, bare-greedy, one after the other |
| fresh | N A A N | _1 bare, _2 bare greedy with one seed, _3 num, _4 bare again, one after the other |
| two-slots | N A N A A N N A A N | num and bare at the same time, two requests at once |
| bench | N A A N | `basalt-bench --kv int8 --seed 1 -t conv,struct,prose -r 3` |
| draft-log | N A | the first two sets of edits with `--draft-log`: for the counts below, not for speeds |

The speed of a set depends on what the server answered before it, so edits and fresh are two orders of the same requests and not to be averaged.

The two logs come from test builds that are not pushed, 683973af9 on N and 09b93ba55 on A. They add only `draftlog.patch` (`git apply --3way` on A), which ends the line of a window with its copy's match and length, whether the copy leaves the drafter's tree, and the rate the policy expected of matches of 24 tokens and more. `N.txt` and `A.txt` are the output of `draftlog.py LOG 28`. A set has 28 requests there, as the first two warm up and are not in the JSON.

## `edits/`, `fresh/`, `two-slots/`, `bench/`: the first set

- N: bcc4ba3ef
- A: bcc4ba3ef with `0c65d540c/first-set.patch`. It was not committed, so the JSON of A names bcc4ba3ef too. The patch is 0c65d540c without its sentence in docs/models/museglimmer.md: leaving `docs/` out, both have the stable patch ID 305d6f9e23700123e7a9906740ed61aa12cf8031.

The order in `edits` was N A (two runs of another build) A N, so the runs are 1, 2, 5 and 6. In two-slots it was N A A N. The rest is as above.
