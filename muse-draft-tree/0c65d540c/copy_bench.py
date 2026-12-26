#!/usr/bin/env python3
"""copy_bench.py - the speed of tool calls that copy lines of a file the agent has read (numbered) before.

    python copy_bench.py --repo SOURCE_DIR --url http://127.0.0.1:8099/v1 --out M1.json [--think] [--greedy] [--seeds 2]

Every request holds the tools, the user's ask, a read_file call and its result; the reply is an edit_file or write_file
call. Three groups: small (the model picks the lines), block (a whole function), file (the whole file). Speeds are the
server's own `timings`. Only the standard library.
"""
import argparse, hashlib, json, pathlib, time, urllib.request

TOOLS = [("read_file", "Read a file. Every line comes back behind its number (`12: text`); the number is no part of the file.",
          {"path": "string", "offset": "integer", "limit": "integer"}, ["path"]),
         ("edit_file", "Replace old_string by new_string in a file. old_string must be the file's exact text, without the "
          "line numbers read_file puts before it, and must occur once.",
          {"path": "string", "old_string": "string", "new_string": "string"}, ["path", "old_string", "new_string"]),
         ("write_file", "Write a file: content is its whole text, without line numbers.",
          {"path": "string", "content": "string"}, ["path", "content"]),
         ("run", "Run a shell command and return its output.", {"command": "string"}, ["command"])]
ONE = " Use one edit_file call whose old_string holds the whole function, from its first line to its last."
ALL = " Write the whole file with one write_file call; every other line stays exactly as it is."
C, P, L, V, T = ("src/spec/controller.cpp", "serve/parking.py", "serve/live.py", "src/spec/draft_vocab.cpp", "serve/totals.py")
TASKS = [
    ("small", C, "The prior for the MTP drafts' acceptance should be 0.80 instead of 0.86. Change the code and its comment.", []),
    ("small", P, "ModelCache.take should return 0 for a key that is not in the cache instead of raising KeyError.", []),
    ("small", L, "Remember 2048 finished ids instead of 1024, and say so in the comment.", []),
    ("small", V, "Let a vocabulary file use at most 8 digits for a number instead of 9, in the code and in the comment.", []),
    ("block", C, "In Controller::observe rename the parameter `accepted` to `kept`." + ONE, []),
    ("block", P, "In ModelCache.eviction_for rename the local variable `out` to `victims`." + ONE, []),
    ("block", L, "In LiveRequests.close rename the parameter `req` to `ended`." + ONE, []),
    ("block", V, "In the function `decimal` rename the parameter `w` to `word`." + ONE, []),
    ("block", T, "In totals_path_for_model rename the local variable `slug` to `name`." + ONE, []),
    ("file", C, "Write this file again as src/spec/controller2.cpp with 0.80 in place of 0.86." + ALL, [("0.86", "0.80")]),
    ("file", P, "Write this file again as serve/parked.py with the class renamed to ParkedModels." + ALL, [("ModelCache", "ParkedModels")]),
    ("file", L, "Write this file again as serve/live2.py with FINISHED_KEPT = 2048." + ALL, [("FINISHED_KEPT = 1024", "FINISHED_KEPT = 2048")]),
    ("file", V, "Write this file again as src/spec/draft_words.cpp with the function `decimal` renamed to `whole_number`." + ALL,
     [("decimal(", "whole_number(")]),
]


def body_of(o, repo, i, seed):
    group, path, ask, _ = TASKS[i]
    text = (repo / path).read_text(encoding="utf-8")
    shown = "\n".join(o.label.format(n) + s for n, s in enumerate(text.split("\n")[:-1], 1))
    tools = [{"type": "function", "function": {"name": n, "description": d, "parameters": {
        "type": "object", "properties": {k: {"type": t} for k, t in p.items()}, "required": r}}} for n, d, p, r in TOOLS]
    call = {"id": "call_1", "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": path})}}
    body = {**({"model": o.model} if o.model else {}), "tools": tools, "tool_choice": "auto", "max_tokens": 6000, "seed": 100 * seed + i, "messages": [
        {"role": "system", "content": "You are a coding agent in a source tree. Do what the user asks with the tools, without further questions."},
        {"role": "user", "content": f"{ask}\nThe file is {path}."},
        {"role": "assistant", "content": "", "tool_calls": [call]},
        {"role": "tool", "tool_call_id": "call_1", "content": shown}]}
    if not o.think:
        body["reasoning_effort"] = "none"
    if o.greedy:
        body["temperature"] = 0
    return text, body


def right(i, text, name, args):
    """the call does what was asked for: an exact old_string that occurs once, or the exact whole file"""
    group, _, _, change = TASKS[i]
    if group == "file":
        for a, b in change:
            text = text.replace(a, b)
        return name == "write_file" and args.get("content", "").rstrip("\n") == text.rstrip("\n")
    old = args.get("old_string", "")
    return name == "edit_file" and bool(old) and text.count(old) == 1 and args.get("new_string") != old


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--repo", required=True)
    a.add_argument("--url", default="http://127.0.0.1:8099/v1")
    a.add_argument("--model", help="only with several models configured")
    a.add_argument("--seeds", type=int, default=2)
    a.add_argument("--label", default="{}: ", help="how a line's number is written, e.g. '{:6d}\\t'")
    a.add_argument("--think", action="store_true")
    a.add_argument("--greedy", action="store_true")
    a.add_argument("--out", required=True)
    o = a.parse_args()
    o.label = o.label.replace("\\t", "\t")
    rows, repo = [], pathlib.Path(o.repo)
    for seed in range(o.seeds + 1):   # the first round warms up and is left out
        for i in range(len(TASKS)) if seed else [1, 10]:
            text, body = body_of(o, repo, i, seed)
            q = urllib.request.Request(o.url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
            t0 = time.perf_counter()
            with urllib.request.urlopen(q, timeout=900) as r:
                d = json.loads(r.read())
            wall = (time.perf_counter() - t0) * 1e3
            if not seed:
                continue
            m, t = d["choices"][0]["message"], d.get("timings") or {}
            f = ((m.get("tool_calls") or [{}])[0].get("function") or {})
            try:
                args = json.loads(f.get("arguments") or "{}")
            except ValueError:
                args = {}
            w = t.get("decode_windows") or 0
            rows.append({"group": TASKS[i][0], "task": i, "seed": seed, "tokens": t.get("predicted_n"), "ms": t.get("predicted_ms"),
                         "tok_s": t.get("predicted_per_second"), "windows": w, "window_tokens": t.get("decode_window_tokens"),
                         "wall_ms": round(wall, 1), "finish": d["choices"][0].get("finish_reason"), "tool": f.get("name"),
                         "right": right(i, text, f.get("name"), args),
                         "copied": len(args.get("old_string") or args.get("content") or ""),
                         "reply": hashlib.sha256(json.dumps([m.get("content"), m.get("reasoning_content"), f], sort_keys=True).encode()).hexdigest()[:12]})
            print({k: rows[-1][k] for k in ("group", "task", "seed", "tokens", "tok_s", "windows", "tool", "right")}, flush=True)
    for g in ("small", "block", "file"):
        s = [r for r in rows if r["group"] == g and r["ms"]]
        n, ms, w = sum(r["tokens"] for r in s), sum(r["ms"] for r in s), sum(r["windows"] for r in s)
        print(f"{g:6s} {len(s):3d} replies {n:6d} tokens {1e3 * n / max(ms, 1):8.1f} tok/s {n / max(w, 1):6.2f} tokens a window, "
              f"{sum(r['right'] for r in s)} right", flush=True)
    # the commit of the engine that answered, as the server names it ({"version", "commit"}; "-dirty": a changed checkout)
    with urllib.request.urlopen(o.url.rsplit("/v1", 1)[0] + "/metrics", timeout=30) as r:
        build = json.loads(r.read()).get("build")
    print("build", build, flush=True)
    pathlib.Path(o.out).write_text(json.dumps({"build": build, "options": {k: v for k, v in vars(o).items() if k != "repo"}, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
