"""Analysis of ranked / competitive modes: bots, streak effects, rating mechanics.

Input: data/ranked_battles_raw.parquet, data/ranked_opps.parquet, data/ranked_focal.parquet (ranked_build.py)
Output: results/ranked_bots.txt, results/ranked_streaks.txt, results/ranked_rating.txt,
        data/ranked_battles.parquet (hand-off table)
"""
import os, sys, warnings
import numpy as np, pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, write_table
from crapi import DATA_DIR, RES_DIR
from botfeat import add_opp_features, SIGNALS
from analyze_bots import fingerprint, wilson, CORE

warnings.filterwarnings("ignore")
DATA = DATA_DIR; RES = RES_DIR
RNG = np.random.default_rng(5)

class Out:
    def __init__(self): self.lines = []
    def __call__(self, *a):
        s = " ".join(str(x) for x in a); self.lines.append(s); print(s, flush=True)
    def save(self, name):
        open(os.path.join(RES, name), "w", encoding="utf-8").write("\n".join(self.lines) + "\n")

def ci(k, n):
    """share with 95% CI; exact Clopper-Pearson when k is 0 or n (Wilson otherwise)"""
    k = int(k); n = int(n)
    if n == 0:
        return "n/a (0)"
    if k == 0 or k == n:
        lo = stats.beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0
        hi = stats.beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    else:
        lo, hi = wilson(k, n)
    return "%.2f%% [%.2f-%.2f] (%d/%d)" % (100 * k / n, 100 * lo, 100 * hi, k, n)

def mean_ci(x):
    x = pd.Series(x).dropna()
    if len(x) < 2:
        return "n/a (n=%d)" % len(x)
    m = x.mean(); se = x.std(ddof=1) / np.sqrt(len(x))
    return "%+.3f [%+.3f, %+.3f] (n=%d)" % (m, m - 1.96 * se, m + 1.96 * se, len(x))

def elo_E(d):
    """expected score of the focal player; d = opponent rating - focal rating"""
    return 1.0 / (1.0 + 10 ** (d / 400.0))

# ------------------------------------------------------------------ streaks
STREAK_CATS = ["L5+", "L3-4", "L2", "L1", "W1", "W2", "W3-4", "W5+"]

def add_streaks(b):
    """Per focal and mode, chronological. streak = run of identical results right before the battle
    (draws break a run). Censored when the run reaches the first in-mode battle in the log."""
    b = b.sort_values(["focal", "mode", "t"]).reset_index(drop=True)
    sign = np.empty(len(b), dtype=object); ln = np.full(len(b), np.nan); cens = np.zeros(len(b), bool)
    prev_res = np.full(len(b), np.nan); prev_bot = np.full(len(b), np.nan)
    for (f, m), g in b.groupby(["focal", "mode"], sort=False):
        idx = g.index.values; res = g.result.values; bot = g.o_bot.values
        for j in range(len(idx)):
            if j == 0:
                sign[idx[j]] = None; cens[idx[j]] = True; continue
            prev_res[idx[j]] = res[j - 1]; prev_bot[idx[j]] = bot[j - 1]
            last = res[j - 1]
            if last == 0.5:
                sign[idx[j]] = "D"; ln[idx[j]] = 1; continue
            k = 0
            while j - 1 - k >= 0 and res[j - 1 - k] == last:
                k += 1
            sign[idx[j]] = "W" if last == 1 else "L"; ln[idx[j]] = k
            cens[idx[j]] = (j - 1 - k < 0)
    b["streak_sign"] = sign; b["streak_len"] = ln; b["streak_censored"] = cens
    b["prev_result"] = prev_res; b["prev_bot"] = prev_bot
    def cat(r):
        if r.streak_sign not in ("W", "L"):
            return None
        n = r.streak_len
        s = "1" if n == 1 else "2" if n == 2 else "3-4" if n <= 4 else "5+"
        return r.streak_sign + s
    b["streak_cat"] = b.apply(cat, axis=1)
    b["streak_signed"] = np.where(b.streak_sign == "W", 1, np.where(b.streak_sign == "L", -1, 0)) * b.streak_len.clip(upper=6)
    return b

def fe_ols(d, y, cat="streak_cat", ref="W1", ctrl=None, group="focal", fe=True):
    """OLS of y on streak dummies (+ control dummies), with focal-player fixed effects (within transformation)
    and standard errors clustered by player. Returns DataFrame coef/se/ci."""
    import statsmodels.api as sm
    d = d.dropna(subset=[y, cat]).copy()
    X = pd.get_dummies(d[cat], prefix="", prefix_sep="").astype(float)
    cols = [c for c in STREAK_CATS if c in X.columns and c != ref]
    X = X[cols]
    if ctrl:
        for c in ctrl:
            X = X.join(pd.get_dummies(d[c].astype(str), prefix=c, drop_first=True).astype(float))
    Y = d[y].astype(float)
    if fe:
        gm = d[group]
        X = X - X.groupby(gm).transform("mean"); Y = Y - Y.groupby(gm).transform("mean")
        X = X.loc[:, X.abs().sum() > 0]
    else:
        X = sm.add_constant(X)
    groups = pd.factorize(d[group])[0]
    r = sm.OLS(Y.values, X.values).fit(cov_type="cluster", cov_kwds={"groups": groups})
    out = pd.DataFrame({"coef": r.params, "se": r.bse}, index=X.columns)
    out["lo"] = out.coef - 1.96 * out.se; out["hi"] = out.coef + 1.96 * out.se
    return out.loc[[c for c in cols if c in out.index]], len(d), d[group].nunique()

def fmt_fe(tab, scale=1.0, unit=""):
    return "; ".join("%s %+.3f [%+.3f, %+.3f]%s" % (k, v.coef * scale, v.lo * scale, v.hi * scale, unit) for k, v in tab.iterrows())

def perm_null_fe(d, y="result", n_perm=200, ref="W1"):
    """Miller-Sanjurjo-type bias of within-player 'win rate after streak' estimates: shuffle each player's
    in-mode result sequence, recompute streaks and the FE estimates; return mean and 2.5/97.5% of the null."""
    sims = []
    base = d[["focal", "mode", "t", "result", "o_bot"]].copy()
    for i in range(n_perm):
        s = base.copy()
        s["result"] = s.groupby(["focal", "mode"]).result.transform(lambda x: RNG.permutation(x.values))
        s = add_streaks(s)
        s = s[~s.streak_censored]
        try:
            tab, _, _ = fe_ols(s, "result", ref=ref)
            sims.append(tab.coef)
        except Exception:
            pass
    S = pd.DataFrame(sims)
    return S.mean(), S.quantile(0.025), S.quantile(0.975)

# ------------------------------------------------------------------ main
def main():
    b = read_table("ranked_battles_raw")
    o = add_opp_features(read_table("ranked_opps"))
    foc = read_table("ranked_focal")
    o["FP"] = fingerprint(o)
    o["score"] = o[CORE].sum(axis=1)
    # log-activity signals (independent of the profile): bots at 14k+ keep their whole history (log capped at 500)
    lg = o.log_status == 200
    o["a_log100"] = lg & (o.ol_n >= 100)
    o["a_pace"] = lg & (o.ol_n >= 100) & (o.ol_span_h >= 12) & (o.ol_per_h >= 3)
    # persistent-log bot: oversized own log (>60 entries; real accounts' logs are trimmed to <=46 here), all in one
    # ranked mode, never in a clan in its own log
    o["a_247"] = lg & (o.ol_n > 60) & ((o.ol_share_seasonal >= 0.99) | (o.ol_share_pol >= 0.99)) & (o.ol_own_clan_share == 0)
    o["a_one_mode"] = lg & (o.ol_n >= 20) & ((o.ol_share_seasonal >= 0.99) | (o.ol_share_pol >= 0.99))
    o["a_low_wr"] = lg & (o.ol_n >= 20) & (o.ol_wr < 0.35)
    o["a_no_own_clan"] = lg & (o.ol_n > 0) & (o.ol_own_clan_share == 0)
    keep = ["o_tag", "FP", "score", "prof_status", "log_status", "o_fetched", "ol_n", "ol_oldest", "p_kt", "p_exp",
            "p_clan", "p_years", "p_teamplayer", "p_battles", "wl", "p_name", "o_pol_league_now", "o_pol_rating_now",
            "o_pol_best_league", "p_trophies", "p_totdon", "ol_hours_cov", "ol_per_h", "ol_wr", "ol_span_h",
            "a_log100", "a_247", "a_pace", "a_one_mode", "a_low_wr", "a_no_own_clan"] + [s for s, _ in SIGNALS]
    m = b.merge(o[[c for c in keep if c in o.columns]], on="o_tag", how="left", suffixes=("", "_o"))
    m["has_prof"] = m.prof_status == 200
    m["o_bot"] = np.where(m.has_prof, m.FP.astype(float), np.where(m.o_clan.notna(), 0.0, np.nan))
    m["label_method"] = np.where(m.has_prof, "profile_fingerprint", np.where(m.o_clan.notna(), "clan_shown_in_battle", "none"))
    m["o_kt_now"] = m.p_kt
    m["o_wl"] = m.wl
    m["age_h"] = (m.o_fetched - m.t) / 3600
    m["span_h"] = (m.o_fetched - m.ol_oldest) / 3600
    gt = pd.Series(np.nan, index=m.index, dtype=object)
    gt[m.recip.isin(["missing_shortlog", "missing_emptylog"])] = "bot"
    act = m.a_247.fillna(False).astype(bool)
    gt[(m.recip == "present") & (m.span_h > 24) & ~act & (m.ol_n <= 60)] = "human"
    gt[(m.recip == "present") & (m.span_h <= 24) & ~act] = "present_transient"
    gt[act & m.recip.isin(["present", "missing_longlog", "indeterminate"])] = "bot_247"
    m["truth_recip_only"] = np.where(m.recip.isin(["missing_shortlog", "missing_emptylog"]), "bot",
                                     np.where((m.recip == "present") & (m.span_h > 24), "human", None))
    m["truth"] = gt
    m["stratum"] = np.where(m["mode"] == "pol", "pol_L" + m.league.astype(str), m["mode"])
    m["kt_diff"] = m.o_kt_now - m.f_kt_now
    m["lvl_diff"] = m.o_avg_lvl - m.f_avg_lvl
    m["lvl_diff_raw"] = m.o_avg_lvl_raw - m.f_avg_lvl_raw
    m["lvl_diff_cap15"] = m.o_avg_lvl_cap15 - m.f_avg_lvl_cap15
    rated = m.f_start.notna() & m.o_start.notna() & ((m["mode"] == "seasonal") | ((m["mode"] == "pol") & (m.league == 7)))
    m["rating_diff"] = np.where(rated, m.o_start - m.f_start, np.nan)
    m["elo_E"] = elo_E(m.rating_diff)
    m = add_streaks(m)
    u = m[~m.dup & ~m.is_referrer_battle].copy()   # unique battles for prevalence

    # ================================================================ modes / sample
    P = Out()
    P("# Ranked modes: sample and bot detection\n")
    P("Mode mapping (API battle fields -> mode):")
    P("  pol      = type 'pathOfLegend', gameMode Ranked1v1_NewArena (72000450) / Ranked1v1_NewArena2 (72000464); leagueNumber 1-7")
    P("             (league 7 = Elo league: startingTrophies = rating, real trophyChange; leagues 1-6: step ladder, no rating in API)")
    P("  seasonal = type 'trail', gameMode 'Ladder' (72000006), arena SeasonalArenas_202612_Arena1/2 (Seasonal Dual Trophy Road, 14k+)")
    P("  duel     = type 'competitiveDuel', gameMode Competitive_Multideck (72000513), deckSelection quadDeckPick (Royal Duel event, best of 3)")
    P("  Other league-like trails (Chaos_1v1_Draft, MegaDraft, 2v2 TeamVsTeam, Challenge_AllCards...) are event/challenge modes")
    P("  without a visible rating; not analysed. Full combination list: results/ranked_modes.txt\n")
    P("Focal players:", len(foc), " by entry:", foc.entry.value_counts().to_dict())
    P("Battles (all focal rows):", len(m), " unique (deduplicated, referrer battles removed):", len(u))
    P("Unique battles by stratum:", u.stratum.value_counts().sort_index().to_dict())
    P("Distinct focal players with >=1 PoL battle:", u[u["mode"] == "pol"].focal.nunique(),
      "; seasonal:", u[u["mode"] == "seasonal"].focal.nunique())
    P("PoL focal players by current league (profile):", foc[foc.n_pol > 0].pol_league_now.value_counts().sort_index().to_dict())
    P("Battle dates (UTC) per mode:")
    for k, g in u.groupby("mode"):
        dt = pd.to_datetime(g.t, unit="s")
        P("  %-9s %s .. %s, median %s, share since Dec 1: %.1f%%" % (k, dt.min().date(), dt.max().date(), dt.median().date(),
                                                                       100 * (dt >= "2026-12-01").mean()))
    P("Opponent lookups: profile fetched for %d of %d distinct opponents; own battle log for %d" % (
        (o.prof_status == 200).sum(), u.o_tag.nunique(), (o.log_status == 200).sum()))
    P("Opponent coverage per unique battle: profile %.1f%%, clan shown (no profile) %.1f%%, unlabelled %.1f%%" % (
        100 * u.has_prof.mean(), 100 * ((~u.has_prof) & u.o_clan.notna()).mean(), 100 * u.o_bot.isna().mean()))

    # ================================================================ ground truth
    P("\n## 1. Reciprocity ground truth (opponent's own battle log)")
    P("bot = battle missing from the opponent's log while that log has <25 entries (or is empty); human = present and the log reaches back >24 h")
    P("Reciprocity outcome per unique battle, by mode:")
    for k, g in u.groupby("mode"):
        P("  %-9s %s" % (k, g.recip.value_counts().to_dict()))
    P("Ground truth per unique battle, by stratum:")
    for k, g in u.groupby("stratum"):
        P("  %-9s %s" % (k, g.truth.value_counts().to_dict()))
    P("Ground truth (extended): bot = transient-log bot (battle missing from a <25-entry log) OR persistent-log bot (own log")
    P(">60 entries, all in one ranked mode, never in a clan; the API trims real players' logs: max 46 entries among the")
    P("non-flagged accounts here); human = battle present, log reaches back >24 h, log <=60 entries.")
    big = o[(o.log_status == 200) & (o.ol_n > 60)]
    P("Accounts with an oversized log (>60): %d; of these all-one-mode %s, never in own clan %s, log win rate <40%% %s," % (
        len(big), ci(((big.ol_share_seasonal >= .99) | (big.ol_share_pol >= .99)).sum(), len(big)), ci((big.ol_own_clan_share == 0).sum(), len(big)),
        ci((big.ol_wr < .4).sum(), len(big))))
    P("  machine pace (>=3 battles/h over >=12 h) %s; log entries <=46 among all other opponents with a log: %s" % (
        ci(big.a_pace.sum(), len(big)), ci((o[(o.log_status == 200) & (o.ol_n <= 60)].ol_n <= 46).sum(), ((o.log_status == 200) & (o.ol_n <= 60)).sum())))
    mp = o[o.a_247]
    P("Persistent-log bot accounts: %d; log entries %s; UTC hours of day covered: median %d (min %d); battles/hour median %.1f;" % (
        len(mp), mp.ol_n.value_counts().head(3).to_dict(), mp.ol_hours_cov.median() if len(mp) else 0, mp.ol_hours_cov.min() if len(mp) else 0,
        mp.ol_per_h.median() if len(mp) else 0))
    P("  win rate in own log median %.2f; share of log in the seasonal ladder median %.2f; largest log among other opponents with a log: %d" % (
        mp.ol_wr.median() if len(mp) else 0, mp.ol_share_seasonal.median() if len(mp) else 0, o[(o.log_status == 200) & ~o.a_247].ol_n.max()))
    P("Ground truth counts per unique battle, by stratum (extended):")
    for k, g in u.groupby("stratum"):
        P("  %-9s %s" % (k, g.truth.value_counts().to_dict()))
    rb = u[u.truth == "bot_247"]
    P("Persistent-log bots whose battle IS present in their own log (reciprocity alone would call them human): %s" % ci((rb.recip == "present").sum(), len(rb)))
    lab = u.assign(truth=u.truth.replace({"bot_247": "bot"}))
    lab = lab[lab.truth.isin(["bot", "human"])]
    for mode_set, name in [(["seasonal"], "Seasonal ladder"), (["pol"], "Path of Legends"), (["duel"], "Royal Duel"),
                           (["pol", "seasonal", "duel"], "All ranked modes pooled")]:
        g = lab[lab["mode"].isin(mode_set)]
        L = g.groupby("o_tag").agg(truth=("truth", lambda s: s.iloc[0] if s.nunique() == 1 else "conflict")).join(
            o.set_index("o_tag"), how="left")
        L = L[(L.truth != "conflict") & (L.prof_status == 200)]
        L["y"] = (L.truth == "bot").astype(int)
        nb, nh = int(L.y.sum()), int((1 - L.y).sum())
        P("\n### %s: labelled opponents with a profile: bots %d, humans %d" % (name, nb, nh))
        if nb + nh == 0:
            continue
        P("| signal | recall on bots | false-positive rate on humans |")
        P("|---|---|---|")
        for s, desc in SIGNALS + [("a_log100", "own battle log >= 100 entries (API logs of real players hold ~30)"),
                                  ("a_one_mode", "own log (>=20) entirely one ranked mode"),
                                  ("a_low_wr", "win rate in own log < 35% (>=20 battles)"),
                                  ("a_no_own_clan", "never shows a clan in own log"),
                                  ("FP", "FINGERPRINT (ladder rule: never in clan & no YearsPlayed & exp at KT minimum & no clan)")]:
            v = L[s].fillna(False).astype(bool)
            P("| %s | %s | %s |" % (desc, ci((v & (L.y == 1)).sum(), nb) if nb else "n/a",
                                    ci((v & (L.y == 0)).sum(), nh) if nh else "n/a"))
        if nb:
            bm = L[(L.y == 1) & ~L.FP]
            P("Bots missing the fingerprint: %d" % len(bm))
            if len(bm):
                P(bm[["p_name", "p_exp", "p_kt", "p_clan", "p_years", "p_teamplayer", "p_battles", "wl", "ol_n"]].head(15).to_string())
        hf = L[(L.y == 0) & L.FP]
        P("Humans matching the fingerprint: %d" % len(hf))
        if len(hf):
            P(hf[["p_name", "p_exp", "p_kt", "p_battles", "wl", "ol_n"]].head(10).to_string())
        a = g.merge(L[["y"]], left_on="o_tag", right_index=True)
        P("Per-battle agreement of the fingerprint with ground truth: %s" % ci(((a.truth == "bot") == a.FP.astype(bool)).sum(), len(a)))
    # missing-from-log cases in PoL: inspect
    pm = u[(u["mode"] == "pol") & u.recip.isin(["missing_shortlog", "missing_emptylog"])]
    P("\nPoL battles missing from a short opponent log (bot-like reciprocity): %d" % len(pm))
    if len(pm):
        P(pm[["o_name", "o_clan", "league", "age_h", "ol_n", "FP", "p_exp", "p_kt", "p_battles", "wl"]].head(25).to_string())
    # clan-shown rule
    hp = u[u.has_prof]
    cs = hp.o_clan.notna()
    P("\nClan shown in battle -> fingerprint bot: %s ; no clan shown -> fingerprint bot: %s" % (
        ci((cs & hp.FP).sum(), cs.sum()), ci((~cs & hp.FP).sum(), (~cs).sum())))

    # ================================================================ prevalence
    P("\n## 2. Bot share (unique battles; label = profile fingerprint, or human when the opponent shows a clan)")
    P("95% CI: Wilson; exact Clopper-Pearson when the count is 0.")
    for k, g in u.groupby("mode"):
        g = g[g.o_bot.notna()]
        P("  %-9s %s" % (k, ci(g.o_bot.sum(), len(g))))
    g = u[(u["mode"] == "pol") & u.o_bot.notna()]
    P("Path of Legends by league:")
    for k, h in g.groupby("league"):
        P("  league %s: %s" % (k, ci(h.o_bot.sum(), len(h))))
    h7 = g[(g.league == 7) & g.f_start.notna()]
    if len(h7):
        P("PoL league 7 by rating band:")
        for k, h in h7.groupby((h7.f_start // 200) * 200):
            P("  %d-%d: %s" % (k, k + 199, ci(h.o_bot.sum(), len(h))))
    s = u[(u["mode"] == "seasonal") & u.o_bot.notna()].copy()
    if len(s):
        P("Seasonal ladder by starting trophies:")
        s["tb"] = pd.cut(s.f_start, [0, 14100, 14250, 14500, 14750, 15000, 15500, 99999], right=False)
        for k, h in s.groupby("tb", observed=True):
            P("  %s: %s" % (k, ci(h.o_bot.sum(), len(h))))
        P("  realm (arena): " + "; ".join("%s %s" % (k, ci(h.o_bot.sum(), len(h))) for k, h in s.groupby("arena")))
        P("  per focal player (mean of player shares, players with >=5 battles): %.1f%%" % (
            100 * s.groupby("focal").o_bot.agg(["mean", "size"]).query("size >= 5")["mean"].mean()))
        P("  by focal entry path: " + "; ".join("%s %s" % (k, ci(h.o_bot.sum(), len(h))) for k, h in s.groupby("entry")))
        P("  battle-only signals on seasonal battles with a labelled opponent:")
        P("    identical starting trophies: bots %s, humans %s" % (
            ci((s[s.o_bot == 1].f_start == s[s.o_bot == 1].o_start).sum(), (s.o_bot == 1).sum()),
            ci((s[s.o_bot == 0].f_start == s[s.o_bot == 0].o_start).sum(), (s.o_bot == 0).sum())))
        nb = s[s.o_clan.isna() & s.has_prof]
        P("    P(bot | no clan shown) = %s" % ci(nb.FP.sum(), len(nb)))
        P("    bot trophyChange mirrors focal: share with o_change == -f_change: %s" % ci(
            (s[s.o_bot == 1].o_change == -s[s.o_bot == 1].f_change).sum(), (s.o_bot == 1).sum()))
        P("    deck level vs focal (o - f, mean): bots %s; humans %s" % (
            mean_ci(s[s.o_bot == 1].lvl_diff), mean_ci(s[s.o_bot == 0].lvl_diff)))
    P("Bots met per bot account (all ranked): max %s, distinct %d" % (
        u[u.o_bot == 1].o_tag.value_counts().max() if (u.o_bot == 1).any() else 0, u[u.o_bot == 1].o_tag.nunique()))
    P.save("ranked_bots.txt")

    # ================================================================ streaks
    S = Out()
    S("# Streak effects in ranked modes\n")
    S("Streak = run of identical results immediately before the battle, within the same mode in the focal player's")
    S("battle log (draws break a run). Battles whose run reaches the start of the log (censored) are excluded.")
    S("Within-player estimates: OLS with focal-player fixed effects, SE clustered by player; reference = after exactly 1 win (W1).")
    S("All rows per focal player are used (a battle can appear from both sides when both players are focal).\n")
    ms = m[~m.streak_censored & m.streak_cat.notna() & ~m.is_referrer_battle].copy()
    ms["band"] = np.where(ms["mode"] == "seasonal", (ms.f_start // 250).astype("Int64").astype(str),
                          np.where(ms.league == 7, "L7_" + (ms.f_start // 200).astype("Int64").astype(str), "L" + ms.league.astype(str)))
    groups = [("Path of Legends leagues 1-6", (ms["mode"] == "pol") & (ms.league < 7)),
              ("Path of Legends league 7 (Elo)", (ms["mode"] == "pol") & (ms.league == 7)),
              ("Path of Legends all leagues", ms["mode"] == "pol"),
              ("Seasonal ladder", ms["mode"] == "seasonal")]
    for name, sel in groups:
        d = ms[sel]
        if len(d) < 200:
            S("\n## %s: too few battles (%d)" % (name, len(d))); continue
        S("\n## %s (n=%d battles, %d players)" % (name, len(d), d.focal.nunique()))
        S("Raw by streak (n | win rate | bot share | rating diff o-f | deck level diff o-f | KT diff o-f):")
        for c in STREAK_CATS:
            h = d[d.streak_cat == c]
            if not len(h):
                continue
            hb = h[h.o_bot.notna()]
            S("  %-5s n=%5d | win %s | bot %s | rating %s | lvl %s | KT %s" % (
                c, len(h), ci((h.result == 1).sum(), len(h)), ci(hb.o_bot.sum(), len(hb)) if len(hb) else "n/a",
                mean_ci(h.rating_diff) if h.rating_diff.notna().any() else "n/a", mean_ci(h.lvl_diff), mean_ci(h.kt_diff)))
        # bot share vs streak (only where bots exist)
        db = d[d.o_bot.notna()]
        if db.o_bot.sum() >= 30:
            t, n, k = fe_ols(db, "o_bot", ctrl=["band"])
            S("Bot share, within-player (linear probability, pp vs W1), band-controlled: " + fmt_fe(t, 100, "pp"))
            try:
                from statsmodels.discrete.conditional_models import ConditionalLogit
                dd = db.dropna(subset=["streak_cat"])
                X = pd.get_dummies(dd.streak_cat)[[c for c in STREAK_CATS if c != "W1" and c in set(dd.streak_cat)]].astype(float)
                X = X.join(pd.get_dummies(dd.band, prefix="b", drop_first=True).astype(float))
                cl = ConditionalLogit(dd.o_bot.values, X.values, groups=pd.factorize(dd.focal)[0]).fit(disp=0)
                orr = pd.Series(np.exp(cl.params), index=X.columns)
                lo = pd.Series(np.exp(cl.params - 1.96 * cl.bse), index=X.columns); hi = pd.Series(np.exp(cl.params + 1.96 * cl.bse), index=X.columns)
                S("Bot share, conditional logit (player-conditional) odds ratios vs W1: " + "; ".join(
                    "%s %.2f [%.2f-%.2f]" % (c, orr[c], lo[c], hi[c]) for c in STREAK_CATS if c in orr.index))
            except Exception as e:
                S("conditional logit failed:", e)
        else:
            S("Bot share vs streak: not estimable (%d bot battles)" % int(db.o_bot.sum()))
        for y, lab_, sc, unit in [("rating_diff", "Opponent rating - own rating", 1, ""), ("lvl_diff", "Opponent deck level - own (capped, normalised)", 1, " lv"),
                                  ("lvl_diff_raw", "Opponent deck level - own (uncapped)", 1, " lv"), ("kt_diff", "Opponent King Tower - own (current profiles)", 1, " lv"),
                                  ("o_wl", "Opponent career win rate (profile; skill proxy)", 100, "pp"),
                                  ("o_pol_best_league", "Opponent best-ever PoL league (profile; skill proxy)", 1, "")]:
            dd = d.dropna(subset=[y])
            if len(dd) < 200 or dd[y].std() == 0:
                if len(dd):
                    S("%s: n=%d, sd=%.3f -> no variation to test" % (lab_, len(dd), dd[y].std()))
                continue
            ctrl = ["band"] if d["band"].nunique() > 1 else None
            t, n, k = fe_ols(dd, y, ctrl=ctrl)
            S("%s, within-player vs W1 (n=%d, %d players): %s" % (lab_, n, k, fmt_fe(t, sc, unit)))
            sub = dd[dd["mode"] == "seasonal"] if y != "rating_diff" else dd
            if y != "rating_diff" and "seasonal" in set(dd["mode"]) and dd.o_bot.notna().any():
                hh = dd[dd.o_bot == 0]
                if len(hh) > 200:
                    t2, n2, k2 = fe_ols(hh, y, ctrl=ctrl)
                    S("   humans only (n=%d): %s" % (n2, fmt_fe(t2, sc, unit)))
        # win rates vs Elo / permutation null
        dr = d.dropna(subset=["elo_E"])
        if len(dr) > 300:
            dr = dr.assign(resid=dr.result - dr.elo_E)
            S("Win rate minus Elo expectation (from starting ratings), by streak (no FE: Elo already conditions on rating):")
            for c in STREAK_CATS:
                h = dr[dr.streak_cat == c]
                if len(h):
                    S("  %-5s %s   (actual %.3f, Elo-expected %.3f)" % (c, mean_ci(h.resid), h.result.mean(), h.elo_E.mean()))
            t, n, k = fe_ols(dr, "resid", fe=False)
            S("  OLS resid ~ streak (clustered by player), difference vs W1: " + fmt_fe(t))
            hh = dr[dr.o_bot == 0] if dr.o_bot.notna().any() else dr
            if len(hh) < len(dr):
                t, n, k = fe_ols(hh, "resid", fe=False)
                S("  humans only (n=%d): %s" % (n, fmt_fe(t)))
        t, n, k = fe_ols(d, "result")
        S("Win rate, within-player FE vs W1 (raw, biased by construction): " + fmt_fe(t, 100, "pp"))
        mu, lo, hi = perm_null_fe(d, n_perm=int(os.environ.get("N_PERM", 100)))
        S("  permutation null (results shuffled within player; 100 perms) mean: " + "; ".join("%s %+.1fpp" % (c, 100 * mu[c]) for c in t.index if c in mu.index))
        S("  bias-corrected (observed - null mean): " + "; ".join(
            "%s %+.1fpp [null 95%% band %+.1f..%+.1f]" % (c, 100 * (t.coef[c] - mu[c]), 100 * (lo[c] - mu[c]), 100 * (hi[c] - mu[c])) for c in t.index if c in mu.index))
        if name.startswith("Seasonal") and d.o_bot.notna().any():
            hh = d[d.o_bot == 0]
            t, n, k = fe_ols(hh, "result")
            mu, lo, hi = perm_null_fe(hh, n_perm=int(os.environ.get("N_PERM", 100)))
            S("  humans only: observed - null: " + "; ".join("%s %+.1fpp" % (c, 100 * (t.coef[c] - mu[c])) for c in t.index if c in mu.index))
    S.save("ranked_streaks.txt")

    # ================================================================ rating mechanics
    R = Out()
    R("# Rating mechanics in ranked modes\n")
    R("Datamine (APK 17.456): K_FACTOR=60 (IntArray, one tier), K_FACTOR_GATED=10, RANKED_DRAW_SCORE_PENALTY_PERCENT=50,")
    R("RANKED_WIN_MULTIPLIER_DECREASE_AMOUNT_WIN=1 / _LOSS=0. ranked_leagues.csv current templates (42-48): 7 leagues,")
    R("steps to reach each league 0/11/22/33/43/53/63 (divisions 0,3,7 | 11,14,18 | 22,25,29 | 33,38 | 43,48 | 53,58 | 63),")
    R("LossSubtraction=1 in every league, CardLevelCap=16, league 7 IsEloBased with MatchmakingScoreDelta 15->150 over 90 s,")
    R("leagues 1-6 step delta 2->10 over 60 s; SeasonResetWinMultiplier 1,1,1,1,4,5,6; 1 evo + 1 hero + 1 flex slot.")
    R("Seasonal Dual Trophy Road (Dec 2026): arenas SeasonalArenas_202612_Arena1 (14000) / Arena2 (14500), RequiredKingLevel 1,")
    R("ScoreType EloScore, realm 2 CardLevelMin=15 and the realm-1 deck's top-8 cards blocked.\n")
    for name, sel in [("Seasonal ladder", (u["mode"] == "seasonal")), ("PoL league 7", (u["mode"] == "pol") & (u.league == 7))]:
        d = u[sel & u.f_start.notna() & u.o_start.notna() & u.f_change.notna()].copy()
        if not len(d):
            R("%s: no rated battles" % name); continue
        S_ = d.result
        d["pred_trunc"] = np.trunc(60 * (S_ - d.elo_E))
        d["pred_round"] = np.round(60 * (S_ - d.elo_E))
        dec = d[d.result != 0.5]
        R("## %s (unique battles with both ratings and a trophyChange: %d)" % (name, len(d)))
        R("trophyChange == trunc(60*(S-E)): %s ; == round(...): %s" % (ci((dec.f_change == dec.pred_trunc).sum(), len(dec)),
                                                                     ci((dec.f_change == dec.pred_round).sum(), len(dec))))
        off = dec[(dec.f_change != dec.pred_trunc)]
        R("  mismatches (f_change - trunc prediction): %s" % off.eval("f_change - pred_trunc").value_counts().head(12).to_dict())
        R("  symmetric (o_change == -f_change): %s" % ci((d.o_change == -d.f_change).sum(), d.o_change.notna().sum()))
        R("  trophyChange on wins: %s" % dec[dec.result == 1].f_change.describe().round(1).to_dict())
        R("  trophyChange on losses: %s" % dec[dec.result == 0].f_change.describe().round(1).to_dict())
        fl = dec[(dec.result == 0) & (dec.f_change != dec.pred_trunc)]
        if len(fl):
            R("  losses deviating from Elo: %d; starting trophies of these: %s" % (len(fl), fl.f_start.value_counts().head(8).to_dict()))
        lf = dec[(dec.result == 0)]
        if name.startswith("Seasonal"): R("  losses starting within 30 of a realm floor (14000/14500): %d, of which loss limited to the floor: %d" % (
            ((lf.f_start - 14000) % 500 < 30).sum(), (((lf.f_start - 14000) % 500 < 30) & (lf.f_start + lf.f_change == lf.f_start - (lf.f_start - 14000) % 500)).sum()))
        sw = dec[(dec.result == 1) & (dec.f_change <= 12)]
        R("  small wins (<=+12, gating-like): %s ; their Elo prediction: %s" % (ci(len(sw), (dec.result == 1).sum()),
                                                                                sw.pred_trunc.describe().round(1).to_dict() if len(sw) else "-"))
        if len(sw):
            R(sw[["f_start", "o_start", "f_change", "o_change", "pred_trunc", "f_kt_now", "o_kt_now", "f_avg_lvl_raw", "arena"]].head(15).to_string())
        dr = d[d.result == 0.5]
        R("  draws: %d; trophyChange on draws: %s (Elo prediction mean %.1f)" % (len(dr), dr.f_change.value_counts().head(8).to_dict(),
                                                                                dr.pred_trunc.mean() if len(dr) else np.nan))
        R("  |rating diff|: median %.0f, p90 %.0f, p99 %.0f, share <=150: %s" % (d.rating_diff.abs().median(), d.rating_diff.abs().quantile(.9),
                                                                                  d.rating_diff.abs().quantile(.99), ci((d.rating_diff.abs() <= 150).sum(), len(d))))
        R("  calibration: actual vs Elo-expected win rate by expected-score decile:")
        d["eb"] = pd.cut(d.elo_E, [0, .3, .4, .45, .5, .55, .6, .7, 1])
        for k, h in d[d.result != 0.5].groupby("eb", observed=True):
            R("    E in %s: expected %.3f, actual %s" % (k, h.elo_E.mean(), ci((h.result == 1).sum(), len(h))))
        if name.startswith("Seasonal"):
            bh = d[d.o_bot.notna()]
            R("  win rate vs Elo expectation by opponent type: bots actual %.3f vs E %.3f (n=%d); humans actual %.3f vs E %.3f (n=%d)" % (
                bh[bh.o_bot == 1].result.mean(), bh[bh.o_bot == 1].elo_E.mean(), (bh.o_bot == 1).sum(),
                bh[bh.o_bot == 0].result.mean(), bh[bh.o_bot == 0].elo_E.mean(), (bh.o_bot == 0).sum()))
            R("  realms (arena) x trophies: " + "; ".join("%s %d-%d n=%d" % (k, h.f_start.min(), h.f_start.max(), len(h)) for k, h in d.groupby("arena")))
            low = d[d.f_kt_now.notna()]
            R("  focal King Tower distribution: %s; small wins by KT<15: %s vs KT>=15: %s" % (
                low.f_kt_now.value_counts().sort_index().to_dict(),
                ci(((low.result == 1) & (low.f_change <= 12) & (low.f_kt_now < 15)).sum(), ((low.result == 1) & (low.f_kt_now < 15)).sum()),
                ci(((low.result == 1) & (low.f_change <= 12) & (low.f_kt_now >= 15)).sum(), ((low.result == 1) & (low.f_kt_now >= 15)).sum())))
        R("")
    # PoL leagues 1-6
    p = m[(m["mode"] == "pol")].sort_values(["focal", "t"])
    pl = p[p.league < 7]
    R("## PoL leagues 1-6 (step ladder)")
    R("trophyChange shown: winners %s; losers %s" % (pl[pl.result == 1].f_change.value_counts(dropna=False).head(5).to_dict(),
                                                    pl[pl.result == 0].f_change.value_counts(dropna=False).head(5).to_dict()))
    R("startingTrophies present: %s" % ci(pl.f_start.notna().sum(), len(pl)))
    # league transitions within focal sequences (consecutive PoL battles in the log)
    trans = []
    for f, g in p.groupby("focal"):
        lg = g.league.values; rs = g.result.values
        tt = g.t.values
        for i in range(1, len(g)):
            if lg[i] != lg[i - 1]:
                trans.append((lg[i - 1], lg[i], rs[i - 1], pd.to_datetime(tt[i - 1], unit="s"), pd.to_datetime(tt[i], unit="s")))
    T = pd.DataFrame(trans, columns=["from", "to", "last_result", "t_before", "t_after"])
    if len(T):
        rst = T[T.to < T["from"] - 1]
        R("Drops of 2+ leagues between consecutive PoL battles (season reset?): %d; dates after the drop: %s" % (
            len(rst), rst.t_after.dt.date.value_counts().sort_index().to_dict()))
        R("  timestamps straddling the drops (latest before / earliest after): %s / %s" % (
            rst.t_before.max() if len(rst) else "-", rst.t_after.min() if len(rst) else "-"))
        T = T[T.to >= T["from"] - 1]
    if len(T):
        R("League changes between consecutive PoL battles: %d" % len(T))
        R(T.groupby(["from", "to"]).size().to_string())
        up = T[T.to > T["from"]]; dn = T[T.to < T["from"]]
        R("  promotions after a win: %s ; demotions after a loss: %s" % (ci((up.last_result == 1).sum(), len(up)), ci((dn.last_result == 0).sum(), len(dn))))
        R("  demotions by league left: %s" % dn["from"].value_counts().sort_index().to_dict())
    # full league traversals: first battle in league L (entered by promotion) .. promotion to L+1
    segs = []
    for f, g in p.groupby("focal"):
        lg = g.league.values; rs = g.result.values
        starts = [i for i in range(1, len(g)) if lg[i] == lg[i - 1] + 1]
        for s0 in starts:
            L = lg[s0]
            for e in range(s0 + 1, len(g)):
                if lg[e] != L:
                    if lg[e] == L + 1:
                        w = int((rs[s0:e] == 1).sum()); l_ = int((rs[s0:e] == 0).sum())
                        segs.append((L, w, l_, w - l_))
                    break
    G = pd.DataFrame(segs, columns=["league", "wins", "losses", "net"])
    need = {1: 11, 2: 11, 3: 11, 4: 10, 5: 10, 6: 10}
    if len(G):
        R("Complete league traversals observed (entered by promotion, left by promotion): %d" % len(G))
        for L, h in G.groupby("league"):
            R("  league %d (template needs %s net steps): net wins-losses %s; share net == needed: %s" % (
                L, need.get(L), h.net.value_counts().sort_index().to_dict(), ci((h.net == need.get(L)).sum(), len(h))))
    # step-ladder simulation from the season reset with the datamined parameters
    drops = []
    for f, g in p.groupby("focal"):
        lg = g.league.values; tt = g.t.values
        for i in range(1, len(g)):
            if lg[i] < lg[i - 1] - 1:
                drops.append(tt[i])
    reset_t = min(drops) if drops else None
    if reset_t is not None:
        R("Season reset (earliest post-reset battle seen after a 2+ league drop): %s UTC" % pd.to_datetime(reset_t, unit="s"))
        START = [0, 11, 22, 33, 43, 53, 63]
        MULT = {1: 1, 2: 1, 3: 1, 4: 1, 5: 4, 6: 5, 7: 6}
        lastL = foc.set_index("tag").pol_last_league.to_dict() if "pol_last_league" in foc.columns else {}
        def league_of(steps):
            return max(i + 1 for i, s0 in enumerate(START) if steps >= s0)
        def simulate(res, M, floors):
            steps = 0; mult = M; out = []; floor = 0
            for r in res:
                L = league_of(steps); out.append(L)
                if L >= 7:
                    break
                if r == 1:
                    steps += mult; mult = max(1, mult - 1)
                elif r == 0:
                    steps = max(floor, steps - 1)
                if floors and league_of(steps) <= 3:
                    floor = max(floor, START[league_of(steps) - 1])
            return out
        rows = []
        for f, g in p.groupby("focal"):
            if g.t.min() >= reset_t - 3600:
                continue                       # log does not reach back to the reset
            post = g[g.t >= reset_t]
            if len(post) < 3 or post.league.iloc[0] != 1:
                continue
            M0 = MULT.get(int(lastL.get(f) or 1), 1)
            obs = post.league.tolist(); res = post.result.tolist()
            for nm, M, fl in [("datamine: multiplier by last-season league, -1 per loss, no floor", M0, False),
                              ("datamine + league floors in leagues 1-3", M0, True),
                              ("no season-reset multiplier, -1 per loss", 1, False)]:
                sim = simulate(res, M, fl)
                k = len(sim)
                rows.append((nm, f, M0, sum(a == b for a, b in zip(sim, obs[:k])), k))
        Q = pd.DataFrame(rows, columns=["variant", "focal", "M0", "match", "n"])
        if len(Q):
            R("Step-ladder simulation from the reset for players whose log covers the whole season so far (%d players):" % Q.focal.nunique())
            for nm, h in Q.groupby("variant", sort=False):
                R("  %-68s battles with league predicted exactly: %s; players fully matched: %s" % (
                    nm, ci(h.match.sum(), h.n.sum()), ci((h.match == h.n).sum(), len(h))))
            h = Q[Q.variant.str.startswith("datamine: ")]
            R("  by multiplier (last-season league): " + "; ".join("M=%d: %s" % (k, ci(g.match.sum(), g.n.sum())) for k, g in h.groupby("M0")))
    R("\nCard level cap check (normalised level = level + 16 - maxLevel; API shows uncapped levels):")
    for L, h in p.groupby("league"):
        R("  league %d: max card level per deck %s; mean deck level %.2f" % (L, h.f_max_lvl.value_counts().sort_index().to_dict(), h.f_avg_lvl_raw.mean()))
    R("PoL opponent deck level - own (uncapped): " + "; ".join("L%d %s" % (L, mean_ci(h.lvl_diff_raw)) for L, h in u[u["mode"] == "pol"].groupby("league")))
    R("PoL opponent King Tower - own: " + "; ".join("L%d %s" % (L, mean_ci(h.kt_diff)) for L, h in u[u["mode"] == "pol"].groupby("league")))
    R("PoL win rate by own-minus-opponent deck level (uncapped, all leagues):")
    q = u[(u["mode"] == "pol") & (u.result != 0.5)].copy()
    q["lb"] = pd.cut(-q.lvl_diff_raw, [-9, -1, -0.5, -0.125, 0.125, 0.5, 1, 9])
    for k, h in q.groupby("lb", observed=True):
        R("  own-opp %s: %s" % (k, ci((h.result == 1).sum(), len(h))))
    z = q[(q.lvl_diff_cap15.abs() < 1e-9) & (q.lvl_diff_raw.abs() > 1e-9)]
    R("Cap test: battles whose decks are equal after capping at 15 but differ uncapped (n=%d): win rate when own deck higher uncapped %s; lower %s" % (
        len(z), ci((z[z.lvl_diff_raw < 0].result == 1).sum(), (z.lvl_diff_raw < 0).sum()), ci((z[z.lvl_diff_raw > 0].result == 1).sum(), (z.lvl_diff_raw > 0).sum())))
    import statsmodels.formula.api as smf
    try:
        fit = smf.logit("win ~ own_raw + own_cap15", data=q.assign(win=(q.result == 1).astype(int), own_raw=-q.lvl_diff_raw, own_cap15=-q.lvl_diff_cap15)).fit(disp=0)
        R("  logit win ~ own-opp level uncapped + own-opp level capped at 15: coef uncapped %.2f (p=%.3g), capped %.2f (p=%.3g)" % (
            fit.params.own_raw, fit.pvalues.own_raw, fit.params.own_cap15, fit.pvalues.own_cap15))
    except Exception as e:
        R("  logit failed", e)
    q["kb"] = (-q.kt_diff).clip(-3, 3)
    R("PoL win rate by own-minus-opponent King Tower: " + "; ".join("%+d: %s" % (k, ci((h.result == 1).sum(), len(h))) for k, h in q.dropna(subset=["kb"]).groupby("kb")))
    d6 = u[(u["mode"] == "duel")]
    if len(d6):
        R("\n## Royal Duel (competitiveDuel): %d unique battles; startingTrophies %s; trophyChange winners %s losers %s; rounds %s" % (
            len(d6), d6.f_start.describe().round(1).to_dict(), d6[d6.result == 1].f_change.value_counts(dropna=False).head(4).to_dict(),
            d6[d6.result == 0].f_change.value_counts(dropna=False).head(4).to_dict(), d6.n_rounds.value_counts().to_dict()))
        R("  bot share: %s; max card level per deck %s" % (ci(d6.o_bot.sum(), d6.o_bot.notna().sum()), d6.f_max_lvl.value_counts().sort_index().to_dict()))
    R.save("ranked_rating.txt")

    # ================================================================ hand-off
    drop = [c for c in ["FP", "score", "prof_status", "log_status", "o_fetched", "ol_n", "ol_oldest", "p_kt", "p_exp", "p_clan",
                        "p_years", "p_teamplayer", "p_battles", "wl", "p_name", "p_trophies", "p_totdon", "has_prof"] + [s for s, _ in SIGNALS] if c in m.columns]
    H = m.drop(columns=drop).rename(columns={"o_pol_league_now": "o_pol_league_now", "o_pol_rating_now": "o_pol_rating_now"})
    write_table(H, "ranked_battles")
    print("hand-off rows", len(H), "cols", len(H.columns))
    open(os.path.join(RES, "ranked_columns.txt"), "w").write("\n".join("%s\t%s" % (c, str(H[c].dtype)) for c in H.columns))

if __name__ == "__main__":
    main()
