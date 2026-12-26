#!/usr/bin/env python3
"""draftlog.py LOG [REQUESTS_PER_SET] - what the copies of each request did, from the draft log of the test build.

A line per request: its windows, the copies that ran, the wide ones among them (more than 16 rows), the copies behind a
match of 24 tokens or more and those of them that broke off, the copies behind 8 or more that parted from the drafter's
tree and did not run, and the rate the policy expected of matches of 24 or more. That is its second window's: the first
runs on another path, with a policy of its own. Then each long copy that broke off: rows, drafts kept, match, whether it
parted from the tree, and that rate before it and before the next window."""
import re, sys

per = int(sys.argv[2]) if len(sys.argv) > 2 else 28
W = re.compile(r"W (\d+) (\d+) (\d) \S+ \S+ \S+ match=(\d+) k=(\d+) parts=(\d) rate24=([\d.]+)")
reqs, other = [], 0
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if line.startswith("R "):
        reqs.append([])
    elif (m := W.match(line)) and reqs:
        reqs[-1].append(tuple(map(float, m.groups())))
    elif not line.startswith("K "):
        other += 1
print(f"{len(reqs)} requests, {sum(map(len, reqs))} windows, {other} other lines")
print("  set request windows copies wide wide_kept long long_broken left_to_tree  rate24")
for q, r in enumerate(reqs):
    copies = [w for w in r if w[2]]
    wide = [w for w in copies if w[0] > 16]
    long = [w for w in copies if w[3] >= 24]
    broken = [w for w in long if w[1] < w[0] - 1]
    tree = [w for w in r if not w[2] and w[5] and w[3] >= 8]
    if r:
        print(f"{q // per + 1:5d} {q % per + 1:7d} {len(r):7d} {len(copies):6d} {len(wide):4d} {sum(w[1] == w[0] - 1 for w in wide):9d} "
              f"{len(long):4d} {len(broken):11d} {len(tree):12d}  {r[min(1, len(r) - 1)][6]:.4f}")
print("copies behind a match of 24 or more that broke off:")
print("  set request rows kept match parts  rate24 before, after")
later = [(q, w) for q, r in enumerate(reqs) for w in r[1:]]   # without the first windows
for (q, (rows, kept, copy, match, k, parts, rate)), (_, after) in zip(later, later[1:] + [(0, (0,) * 6 + (float("nan"),))]):
    if copy and kept < rows - 1 and match >= 24:
        print(f"{q // per + 1:5d} {q % per + 1:7d} {rows:4.0f} {kept:4.0f} {match:5.0f} {parts:5.0f}  {rate:.4f} {after[6]:.4f}")
