"""Test the reel's claims 1-6 on main Trophy Road ladder battles, using the validated bot labels.
Writes results/claims.txt."""
import os, sys, csv
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, write_table
from crapi import DATA_DIR, RES_DIR, DATAMINE_DIR
from analyze_bots import wilson, fmt_ci

DATA = DATA_DIR; RES = RES_DIR
# arenas.csv rows from client build 17.456.261206 (see datamine/README.md)
ARENAS_CSV = os.path.join(DATAMINE_DIR, "cited", "arenas_required_king_level.csv")
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s)

def arena_table():
    rows = list(csv.DictReader(open(ARENAS_CSV, encoding="utf-8")))
    t = []
    for r in rows:
        if r["IsInUse"] == "TRUE" and r["TrophyRoad"] == "Default" and r["RequiredKingLevel"]:
            t.append((int(r["TrophyLimit"]), int(r["RequiredKingLevel"]), r["Name"]))
    t.append((0, 0, "Arena1"))
    return sorted(t)

ARENAS = arena_table()
def req_kt(trophies):
    req = 0
    for lim, kt, _ in ARENAS:
        if trophies >= lim:
            req = kt
    return req

def rate_table(df, by, col="bot"):
    g = df.groupby(by, observed=True)[col].agg(["sum", "count"])
    return g

def std_rate(df, group, col="bot", strata="band"):
    """Direct standardisation of a rate to the overall strata distribution."""
    w = df[strata].value_counts(normalize=True)
    out = {}
    for k, g in df.groupby(group, observed=True):
        r = g.groupby(strata)[col].mean()
        ww = w[r.index]; out[k] = (r * ww).sum() / ww.sum()
    return pd.Series(out)

def logit(df, ycol, xcols):
    from sklearn.linear_model import LogisticRegression
    X = pd.get_dummies(df[xcols].astype(str), drop_first=True).astype(float)
    m = LogisticRegression(max_iter=2000, C=1e4).fit(X, df[ycol])
    return pd.Series(np.exp(m.coef_[0]), index=X.columns)

def main():
    b = read_table("battles")
    lab = read_table("labels").set_index("o_tag")
    foc = read_table("focal").set_index("tag")
    b["label"] = b.o_tag.map(lab.label)
    b["bot"] = (b.label == "bot").astype(float)
    b["f_start"] = b.f_start.fillna(0); b["o_start"] = b.o_start.fillna(0)
    b["band"] = (b.f_start // 1000).clip(upper=13).astype(int)

    # ---- streak features computed on each focal's full ladder sequence (before dedup)
    b = b.sort_values(["focal", "t"]).reset_index(drop=True)
    streak_len, streak_sign, prev_bot = [], [], []
    for f, g in b.groupby("focal", sort=False):
        res = g.result.tolist(); bots = g.bot.tolist()
        for i in range(len(res)):
            prev_bot.append(bots[i - 1] if i > 0 else np.nan)
            if i == 0:
                streak_len.append(np.nan); streak_sign.append(None); continue
            last = res[i - 1]
            if last == 0.5:
                streak_len.append(0); streak_sign.append("D"); continue
            k = 0; j = i - 1
            while j >= 0 and res[j] == last:
                k += 1; j -= 1
            censored = (j < 0) and k < 7  # run reaches start of log -> true length unknown
            streak_len.append(np.nan if censored else min(k, 7))
            streak_sign.append("W" if last == 1 else "L")
    b["streak_len"] = streak_len; b["streak_sign"] = streak_sign; b["prev_bot"] = prev_bot

    b = b[~b.dup & ~b.is_referrer_battle & (b.label != "unknown") & b.label.notna()].copy()
    P("# Claims analysis (main Trophy Road ladder: type == 'PvP' and gameMode.name == 'Ladder')\n")
    P("Battles: %d (deduplicated, referrer battles of snowball players removed, opponent label known)" % len(b))
    P("Focal players: %d (%s); distinct opponents: %d" % (b.focal.nunique(),
      b.drop_duplicates("focal").entry.value_counts().to_dict(), b.o_tag.nunique()))
    P("Battle dates: %s .. %s" % (b.battleTime.min()[:8], b.battleTime.max()[:8]))

    # =================== Claim 1
    P("\n## Claim 1: share of ladder matches against bots")
    k, n = int(b.bot.sum()), len(b)
    P("Overall (raw, per battle): %s" % fmt_ci(k, n))
    pp = b.groupby("focal").bot.mean()
    P("Mean over players of each player's bot share: %.1f%% (n=%d players); median %.1f%%" % (100 * pp.mean(), len(pp), 100 * pp.median()))
    bw = b.groupby("band").bot.mean().mean()
    P("Equal weight per 1000-trophy band: %.1f%%" % (100 * bw))
    P("By focal's starting trophies:")
    P("| trophies | battles | bot share |"); P("|---|---|---|")
    for bd, g in b.groupby("band"):
        P("| %d-%d | %d | %s |" % (bd * 1000, bd * 1000 + 999, len(g), fmt_ci(int(g.bot.sum()), len(g))))
    P("By how the player entered the sample:")
    for e, g in b.groupby("entry"):
        P("  %s: %s, band-standardised %.1f%%" % (e, fmt_ci(int(g.bot.sum()), len(g)),
          100 * (g.groupby('band').bot.mean() * b.band.value_counts(normalize=True)).dropna().sum()
          / b.band.value_counts(normalize=True)[g.band.unique()].sum()))
    P("Focal win rate vs bots: %s; vs humans: %s" % (
        fmt_ci(int((b[b.bot == 1].result == 1).sum()), int((b.bot == 1).sum())),
        fmt_ci(int((b[b.bot == 0].result == 1).sum()), int((b.bot == 0).sum()))))
    bb = b[b.bot == 1]
    P("Bot side trophyChange (when focal wins): %s" % bb[bb.result == 1].o_change.describe().round(1).to_dict())
    P("Bot side trophyChange (when focal loses): %s" % bb[bb.result == 0].o_change.describe().round(1).to_dict())
    P("Starting trophies identical to the focal player's: bots %.1f%%, humans %.1f%%" % (
        100 * (bb.f_start == bb.o_start).mean(), 100 * (b[b.bot == 0].f_start == b[b.bot == 0].o_start).mean()))
    P("Opponent deck level minus focal deck level (normalised levels): bots mean %.2f (sd %.2f), humans mean %.2f (sd %.2f)" % (
        (bb.o_avg_lvl - bb.f_avg_lvl).mean(), (bb.o_avg_lvl - bb.f_avg_lvl).std(),
        (b[b.bot == 0].o_avg_lvl - b[b.bot == 0].f_avg_lvl).mean(), (b[b.bot == 0].o_avg_lvl - b[b.bot == 0].f_avg_lvl).std()))
    P("Bot share by previous opponent type: after a bot %s; after a human %s" % (
        fmt_ci(int(b[b.prev_bot == 1].bot.sum()), int((b.prev_bot == 1).sum())),
        fmt_ci(int(b[b.prev_bot == 0].bot.sum()), int((b.prev_bot == 0).sum()))))

    # =================== Claim 2
    P("\n## Claim 2: bot share vs the focal player's current streak (previous ladder results in their log)")
    s = b[b.streak_len.notna() & b.streak_sign.isin(["W", "L"])].copy()
    s["streak"] = s.streak_sign + s.streak_len.astype(int).astype(str)
    s.loc[s.streak_len >= 7, "streak"] = s.streak_sign + "7+"
    order = ["W7+", "W6", "W5", "W4", "W3", "W2", "W1", "L1", "L2", "L3", "L4", "L5", "L6", "L7+"]
    reel = {"W7+": 35, "W3": 39, "W1": 47, "L1": 49, "L2": 58, "L3": 66, "L4": 68, "L5": 75}
    std = std_rate(s, "streak")
    P("| streak before the battle | battles | bot share (raw) | band-standardised | reel |"); P("|---|---|---|---|---|")
    for st in order:
        g = s[s.streak == st]
        if len(g):
            P("| %s | %d | %s | %.1f%% | %s |" % (st, len(g), fmt_ci(int(g.bot.sum()), len(g)), 100 * std.get(st, np.nan),
                                              ("%d%%" % reel[st]) if st in reel else ""))
    s["sgn"] = np.where(s.streak_sign == "L", -1, 1) * s.streak_len.clip(upper=5)
    s["streak5"] = s.sgn.astype(int)
    try:
        orr = logit(s.dropna(subset=["prev_bot"]), "bot", ["streak5", "band"])
        P("Logistic regression bot ~ streak(capped +-5) + band: odds ratios relative to L1 (previous battle a loss, streak of 1); negative = losses, positive = wins:")
        P("  " + ", ".join("%s=%.2f" % (k2, v) for k2, v in orr.items() if k2.startswith("streak5")))
        orr2 = logit(s.dropna(subset=["prev_bot"]), "bot", ["streak5", "band", "prev_bot"])
        P("  adding previous-opponent-was-bot: " + ", ".join("%s=%.2f" % (k2, v) for k2, v in orr2.items() if k2.startswith("streak5") or k2.startswith("prev")))
    except Exception as e:
        P("logit failed", e)
    # within-player comparison: same player, after a loss vs after a win
    wp = s.groupby(["focal", "streak_sign"]).bot.mean().unstack().dropna()
    P("Within-player: mean bot share after a loss %.1f%% vs after a win %.1f%% (players with both, n=%d); paired diff %.1f pp [95%% CI %.1f..%.1f]" % (
        100 * wp.L.mean(), 100 * wp.W.mean(), len(wp), 100 * (wp.L - wp.W).mean(),
        100 * ((wp.L - wp.W).mean() - 1.96 * (wp.L - wp.W).std() / np.sqrt(len(wp))),
        100 * ((wp.L - wp.W).mean() + 1.96 * (wp.L - wp.W).std() / np.sqrt(len(wp)))))
    # previous result only, by band
    P("Bot share after a loss vs after a win, by band:")
    for bd, g in s.groupby("band"):
        a = g[g.streak_sign == "L"]; w = g[g.streak_sign == "W"]
        P("  %5d+: after L %s | after W %s" % (bd * 1000, fmt_ci(int(a.bot.sum()), len(a)), fmt_ci(int(w.bot.sum()), len(w))))

    # =================== Claim 3
    P("\n## Claim 3: bot share vs card strength relative to trophies")
    P("Card level normalised to the common scale: level + (16 - maxLevel). Deck strength = mean of the 8 cards.")
    P("Reference = median deck strength of HUMAN players (focal decks + human-opponent decks) in the same 200-trophy bin.")
    hum = pd.concat([b[["f_start", "f_avg_lvl"]].rename(columns={"f_start": "tr", "f_avg_lvl": "lv"}),
                     b[b.bot == 0][["o_start", "o_avg_lvl"]].rename(columns={"o_start": "tr", "o_avg_lvl": "lv"})])
    hum["bin"] = (hum.tr // 200).astype(int)
    ref = hum.groupby("bin").lv.median()
    b["ref_lvl"] = (b.f_start // 200).astype(int).map(ref)
    b["delta"] = b.f_avg_lvl - b.ref_lvl
    cuts = [-99, -1.75, -1.25, -0.75, 0.75, 1.25, 1.75, 99]
    names = ["<=-1.75 (2+ behind)", "-1.75..-1.25 (1.5 behind)", "-1.25..-0.75 (1 behind)", "typical (+-0.75)",
             "+0.75..+1.25 (1 ahead)", "+1.25..+1.75 (1.5 ahead)", ">=+1.75 (2+ ahead)"]
    reel3 = {names[1]: "38% (1.5+ behind)", names[0]: "38% (1.5+ behind)", names[2]: "42%", names[3]: "45%", names[4]: "51%", names[5]: "58%", names[6]: "77%"}
    b["dbin"] = pd.cut(b.delta, cuts, labels=names)
    std3 = std_rate(b.dropna(subset=["dbin"]), "dbin")
    P("| deck strength vs trophy-peers | battles | bot share (raw) | band-standardised | reel |"); P("|---|---|---|---|---|")
    for nm in names:
        g = b[b.dbin == nm]
        P("| %s | %d | %s | %.1f%% | %s |" % (nm, len(g), fmt_ci(int(g.bot.sum()), len(g)), 100 * std3.get(nm, np.nan), reel3[nm]))
    # King tower level vs arena requirement as alternative
    b["req_kt"] = b.f_start.map(req_kt)
    b["kt_gap"] = b.f_kt_now - b.req_kt
    P("Bot share by focal King Tower level minus the arena's RequiredKingLevel (KT from current profile):")
    for k2, g in b.groupby(b.kt_gap.clip(-3, 4)):
        P("  KT gap %+d: %s" % (k2, fmt_ci(int(g.bot.sum()), len(g))))
    # logit with both
    try:
        d = b.dropna(subset=["delta"]).copy(); d["dq"] = pd.cut(d.delta, [-99, -1.25, -0.75, 0.75, 1.25, 99]).astype(str)
        P("Logit bot ~ delta bins + band, odds ratios relative to typical (-0.75..0.75]: " + ", ".join("%s=%.2f" % (k2, v) for k2, v in logit(d, "bot", ["dq", "band"]).items() if k2.startswith("dq")))
    except Exception as e:
        P("logit failed", e)

    # =================== Claim 4
    P("\n## Claim 4: under-upgraded players")
    pl = b.groupby("focal").agg(delta=("delta", "mean"), n=("delta", "size"), chg=("f_change", "mean"))
    under = pl[pl.delta <= -1.25].index
    P("Under-upgraded players (mean deck strength >=1.25 levels below trophy-peers): %d players, %d battles" % (len(under), b.focal.isin(under).sum()))
    u = b[b.focal.isin(under)]
    uh = u[u.bot == 0]
    P("  Their human opponents had a higher deck level: %s (reel: 93%%)" % fmt_ci(int((uh.o_avg_lvl > uh.f_avg_lvl).sum()), len(uh)))
    P("  ... by >=1 level: %s" % fmt_ci(int((uh.o_avg_lvl - uh.f_avg_lvl >= 1).sum()), len(uh)))
    P("  Mean trophy change per battle: all %.1f, vs humans %.1f, vs bots %.1f (reel: ~0 overall)" % (
        u.f_change.mean(), uh.f_change.mean(), u[u.bot == 1].f_change.mean()))
    P("  Win rate vs humans %s, vs bots %s; bot share %s" % (
        fmt_ci(int((uh.result == 1).sum()), len(uh)), fmt_ci(int((u[u.bot == 1].result == 1).sum()), int((u.bot == 1).sum())),
        fmt_ci(int(u.bot.sum()), len(u))))
    ty = b[b.focal.isin(pl[pl.delta.abs() < 0.5].index)]; tyh = ty[ty.bot == 0]
    P("  Comparison, typical players (|delta|<0.5): human opponents stronger %s; mean trophy change %.1f; vs humans %.1f" % (
        fmt_ci(int((tyh.o_avg_lvl > tyh.f_avg_lvl).sum()), len(tyh)), ty.f_change.mean(), tyh.f_change.mean()))

    # =================== Claim 5
    P("\n## Claim 5: reduced trophies for wins (K_FACTOR_GATED)")
    w = b[(b.result == 1) & b.f_change.notna()].copy()
    P("Distribution of trophy gain on focal wins: " + ", ".join("%d:%d" % (k2, v) for k2, v in w.f_change.value_counts().sort_index().items()))
    w["gated"] = w.f_change <= 12
    P("Wins with gain <= 12: %s" % fmt_ci(int(w.gated.sum()), len(w)))
    g5 = w[w.gated]
    P("  On those wins the opponent's change: %s" % g5.o_change.describe().round(1).to_dict())
    P("  ... vs human opponents: %s" % g5[g5.bot == 0].o_change.describe().round(1).to_dict())
    rec = w[(w.log_fetched - w.t) < 24 * 3600]
    P("Restricting to wins within 24h of the profile fetch (KT level unlikely to have changed): n=%d" % len(rec))
    for nm, d in [("all wins", w), ("wins <24h before fetch", rec)]:
        lo = d[d.kt_gap < 0]; hi = d[d.kt_gap >= 0]
        P("  %s: P(gain<=12 | KT below arena RequiredKingLevel) = %s ; P(gain<=12 | KT >= required) = %s" % (
            nm, fmt_ci(int(lo.gated.sum()), len(lo)), fmt_ci(int(hi.gated.sum()), len(hi))))
    P("  P(KT below required | gain<=12) = %s" % fmt_ci(int((g5.kt_gap < 0).sum()), len(g5)))
    for nm, d in [("deck <=-1.25 behind peers", w[w.delta <= -1.25]), ("deck typical", w[w.delta.abs() < 0.75]), ("deck >= +1.25 ahead", w[w.delta >= 1.25])]:
        P("  %s: P(gain<=12) = %s" % (nm, fmt_ci(int(d.gated.sum()), len(d))))
    # both explanations together, among KT-ok players
    ok = w[w.kt_gap >= 0]
    P("  Among KT >= required: deck <=-1.25 behind P(gated) %s ; typical %s" % (
        fmt_ci(int(ok[ok.delta <= -1.25].gated.sum()), int((ok.delta <= -1.25).sum())),
        fmt_ci(int(ok[ok.delta.abs() < 0.75].gated.sum()), int((ok.delta.abs() < 0.75).sum()))))
    bl = w[w.kt_gap < 0]
    P("  Among KT below required: deck <=-1.25 behind P(gated) %s ; typical-or-better %s" % (
        fmt_ci(int(bl[bl.delta <= -1.25].gated.sum()), int((bl.delta <= -1.25).sum())),
        fmt_ci(int(bl[bl.delta > -0.75].gated.sum()), int((bl.delta > -0.75).sum()))))
    lossg = b[(b.result == 0) & (b.kt_gap < 0) & b.f_change.notna()]
    P("  Losses of KT-below-required players: trophy change %s" % lossg.f_change.describe().round(1).to_dict())
    P("  Gated wins by KT gap: " + ", ".join("%+d: %s" % (k2, fmt_ci(int(g.gated.sum()), len(g))) for k2, g in w.groupby(w.kt_gap.clip(-3, 3))))
    unexplained = g5[g5.kt_gap >= 0]
    P("  Gated wins NOT explained by KT (KT >= required): %d; their f_change: %s; trophies %s" % (
        len(unexplained), unexplained.f_change.value_counts().head(8).to_dict(), unexplained.f_start.describe().round(0).to_dict()))

    # =================== Claim 6
    P("\n## Claim 6: card win rates vs bots and vs humans (focal player's deck; result = focal win)")
    rows = []
    for r in b[["f_cards", "result", "bot"]].itertuples(index=False):
        for nm, e, lv in r.f_cards:
            rows.append((nm + (" (Evo)" if e == 1 else " (Hero)" if e == 2 else ""), nm, e, r.result, r.bot))
    cd = pd.DataFrame(rows, columns=["card", "base", "evo", "result", "bot"])
    cd["win"] = (cd.result == 1).astype(int)
    agg = cd.groupby(["card", "bot"]).win.agg(["sum", "count"]).unstack()
    agg.columns = ["w_h", "w_b", "n_h", "n_b"] if list(agg.columns) == [("sum", 0.0), ("sum", 1.0), ("count", 0.0), ("count", 1.0)] else ["_".join(map(str, c)) for c in agg.columns]
    agg = agg.rename(columns={"sum_0.0": "w_h", "sum_1.0": "w_b", "count_0.0": "n_h", "count_1.0": "n_b"}).fillna(0)
    agg["wr_h"] = agg.w_h / agg.n_h; agg["wr_b"] = agg.w_b / agg.n_b
    base_h = (b[b.bot == 0].result == 1).mean(); base_b = (b[b.bot == 1].result == 1).mean()
    P("Baseline focal win rate: vs humans %.1f%%, vs bots %.1f%%" % (100 * base_h, 100 * base_b))
    def line(cn):
        if cn not in agg.index: return "  %s: not seen" % cn
        a = agg.loc[cn]
        return "  %-28s vs humans %s | vs bots %s" % (cn, fmt_ci(int(a.w_h), int(a.n_h)), fmt_ci(int(a.w_b), int(a.n_b)))
    P("Cards named in the reel:")
    for cn in ["Barbarians", "Barbarians (Evo)", "Elixir Golem", "Royal Hogs", "Royal Hogs (Evo)", "Goblin Drill", "Goblin Drill (Evo)",
               "Electro Dragon (Evo)", "Electro Dragon", "Zap (Evo)", "Zap", "Rascals"]:
        P(line(cn))
    big = agg[agg.n_h >= 150].sort_values("wr_h")
    P("Lowest win rate vs humans (n>=150):")
    for cn in big.index[:10]: P(line(cn))
    P("Highest win rate vs humans (n>=150):")
    for cn in big.index[::-1][:10]: P(line(cn))
    bigb = agg[agg.n_b >= 150].sort_values("wr_b")
    P("Highest win rate vs bots (n>=150):")
    for cn in bigb.index[::-1][:8]: P(line(cn))
    P("Correlation across cards (n>=150 both) of WR vs humans and WR vs bots: %.2f" % agg[(agg.n_h >= 150) & (agg.n_b >= 150)][["wr_h", "wr_b"]].corr().iloc[0, 1])
    # evo / hero vs normal version
    for tag_, nm in [(" (Evo)", "Evolution"), (" (Hero)", "Hero")]:
        better = worse = 0; det = []
        for cn in agg.index:
            if cn.endswith(tag_):
                basen = cn[: -len(tag_)]
                if basen in agg.index:
                    a, n0 = agg.loc[cn], agg.loc[basen]
                    if a.n_h >= 50 and n0.n_h >= 50:
                        if a.wr_h > n0.wr_h: better += 1
                        else: worse += 1
                        det.append("%s %.0f%%(n=%d) vs %.0f%%(n=%d)" % (basen, 100 * a.wr_h, a.n_h, 100 * n0.wr_h, n0.n_h))
        P("%s beats normal version (WR vs humans, both n>=50): %d of %d" % (nm, better, better + worse))
        P("   " + "; ".join(det))
    agg.to_csv(os.path.join(RES, "card_winrates.csv"))
    write_table(b.drop(columns=["f_cards", "o_cards"]), "claims_battles")
    open(os.path.join(RES, "claims.txt"), "w", encoding="utf-8").write("\n".join(OUT))

if __name__ == "__main__":
    main()
