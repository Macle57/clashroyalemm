"""Pure counter effects: archetype-pair interaction terms (matchup minus the two archetypes' overall strengths),
fold-averaged from data/matchup_params.json/.npz, with the spread across the 5 cross-fitting folds.
Writes results/matchup_interactions.txt."""
import os, sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, read_params
from matchup_common import DATA, RES, sigmoid

p = read_params()
A = p["archs"]; F = p["folds"]; K = len(A)
M = np.stack([F[k]["arch_L"] - (F[k]["arch_s"][:, None] - F[k]["arch_s"][None, :]) for k in F])
b = read_table("matchup_base")
hb = b[b.bot == 0]
cnt = pd.crosstab(hb.fa, hb.oa).reindex(index=A, columns=A).fillna(0).values
cnt = cnt + cnt.T
out = ["# Archetype-pair interaction (counter) terms, human-vs-human, logit and pp around 50%",
       "Fold mean [min..max over 5 folds]; positive = row archetype gains beyond the two archetypes' overall strengths.", ""]
iu = np.triu_indices(K, 1)
rows = []
for i, j in zip(*iu):
    v = M[:, i, j]
    rows.append((abs(v.mean()), A[i], A[j], v.mean(), v.min(), v.max(), int(cnt[i, j])))
rows.sort(reverse=True)
for _, a, c, m, lo, hi, n in rows[:25]:
    if m < 0:
        a, c, m, lo, hi = c, a, -m, -hi, -lo
    out.append("  %-28s vs %-28s %+.3f [%+.3f..%+.3f] (~%+.1f pp)  n_human=%d" % (a, c, m, lo, hi, 100 * (sigmoid(m) - 0.5), n))
out.append("")
out.append("SD of interaction terms over pairs: %.3f logit; share of pairs whose sign agrees in all 5 folds: %.2f" % (
    M.mean(0)[iu].std(), np.mean([(np.sign(M[:, i, j]) == np.sign(M[:, i, j].mean())).all() for i, j in zip(*iu)])))
open(os.path.join(RES, "matchup_interactions.txt"), "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out))
