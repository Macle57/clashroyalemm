"""Extra numbers quoted on the site that no other script writes. Needs the analyze outputs (claims_battles,
ranked_battles, matchup_base, matchup_scores, matchup_params).

1. Why the raw bot share goes back up after 7+ wins (where those streaks happen), and the bot share by previous opponent.
2. Bot share with none of the risk factors (high trophies, typical card levels, on a win streak).
3. Hard counters (card-model P(win) < 40%) actually met vs expected from random pairing, by streak.
4. Opponent card level minus the player's own, by streak, within the same player.
5. X-Bow vs Royal Recruits, and the most lopsided archetype matchups, among human-vs-human battles.
Writes results/site_numbers.txt.
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, read_params
from crapi import RES_DIR
from matchup_arch import archetype
from matchup_streak import Scorer, excess_from, codes
from ranked_analyze import fe_ols

OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s, flush=True)


def wilson(k, n):
    p, z = k / n, 1.959964
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (c - h), 100 * (c + h)


def share(k, n):
    return "%.1f%% [%.1f-%.1f] (%d/%d)" % ((100 * k / n,) + wilson(k, n) + (k, n))


CATS = ["W5+", "W4", "W3", "W2", "W1", "L1", "L2", "L3", "L4", "L5+"]
def cat5(s):
    return ("W" if s > 0 else "L") + ("5+" if abs(s) >= 5 else str(int(abs(s))))


def streaks_and_baseline():
    c = read_table("claims_battles")
    c = c[c.streak_len.notna() & c.streak_sign.isin(["W", "L"])]
    w7 = c[(c.streak_sign == "W") & (c.streak_len >= 7)]
    P("## 1. After 7+ wins")
    P("Bot share after 7+ wins:", share(int(w7.bot.sum()), len(w7)))
    P("Share of these battles under 1,000 trophies: %.1f%% (all battles with a known streak: %.1f%%)" % (
        100 * (w7.band == 0).mean(), 100 * (c.band == 0).mean()))
    for name, m in [("under 1,000 trophies", w7.band == 0), ("1,000 trophies and up", w7.band > 0),
                    ("7,000 trophies and up", w7.band >= 7)]:
        P("  bot share after 7+ wins, %s: %s" % (name, share(int(w7.bot[m].sum()), int(m.sum()))))
    for name, v in [("a bot", 1), ("a human", 0)]:
        g = c[c.prev_bot == v]
        P("Bot share when the previous opponent was %s: %s" % (name, share(int(g.bot.sum()), len(g))))
    P("\n## 2. No risk factor: 7,000+ trophies, card levels within 0.75 of typical")
    q = c[(c.band >= 7) & (c.delta.abs() <= .75)]
    for name, m in [("after 1 or more wins", q.streak_sign == "W"), ("after 3 or more wins", (q.streak_sign == "W") & (q.streak_len >= 3)),
                    ("after 1 loss", (q.streak_sign == "L") & (q.streak_len == 1))]:
        P("  %s: %s" % (name, share(int(q.bot[m].sum()), int(m.sum()))))


def hc_table(title, st, obs, ex, focal):
    d = pd.DataFrame({"c": [cat5(s) for s in st], "obs": obs, "ex": ex, "f": focal})
    P("\n%s: %d battles, %d players" % (title, len(d), d.f.nunique()))
    P("| streak | battles | hard counters met | expected if pairing ignores streaks |"); P("|---|---|---|---|")
    for k in CATS:
        g = d[d.c == k]
        if len(g):
            P("| %s | %d | %.1f%% | %.1f%% |" % (k, len(g), 100 * g.obs.mean(), 100 * (g.obs - g.ex).mean()))
    P("  overall hard-counter rate %.1f%%" % (100 * d.obs.mean()))


def tup(cs):
    return [tuple(x[:3]) for x in cs]


def expected_hc(S, cell, excl, block=200_000):
    """Per battle: sum and count of the hard-counter flag over every opponent deck met in the same cell (as
    matchup_streak.cell_rowsums, for this one score and in small blocks to keep memory low)."""
    n = len(cell); rs = np.zeros(n); cnt = np.zeros(n)
    for idx in pd.Series(np.arange(n)).groupby(cell).indices.values():
        step = max(1, block // len(idx))
        for k in range(0, len(idx), step):
            part = idx[k:k + step]
            I = np.repeat(part, len(idx)); J = np.tile(idx, len(part))
            ok = ~excl(I, J); I, J = I[ok], J[ok]
            if len(I):
                rs += np.bincount(I, S.score_pairs(I, J)["hard_counter"], minlength=n)
                cnt += np.bincount(I, minlength=n)
    return rs, cnt


def hard_counters():
    P("\n## 3. Hard counters by streak, human opponents")
    params = read_params()
    # Trophy Road: same fold scores and cells as matchup_streak.py
    b = read_table("matchup_base")
    s = read_table("matchup_scores")
    foldcol = [x for x in s.columns if x.startswith("fold")][0]
    b = b.merge(s[["focal", "bkey", foldcol]].rename(columns={foldcol: "fold"}), on=["focal", "bkey"], how="inner", validate="one_to_one")
    b["f_cards"] = b.f_cards.map(tup); b["o_cards"] = b.o_cards.map(tup)
    S = Scorer(b, params); sc = S.score()["hard_counter"]
    f = b.focal.values; o = b.o_tag.values
    cell = codes(list(zip(b.bot.astype(int), b.tbin, b.blk12)))
    excl = lambda I, J: (o[J] == f[I]) | ((f[J] == f[I]) & (J != I))
    rs, cnt = expected_hc(S, cell, excl)
    ex = excess_from(sc, rs, cnt, True)
    m = (b.bot == 0).values & b.streak.notna().values & (cnt >= 2)
    hc_table("Trophy Road", b.streak.values[m], sc[m], ex[m], f[m])
    # Path of Legends: same setup as matchup_ranked.py
    r = read_table("ranked_battles")
    F = params["folds"]
    pa = dict(params); pa["folds"] = {0: {k: np.mean([F[i][k] for i in range(len(F))], axis=0) for k in F[0]}}
    archs = set(params["archs"])
    r = r[~r.dup & ~r.is_referrer_battle & (r.result != 0.5) & (r["mode"] == "pol") & r.o_bot.notna()].copy()
    r["f_cards"] = r.f_cards.map(tup); r["o_cards"] = r.o_cards.map(tup)
    r["f_names"] = r.f_cards.map(lambda cs: [x[0] for x in cs]); r["o_names"] = r.o_cards.map(lambda cs: [x[0] for x in cs])
    r = r[(r.f_names.map(len) == 8) & (r.o_names.map(len) == 8)].copy()
    r["fa_raw"] = [archetype(a, e) for a, e in zip(r.f_names, r.f_elixir)]
    r["oa_raw"] = [archetype(a, e) for a, e in zip(r.o_names, r.o_elixir)]
    r["fa"] = r.fa_raw.where(r.fa_raw.isin(archs), "Other"); r["oa"] = r.oa_raw.where(r.oa_raw.isin(archs), "Other")
    r["fold"] = 0
    r["streak"] = np.where(~r.streak_censored.astype(bool) & r.streak_signed.notna() & (r.streak_signed != 0),
                           r.streak_signed.clip(-5, 5), np.nan)
    r = r.sort_values(["focal", "t"]).reset_index(drop=True)
    S = Scorer(r, pa); sc = S.score()["hard_counter"]
    f2 = r.focal.values; o2 = r.o_tag.values
    cell = codes(list(zip(r.league.values, (r.t // 86400).astype(int).values)))
    excl = lambda I, J: (o2[J] == f2[I]) | ((f2[J] == f2[I]) & (J != I))
    rs, cnt = expected_hc(S, cell, excl)
    ex = excess_from(sc, rs, cnt, True)
    m = r.streak.notna().values & (cnt >= 2)
    hc_table("Path of Legends", r.streak.values[m], sc[m], ex[m], f2[m])


def card_levels():
    P("\n## 4. Opponent average card level minus own, vs the same player's battles after 1 win (human opponents)")
    c = read_table("claims_battles")
    c = c[(c.bot == 0) & c.streak_len.notna() & c.streak_sign.isin(["W", "L"])].copy()
    s = np.where(c.streak_sign == "W", 1, -1) * c.streak_len
    r = read_table("ranked_battles")
    r = r[~r.dup & ~r.is_referrer_battle & (r["mode"] == "pol") & ~r.streak_censored.astype(bool) & r.streak_signed.notna() & (r.streak_signed != 0)].copy()
    names = lambda v: ["W5+" if x >= 5 else "W3-4" if x >= 3 else "W2" if x == 2 else "W1" if x == 1 else
                       "L1" if x == -1 else "L2" if x == -2 else "L3-4" if x >= -4 else "L5+" for x in v]
    c["streak_cat"] = names(s); r["streak_cat"] = names(r.streak_signed)
    c["ld"] = c.o_avg_lvl - c.f_avg_lvl; r["ld"] = r.o_avg_lvl - r.f_avg_lvl
    c["ctl"] = (c.f_start // 500).fillna(-1).astype(int); r["ctl"] = r.league
    for title, d in [("Trophy Road (player and 500-trophy band held fixed)", c), ("Path of Legends (player and league held fixed)", r)]:
        t, n, k = fe_ols(d, "ld", ctrl=["ctl"])
        P("%s: %d battles, %d players" % (title, n, k))
        P("  " + "; ".join("%s %+.3f [%+.3f, %+.3f]" % (i, v.coef, v.lo, v.hi) for i, v in t.iterrows()))


def matchups():
    P("\n## 5. Matchups between humans: Trophy Road, Path of Legends and Seasonal")
    b = read_table("matchup_base"); b = b[b.bot == 0]
    r = read_table("ranked_battles")
    r = r[~r.dup & ~r.is_referrer_battle & (r.result != 0.5) & r["mode"].isin(["pol", "seasonal"]) & (r.o_bot == 0)]
    rows = {}
    cols = ["battleTime", "f_tag", "o_tag", "f_cards", "o_cards", "f_elixir", "o_elixir", "f_avg_lvl", "o_avg_lvl", "result"]
    d = pd.concat([b[cols], r[cols]], ignore_index=True)
    d["pair"] = [t + "|" + "|".join(sorted((x, y))) for t, x, y in zip(d.battleTime, d.f_tag, d.o_tag)]
    d = d.drop_duplicates("pair")
    d["fs"] = [frozenset(x[0] for x in k) for k in d.f_cards]; d["os"] = [frozenset(x[0] for x in k) for k in d.o_cards]
    P("%d battles; %d with average card levels within 0.5" % (len(d), ((d.f_avg_lvl - d.o_avg_lvl).abs() <= .5).sum()))

    def versus(A, B, sub):
        k = n = 0
        for f, o, fe, oe, w in zip(sub.fs, sub.os, sub.f_elixir, sub.o_elixir, sub.result):
            if A(f, fe) and B(o, oe): n += 1; k += w == 1
            elif A(o, oe) and B(f, fe): n += 1; k += w == 0
        return k, n
    rec = lambda s, e: "Royal Recruits" in s and "X-Bow" not in s
    even = d[(d.f_avg_lvl - d.o_avg_lvl).abs() <= .5]
    for name, B in [("any X-Bow deck", lambda s, e: "X-Bow" in s and "Royal Recruits" not in s),
                    ("X-Bow cycle, average elixir up to 3.3", lambda s, e: "X-Bow" in s and "Royal Recruits" not in s and e <= 3.3),
                    ("X-Bow cycle, average elixir up to 3.05", lambda s, e: "X-Bow" in s and "Royal Recruits" not in s and e <= 3.05)]:
        P("  Royal Recruits beat %s: %s | card levels within 0.5: %s" % (name, share(*versus(rec, B, d)), share(*versus(rec, B, even))))
    e = even.copy()
    e["fa"] = [archetype(list(s), x) for s, x in zip(e.fs, e.f_elixir)]; e["oa"] = [archetype(list(s), x) for s, x in zip(e.os, e.o_elixir)]
    e = e[(e.fa != e.oa)]
    a = np.where(e.fa < e.oa, e.fa, e.oa); z = np.where(e.fa < e.oa, e.oa, e.fa)
    win = np.where(e.fa < e.oa, e.result == 1, e.result == 0)
    g = pd.DataFrame({"a": a, "z": z, "w": win}).groupby(["a", "z"]).w.agg(["sum", "size"]).reset_index()
    g = g[g["size"] >= 100].copy(); g["p"] = g["sum"] / g["size"]
    g["lead"] = (g.p - .5).abs(); g = g.sort_values("lead", ascending=False)
    P("Most lopsided archetype matchups (card levels within 0.5, at least 100 battles, %d pairs):" % len(g))
    for x in g.head(16).itertuples():
        hi, lo, k = (x.a, x.z, x.sum) if x.p >= .5 else (x.z, x.a, x.size - x.sum)
        P("  %s beats %s: %s" % (hi, lo, share(int(k), int(x.size))))


if __name__ == "__main__":
    P("# Extra numbers quoted on the site\n")
    streaks_and_baseline(); hard_counters(); card_levels(); matchups()
    open(os.path.join(RES_DIR, "site_numbers.txt"), "w", encoding="utf-8").write("\n".join(OUT) + "\n")
