"""Task 3c: the streak -> matchup test on ranked modes (data/ranked_battles.parquet from the ranked crawler).

Path of Legends (pathOfLegend) and Seasonal Trophy Road (trail + Ladder, 14k+) separately.
Decks are scored with the LADDER matchup models (fold-averaged parameters; these battles were never used to fit them).
Test = 'excess' design of matchup_streak.py: score vs the actual opponent minus the mean score of the same player's
deck against the opponents met by OTHER sample players in the same cell (PoL: league x 24-h block; seasonal:
opponent type x 200-trophy bin x 24-h block); dose-response on the uncensored preceding streak in that mode, cluster SE
by player, and a within-cell permutation null.
Writes results/matchup_ranked.txt.
"""
import os, sys, pickle, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, read_params, table_path
from matchup_common import DATA, RES, MIN_ARCH
from matchup_arch import archetype
from matchup_streak import Scorer, cell_rowsums, excess_from, ols_cluster, codes, pval, PAIR_KEYS

OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s, flush=True)

NPERM = int(os.environ.get("NPERM", 2000))
KEYS = ["card", "card_int", "arch", "rule", "opp_str", "hard_counter", "hard_fav"]


def main():
    t0 = time.time()
    path = table_path("ranked_battles")
    if not os.path.exists(path):
        P("ranked_battles.parquet not available"); return
    r = read_table("ranked_battles")
    P("# Streak vs expected matchup in ranked modes")
    P("Source: data/ranked_battles.parquet, %d rows (final ranked crawl)." % len(r))
    params = read_params()
    F = params["folds"]; nf = len(F)
    avg = {k: np.mean([F[f][k] for f in range(nf)], axis=0) for k in F[0]}
    pa = dict(params); pa["folds"] = {0: avg}
    archs = set(params["archs"])
    r = r[~r.dup & ~r.is_referrer_battle & (r.result != 0.5) & r["mode"].isin(["pol", "seasonal"])].copy()
    r = r[r.o_bot.notna()].copy()
    r["bot"] = r.o_bot.astype(int)
    r["f_cards"] = r.f_cards.map(lambda cs: [tuple(x[:3]) for x in cs])   # (name, evolutionLevel, level)
    r["o_cards"] = r.o_cards.map(lambda cs: [tuple(x[:3]) for x in cs])
    r["f_names"] = r.f_cards.map(lambda cs: [x[0] for x in cs]); r["o_names"] = r.o_cards.map(lambda cs: [x[0] for x in cs])
    r = r[(r.f_names.map(len) == 8) & (r.o_names.map(len) == 8)].copy()
    r["fa_raw"] = [archetype(nm, e) for nm, e in zip(r.f_names, r.f_elixir)]
    r["oa_raw"] = [archetype(nm, e) for nm, e in zip(r.o_names, r.o_elixir)]
    r["fa"] = r.fa_raw.where(r.fa_raw.isin(archs), "Other"); r["oa"] = r.oa_raw.where(r.oa_raw.isin(archs), "Other")
    r["fold"] = 0
    r["streak"] = np.where(~r.streak_censored.astype(bool) & r.streak_signed.notna() & (r.streak_signed != 0),
                           r.streak_signed.clip(-5, 5), np.nan)
    r = r.sort_values(["focal", "t"]).reset_index(drop=True)
    S = Scorer(r, pa)
    obs = S.score()
    n = len(r); focal = r.focal.values; otag = r.o_tag.values
    excl = lambda I, J: (otag[J] == focal[I]) | ((focal[J] == focal[I]) & (J != I))
    blk = (r.t // 86400).astype(int).values
    for mode in ["pol", "seasonal"]:
        m = (r["mode"] == mode).values
        P("\n" + "=" * 90)
        P("## %s: %d battles, %d players, bot opponents %d" % ({"pol": "Path of Legends", "seasonal": "Seasonal Trophy Road (14k+)"}[mode],
          m.sum(), r.focal[m].nunique(), int(r.bot[m].sum())))
        if mode == "pol":
            cell = codes(list(zip(np.where(m, 1, 0), r.league.values, r.bot.values, blk)))
            P("Cells: league x opponent type x 24-h block")
        else:
            cell = codes(list(zip(np.where(m, 1, 0), r.bot.values, (r.f_start.fillna(0) // 200).astype(int).values, blk)))
            P("Cells: opponent type x 200-trophy bin x 24-h block")
        rs, cnt = cell_rowsums(S, cell, m, excl)
        EX = {k: excess_from(obs[k], rs[k], cnt, True) for k in KEYS}
        for tv, tn in [(0, "human"), (1, "bot")]:
            idx = np.where(m & (r.bot.values == tv) & ~np.isnan(r.streak.values) & (cnt >= 2))[0]
            if len(idx) < 100:
                P("  %s opponents: only %d usable battles, skipped" % (tn, len(idx))); continue
            st = r.streak.values[idx]
            P("\n%s opponents: %d battles with an uncensored streak and >=1 comparison opponent; %d players; streaks: %s" % (
                tn, len(idx), len(np.unique(focal[idx])), pd.Series(st).value_counts().sort_index().to_dict()))
            X = np.column_stack([np.ones(len(idx)), st]); AX = np.linalg.pinv(X)
            hi = st >= 3; lo = st <= -3
            # observed: slope with cluster SE, W3+ minus L3+ difference
            rows = []
            for k in KEYS:
                y = EX[k][idx]
                be, se, _ = ols_cluster(y, X, codes(focal[idx]))
                D = np.column_stack([lo, hi, ~(lo | hi)]).astype(float)
                bd, sd, V = ols_cluster(y, D, codes(focal[idx]))
                rows.append((k, be[1], se[1], bd[1] - bd[0], np.sqrt(V[0, 0] + V[1, 1] - 2 * V[0, 1]), y.mean()))
            # permutation within cells
            base_order = np.argsort(cell, kind="stable"); csz = np.bincount(cell); cst = np.r_[0, np.cumsum(csz)[:-1]]
            ar = np.arange(n); rng = np.random.default_rng(11)
            NUL = {k: np.zeros(NPERM) for k in KEYS}
            for p_ in range(NPERM):
                order = np.lexsort((rng.random(n), cell)); perm = np.empty(n, int); perm[base_order] = order
                for _ in range(20):
                    coll = ((focal[perm] == focal) & (perm != ar)) | (otag[perm] == focal)
                    if not coll.any(): break
                    ci = cell[coll]; perm[coll] = base_order[cst[ci] + (rng.random(coll.sum()) * csz[ci]).astype(int)]
                xp = S.score(perm)
                for k in KEYS:
                    NUL[k][p_] = (AX @ excess_from(xp[k], rs[k], cnt, True)[idx])[1]
            P("| score | slope per streak step (cluster SE) | permutation p | W3+ minus L3+ (SE) | mean excess |"); P("|---|---|---|---|---|")
            for k, sl, sse, con, cse, mu in rows:
                P("| %s | %+.4f (%.4f) | %.3f | %+.3f (%.3f) | %+.4f |" % (k, sl, sse, pval(sl, NUL[k]), con, cse, mu))
            P("  MDE (80%% power) for the card slope: %.3f pp per step = %.2f pp from L5+ to W5+" % (2.8 * NUL["card"].std(), 28 * NUL["card"].std()))
    P("\nTotal runtime %.0fs" % (time.time() - t0))
    open(os.path.join(RES, "matchup_ranked.txt"), "w", encoding="utf-8").write("\n".join(OUT))


if __name__ == "__main__":
    main()
