"""Check for the '~50% win rate' support claim: the sampled players' win rates by mode and opponent type.
Writes results/winrates.txt."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table
from crapi import RES_DIR

OUT = []
def P(s):
    OUT.append(s); print(s)

P("# Win rates of the sampled players (draws excluded)")
c = read_table("claims_battles")
c = c[c.result != 0.5]
P("ladder (main Trophy Road): n=%d win=%.3f | vs humans %.3f (n=%d) | vs bots %.3f (n=%d)" % (
    len(c), c.result.mean(), c[c.bot == 0].result.mean(), int((c.bot == 0).sum()),
    c[c.bot == 1].result.mean(), int((c.bot == 1).sum())))
r = read_table("ranked_battles")
r = r[~r.dup & (r.result != 0.5)]
for mode, g in r.groupby("mode"):
    by = g.groupby((g.o_bot == 1).rename("bot"))["result"]
    P("ranked %s: n=%d win=%.3f | %s" % (mode, len(g), g.result.mean(),
      " | ".join("%s %.3f (n=%d)" % ("vs bots" if k else "vs humans/unknown", v, n)
                 for (k, v), n in zip(by.mean().items(), by.size()))))
open(os.path.join(RES_DIR, "winrates.txt"), "w", encoding="utf-8").write("\n".join(OUT) + "\n")
