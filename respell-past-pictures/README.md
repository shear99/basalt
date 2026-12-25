# respell-past-pictures

An agent's conversations with a running server, one JSON a run: the totals, then for each turn the prompt, the tokens reused and read, the first token at the client and the engine's own lines. `again` counts the tokens a turn read although the conversation already held them. The texts are left out. `agent_turns.py` makes the runs:

```
python agent_turns.py --kind mixed --steps 20 --page-chars 30000 --seed 1 --corpus DOCS --log ENGINE_LOG --out FILE
```

`mixed` reads ten pages of the repository's docs with one tool and then gets ten made-up pictures of 1024 x 1024 from another. `pictures` gets fourteen pictures alone. The last two turns ask for the codes the model has seen, once in the same conversation and once from another start, where everything is read and `again` means nothing. The totals leave both out, except `kept` and `left`: these count every turn whose prompt kept the ids of a reply in other tokens than the tokenizer's, or left them.

| folder | model | pages | runs |
| --- | --- | --- | --- |
| qwen4-30000 | Qwen4-35B-A3B NVFP4 | 30,000 characters | seed 1, numbered in run order: main, candidate, candidate, main |
| qwen4-5000 | the same | 5,000 characters | seed 1 of each build |
| qwen4-pictures | the same | none | seeds 1 and 2 of each build |
| mistral5-10000 | Mistral-5-Nano MXFP4 | 10,000 characters | seed 1 of each build |
| muse-30000 | Muse-Glimmer-1.5-30B NVFP4 | 30,000 characters | seed 2 of each build |

main is d7f166a2b, the candidate c860fc3ed. The candidate of qwen4-5000, qwen4-pictures and muse-30000 is the same change before the comparison ran through equal ids at once; what it reads is the same. The runs of qwen4-5000 and qwen4-pictures come from earlier versions of the script, without the count of reasoning tokens (`thought`).

Server: `python -m serve.server --model PACK --max-context 262144 --kv int8 --vision dynamic --max-running 2 --video-max-tokens 32768 --vram-reserve-mib 2048 --ram-reserve-mib 8192 --decode-timing`, with `--ram-reserve-mib 16384` for Mistral-5-Nano, and `--decode-timing` for Qwen4 alone. One RTX 5090 at 402 W, Windows 11, driver 617.42, CUDA 13.4, MSVC 19.51. A desktop program held 1.9 to 2.9 GiB of the card at 1 to 3% load in every run but those of qwen4-5000 and qwen4-pictures.
