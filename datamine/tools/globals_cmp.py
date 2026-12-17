"""Compare globals.csv across decoded versions.
Usage: python -I globals_cmp.py <decoded_root> <verA> <verB> [...]   (prints selected keys + full diff A->last)
"""
import csv
import os
import re
import sys

root = sys.argv[1]
vers = sys.argv[2:]
KW = re.compile(r"K_FACTOR|GATE|TROPH|MATCHMAK|BOT|(^|_)AI(_|$)|NPC|ELO|STREAK|LOSE|LOSS|CARD_LEVEL|PROTECTION|RANKED|KING_LEVEL|MINIMUM_CHANGE|TARGET_SCORE|MINIMUM_SCORE|SEASON_RESET", re.I)


def load(v):
    p = os.path.join(root, v, "csv_logic", "globals.csv")
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    d, cur = {}, None
    for r in rows[2:]:
        if r and r[0]:
            cur = r[0]
            d[cur] = [r[1:]]
        elif cur:
            d[cur].append(r[1:])
    return d


def fmt(rows):
    # collapse each row to its non-empty cells with column index
    out = []
    for r in rows:
        out.append(",".join(r).rstrip(","))
    return " / ".join(out)


data = {v: load(v) for v in vers}
keys = sorted(set().union(*[set(d) for d in data.values()]))
print("== keyword rows across versions ==")
for k in keys:
    if not KW.search(k):
        continue
    vals = [fmt(data[v][k]) if k in data[v] else "<absent>" for v in vers]
    flag = "" if len(set(vals)) == 1 else "   <-- CHANGED"
    print(f"{k}: " + " | ".join(f"{v}={x}" for v, x in zip(vers, vals)) + flag)
print()
print(f"== all differences {vers[0]} -> {vers[-1]} ==")
a, b = data[vers[0]], data[vers[-1]]
for k in sorted(set(a) | set(b)):
    va = fmt(a[k]) if k in a else "<absent>"
    vb = fmt(b[k]) if k in b else "<absent>"
    if va != vb:
        print(f"{k}: {va}  ->  {vb}")
