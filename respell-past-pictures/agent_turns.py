"""An agent's conversation with a running server: how much of its prompt each turn reads again. Standard library only.
pictures: the tool returns a made-up picture with a code in it; text: a page of --corpus with a code in it."""
import argparse, base64, http.client, json, random, re, struct, time, zlib
from pathlib import Path

GLYPHS = {   # 5 columns a letter, the lowest bit on top
    "A": "7E1111117E", "C": "3E41414122", "E": "7F49494941", "F": "7F09090901", "H": "7F0808087F", "K": "7F08142241",
    "L": "7F40404040", "N": "7F0408107F", "P": "7F09090906", "T": "01017F0101", "U": "3F4040403F", "X": "6314081463",
    "Y": "0708700807", "3": "2141454B31", "4": "1814127F10", "7": "0171090503"}
COLORS = {"red": (200, 40, 40), "green": (40, 150, 60), "blue": (40, 70, 200), "yellow": (235, 200, 40),
          "purple": (130, 50, 160), "orange": (240, 130, 30), "black": (20, 20, 20), "gray": (130, 130, 130)}
KEPT, LEFT = "prompt kept the ids of", "a held spelling of"
MARKS = (KEPT, LEFT, "prompt continuation:", "to the first token")
SIZE, DOT, LEFT_X, TOP = 1024, 20, 282, 760


def picture(rng):
    """(PNG, code): a shape on a plain ground, and under it a code in dots of 20 pixels."""
    ground, ink = (bytes(COLORS[c]) for c in rng.sample(sorted(COLORS), 2))
    shape, code = rng.choice(("circle", "square", "triangle")), "".join(rng.sample(sorted(GLYPHS), 4))
    cx, r, raw = SIZE // 2 + rng.randint(-150, 150), rng.randint(160, 260), bytearray()
    for y in range(SIZE):
        row, dy = bytearray(ground * SIZE), y - 330
        if abs(dy) <= r:
            half = {"circle": int((r * r - dy * dy) ** 0.5), "square": r, "triangle": (dy + r) // 2}[shape]
            row[3 * (cx - half):3 * (cx + half)] = ink * (2 * half)
        if TOP - 40 <= y < TOP + 180:
            row[3 * (LEFT_X - 40):3 * (LEFT_X + 500)] = b"\xff" * 1620
            line = (y - TOP) // DOT
            for at in range(20 if 0 <= line < 7 else 0):
                if bytes.fromhex(GLYPHS[code[at // 5]])[at % 5] >> line & 1:
                    x = LEFT_X + (at + at // 5) * DOT
                    row[3 * x:3 * (x + DOT)] = bytes(3 * DOT)
        raw += b"\0" + row
    parts = ((b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)), (b"IDAT", zlib.compress(bytes(raw), 1)), (b"IEND", b""))
    return b"\x89PNG\r\n\x1a\n" + b"".join(
        struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d)) for t, d in parts), code


def post(port, path, body):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=1800)
    c.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    r = c.getresponse()
    if r.status != 200:
        raise RuntimeError(f"{path}: {r.status} {r.read()[:600]!r}")
    return r


def chat(port, body):
    """One streamed reply: the assistant message as a client sends it back, and its figures."""
    t0, first = time.perf_counter(), None
    out, text, thinking, calls = {"finish": None, "usage": {}, "timings": {}}, "", "", {}
    for line in post(port, "/v1/chat/completions", dict(body, stream=True, stream_options={"include_usage": True})):
        if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
            continue
        item = json.loads(line[5:])
        if item.get("error"):
            raise RuntimeError(f"stream: {item['error']}")
        out["usage"], out["timings"] = item.get("usage") or out["usage"], item.get("timings") or out["timings"]
        for choice in item.get("choices", ()):
            d = choice.get("delta") or {}
            if first is None and (d.get("content") or d.get("reasoning_content") or d.get("tool_calls")):
                first = time.perf_counter()
            text, thinking = text + (d.get("content") or ""), thinking + (d.get("reasoning_content") or "")
            for t in d.get("tool_calls") or ():
                call, f = calls.setdefault(t["index"], {"id": "", "name": "", "arguments": ""}), t.get("function") or {}
                call["id"], call["name"] = t.get("id") or call["id"], f.get("name") or call["name"]
                call["arguments"] += f.get("arguments") or ""
            out["finish"] = choice.get("finish_reason") or out["finish"]
    out["ttft_ms"] = round(1000 * ((first or time.perf_counter()) - t0), 1)
    out["message"] = {"role": "assistant", "content": text, **({"reasoning_content": thinking} if thinking else {}),
                      **({"tool_calls": [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}}
                                         for c in calls.values()]} if calls else {})}
    return out


TOOL = {"pictures": ("render_picture", "Renders one picture with the image model and returns it.", "step",
                     "what the next picture should show, two or three sentences"),
        "text": ("read_page", "Returns one page of the handbook.", "page", "what you want to find on this page, one sentence")}
ASK = {"pictures": "render_picture를 step 1부터 {n}까지 한 번에 하나씩 차례로 부르세요. 그림이 돌아올 때마다 배경색, 도형, 도형의 색, 그림에 적힌 "
                   "네 글자 코드를 한국어 세 문장 이상으로 설명하고, 같은 답 안에서 바로 다음 step을 부르세요. step {n}의 설명까지 끝나면 '모두 끝났습니다'라고 쓰세요.",
       "text": "read_page로 안내서를 1쪽부터 {n}쪽까지 한 번에 한 쪽씩 차례로 읽으세요. 쪽이 돌아올 때마다 내용을 한국어 세 문장 이상으로 요약하고 그 쪽의 "
               "marker를 적은 다음, 같은 답 안에서 바로 다음 쪽을 부르세요. {n}쪽의 요약까지 끝나면 '모두 끝났습니다'라고 쓰세요.",
       "mixed": "먼저 read_page로 안내서를 1쪽부터 {h}쪽까지 한 번에 한 쪽씩 읽으세요. 쪽이 돌아올 때마다 내용을 한국어 세 문장 이상으로 요약하고 그 쪽의 "
                "marker를 적은 다음, 같은 답 안에서 바로 다음 쪽을 부르세요. {h}쪽까지 요약하면 이어서 render_picture를 step 1부터 {r}까지 한 번에 하나씩 "
                "부르세요. 그림이 돌아올 때마다 배경색, 도형, 도형의 색, 네 글자 코드를 한국어 세 문장 이상으로 설명하고, 같은 답 안에서 바로 다음 step을 부르세요. "
                "step {r}의 설명까지 끝나면 '모두 끝났습니다'라고 쓰세요."}
RECALL = "지금까지 본 네 글자 코드(marker)를 모두, 본 순서대로 한 줄에 하나씩, 코드만 쓰세요."


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8097)
    p.add_argument("--kind", choices=("pictures", "text", "mixed"), required=True, help="mixed: half pages, then pictures")
    p.add_argument("--steps", type=int, required=True)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--corpus", required=True, help="a folder of .md files")
    p.add_argument("--start-chars", type=int, default=60000, help="characters of the corpus before the task")
    p.add_argument("--page-chars", type=int, default=5000)
    p.add_argument("--ban", default="", help="words, comma separated, that the model may not write as one token")
    p.add_argument("--log", required=True, help="the file the engine's lines go to")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    text = "\n\n".join(f.read_text(encoding="utf-8") for f in sorted(Path(a.corpus).rglob("*.md")))
    rng, at, seen = random.Random(a.seed), a.start_chars, Path(a.log).stat().st_size
    body = {"model": "x", "max_tokens": 6000, "seed": a.seed, "parallel_tool_calls": False, "tools": [{"type": "function", "function": {
        "name": name, "description": what, "parameters": {"type": "object", "required": [number, "note"], "properties": {
            number: {"type": "integer"}, "note": {"type": "string", "description": note}}}}}
        for kind, (name, what, number, note) in sorted(TOOL.items(), reverse=True) if a.kind in (kind, "mixed")]}
    if a.ban:
        ids = [json.loads(post(a.port, "/tokenize", {"content": s + w, "parse_special": False}).read())["tokens"]
               for w in a.ban.split(",") for s in ("", " ")]
        body["logit_bias"] = {str(i[0]): -100 for i in ids if len(i) == 1}
        print("banned ids:", *body["logit_bias"])
    messages = [{"role": "user", "content": f"<handbook>\n{text[:at]}\n</handbook>\n\n" + ASK[a.kind].format(n=a.steps, h=a.steps // 2, r=a.steps - a.steps // 2)}]
    codes, turns, held = [], [], 0

    def turn(kind, messages):
        nonlocal held, seen
        r = chat(a.port, dict(body, messages=messages))
        with open(a.log, "rb") as f:
            f.seek(seen)
            lines = f.read()
        seen += len(lines)
        u = r["usage"]
        prompt, reused, wrote = u["prompt_tokens"], u["prompt_tokens_details"]["cached_tokens"], u["completion_tokens"]
        row = {"turn": len(turns), "kind": kind, "prompt": prompt, "reused": reused, "read": prompt - reused, "new": prompt - held,
               "again": max(0, held - reused), "ttft_ms": r["ttft_ms"], "wrote": wrote, "thought": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"), "finish": r["finish"], "timings": r["timings"],
               "log": [x.strip() for x in lines.replace(b"\0", b"").decode("utf-8", "replace").splitlines() if any(m in x for m in MARKS)]}
        turns.append(row)
        held = prompt + wrote
        print("{turn:3d} {kind:14s} prompt {prompt:7d} reused {reused:7d} read {read:6d} (new {new:6d}, again {again:6d}) first token "
              "{ttft_ms:8.1f} ms wrote {wrote:5d} {finish}".format(**row), *[w for w, m in (("KEPT", KEPT), ("LEFT", LEFT)) if any(m in x for x in row["log"])], flush=True)
        messages.append(r["message"])
        return r["message"]

    kind, silent = "start", 0
    while True:
        calls = turn(kind, messages).get("tool_calls", ())
        if len(codes) >= a.steps or silent > 5:
            break
        kind = calls[0]["function"]["name"] if calls else "go on"
        if not calls:
            silent += 1
            messages.append({"role": "user", "content": "계속하세요. 다음 번호를 도구로 부르세요."})
        for call in calls:
            name = call["function"]["name"]
            if name == "render_picture":
                png, code = picture(rng)
                result = [{"type": "text", "text": f"step {len(codes) + 1}: done, seed {rng.randint(1, 10**9)}"},
                          {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()}}]
            else:
                code, page, at = "".join(rng.sample(sorted(GLYPHS), 4)), text[at:at + a.page_chars], at + a.page_chars
                result = f"page {len(codes) + 1}\n{page[:2000]}\nmarker: {code}\n{page[2000:]}"
            codes.append(code)
            messages.append({"role": "tool", "tool_call_id": call["id"], "name": name, "content": result})
    later = turns[1:]
    if messages[-1].get("tool_calls"):   # a call past the last step
        messages += [{"role": "tool", "tool_call_id": c["id"], "name": c["function"]["name"], "content": "no more steps"} for c in messages[-1]["tool_calls"]]
    messages.append({"role": "user", "content": RECALL})
    warm = re.findall("[A-Z0-9]{4}", turn("recall", messages)["content"])
    other = [dict(messages[0], content="(second reading)\n" + messages[0]["content"])] + messages[1:-1]
    cold = re.findall("[A-Z0-9]{4}", turn("cold", other)["content"])   # another start: nothing held meets it
    total = {"kind": a.kind, "seed": a.seed, "banned": a.ban, "turns": len(turns) - 2, "read": sum(x["read"] for x in later),
             "again": sum(x["again"] for x in later), "turns_again": sum(x["again"] > 16 for x in later), "wrote": sum(x["wrote"] for x in later), "thought": sum(x["thought"] or 0 for x in later),
             "ttft_ms_mean": round(sum(x["ttft_ms"] for x in later) / len(later), 1), "ttft_ms_worst": max(x["ttft_ms"] for x in later),
             "cold_prompt": turns[-1]["prompt"], "cold_ms": turns[-1]["ttft_ms"], "codes": len(codes), "warm_right": sum(map(str.__eq__, warm, codes)),
             "cold_right": sum(map(str.__eq__, cold, codes)), "kept": sum(KEPT in y for x in turns for y in x["log"]),
             "left": sum(LEFT in y for x in turns for y in x["log"])}
    said = [m if isinstance(m["content"], str) else dict(m, content="(picture)") for m in messages]
    Path(a.out).write_text(json.dumps({"total": total, "turns": turns, "codes": codes, "warm": warm, "cold": cold, "messages": said}, indent=1), encoding="utf-8")
    print("TOTAL", json.dumps(total))


if __name__ == "__main__":
    main()
