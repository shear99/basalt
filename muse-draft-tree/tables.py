#!/usr/bin/env python3
"""tables.py FOLDER... - the tables of the edit runs, from their JSON files.

For every set, in run order: tok/s of small edits / whole functions / whole files, all tokens of a group over all of its
time. Then the change of the means (with its standard error where a build has more than two runs), whether every request
got the same reply in all runs, the sha256 of the list of the `reply` fields, the calls that did what was asked, and the
commits that the servers named."""
import hashlib, json, pathlib, re, statistics, sys


def error(v):
    return statistics.stdev(v) / len(v) ** 0.5 / statistics.mean(v)


for folder in map(pathlib.Path, sys.argv[1:]):
    sets = {}
    for f in folder.glob("*.json"):
        if m := re.fullmatch(r"(?:fresh_)?(\d+)_?([A-Z])_(.+)", f.stem):
            sets.setdefault(m[3], []).append((int(m[1]), m[2], json.loads(f.read_text(encoding="utf-8"))))
    print(f"== {folder.name}")
    for name, runs in sorted(sets.items()):
        runs.sort(key=lambda r: r[0])
        speed, cells = {"N": [], "A": []}, []
        for _, build, j in runs:
            groups = [[r for r in j["rows"] if r["group"] == g and r["ms"]] for g in ("small", "block", "file")]
            speed[build].append([1e3 * sum(r["tokens"] for r in g) / sum(r["ms"] for r in g) for g in groups])
            cells.append(build + " " + "/".join(f"{v:.1f}" for v in speed[build][-1]))
        print(f"{name}\n  " + "  ".join(cells))
        changes = []
        for group, n, a in zip(("small", "function", "file"), zip(*speed["N"]), zip(*speed["A"])):
            ratio = statistics.mean(a) / statistics.mean(n)
            changes.append(f"{group} {statistics.mean(n):.1f} -> {statistics.mean(a):.1f} ({100 * (ratio - 1):+.1f}%" +
                           (f" +- {100 * ratio * (error(n) ** 2 + error(a) ** 2) ** 0.5:.1f}" if min(len(n), len(a)) > 2 else "") + ")")
        print("  " + "  ".join(changes))
        replies = [[r["reply"] for r in j["rows"]] for _, _, j in runs]
        same = "the same in all runs" if all(r == replies[0] for r in replies) else "NOT THE SAME"
        commits = {b: sorted({str((j.get("build") or {}).get("commit")) for _, x, j in runs if x == b}) for b in "NA"}
        print(f"  {len(replies[0])} replies, {same}, sha256 {hashlib.sha256(' '.join(replies[0]).encode()).hexdigest()[:16]}; "
              f"right {'/'.join(str(sum(bool(r['right']) for r in j['rows'])) for _, _, j in runs)}; "
              f"commits N {', '.join(commits['N'])}, A {', '.join(commits['A'])}")
