"""Print non-empty columns of the row(s) whose first cell equals NAME. Usage: python -I row.py file.csv NAME"""
import csv
import sys

with open(sys.argv[1], newline="", encoding="utf-8", errors="replace") as f:
    rows = list(csv.reader(f))
hdr = rows[0]
for r in rows[2:]:
    if r and r[0] == sys.argv[2]:
        print({h: v for h, v in zip(hdr, r) if v})
