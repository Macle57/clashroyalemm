"""Bot detection: ground truth from battle-log reciprocity, evaluation of cheaper signals,
final classifier, reference false-positive rates. Writes results/bots.txt and data/labels.parquet."""
import os, sys, sqlite3
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, write_table, exists as table_exists
from crapi import DATA_DIR, RES_DIR, Client, enc_tag
from botfeat import add_opp_features, SIGNALS, MIN_EXP_FOR_KT, NAME_RE
from build import profile_features

DATA = DATA_DIR; RES = RES_DIR
os.makedirs(RES, exist_ok=True)
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s)

def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def fmt_ci(k, n):
    lo, hi = wilson(k, n)
    return "%.1f%% [%.1f-%.1f] (%d/%d)" % (100 * k / n if n else np.nan, 100 * lo, 100 * hi, k, n)

CORE = ["s_never_clan", "s_no_years", "s_exp_min_kt", "s_no_clan"]

def fingerprint(o):
    return o.s_never_clan & o.s_no_years & o.s_exp_min_kt & o.s_no_clan

def main():
    b = read_table("battles")
    o = add_opp_features(read_table("opps"))
    o["FP"] = fingerprint(o)
    o["score"] = o[CORE].sum(axis=1)
    b = b[~b.dup & ~b.is_referrer_battle]
    m = b.merge(o, on="o_tag", how="left")
    m["age_h"] = (m.o_fetched - m.t) / 3600
    m["span_h"] = (m.o_fetched - m.ol_oldest) / 3600

    P("# Bot detection results\n")
    P("Ladder battles (deduplicated, referrer battles removed):", len(m), " distinct opponents:", m.o_tag.nunique())
    P("Opponent profile status:", o.prof_status.value_counts(dropna=False).to_dict())
    P("Reciprocity outcome per battle:", m.recip.value_counts().to_dict())

    # ---------------- ground truth (per battle)
    gt = pd.Series(np.nan, index=m.index, dtype=object)
    gt[m.recip.isin(["missing_shortlog", "missing_emptylog"])] = "bot"
    gt[(m.recip == "present") & (m.span_h > 24)] = "human"
    gt[(m.recip == "present") & (m.span_h <= 24)] = "present_transient"
    m["truth"] = gt
    P("\n## Ground truth")
    P("bot   = battle missing from the opponent's own battle log while that log has <25 entries (or is empty)")
    P("human = battle present in the opponent's log AND the log reaches back >24h (persistent history)")
    P("Counts per battle:", m.truth.value_counts(dropna=False).to_dict())

    # transient-log phenomenon: does presence depend on battle age for fingerprinted accounts?
    P("\n## Reciprocity vs battle age, split by profile fingerprint")
    m["ageb"] = pd.cut(m.age_h, [0, 1, 2, 4, 8, 24, 72, 1e5], labels=["<1h", "1-2h", "2-4h", "4-8h", "8-24h", "1-3d", ">3d"])
    sub = m[m.recip.isin(["present", "missing_shortlog", "missing_emptylog"])]
    for fp in (True, False):
        s = sub[sub.FP == fp]
        P(" fingerprint=%s:" % fp, "; ".join("%s present %s" % (a, fmt_ci((g.recip == "present").sum(), len(g)))
                                            for a, g in s.groupby("ageb", observed=True)))
    P(" log span (h) of fingerprinted opponents: median %.2f, p90 %.1f;  non-fingerprinted: median %.1f" % (
        m[m.FP & m.log_status.eq(200)].span_h.median(), m[m.FP & m.log_status.eq(200)].span_h.quantile(.9),
        m[~m.FP & m.log_status.eq(200)].span_h.median()))
    P(" log entries of fingerprinted opponents: median %d, share <25: %.1f%%" % (
        m[m.FP & m.log_status.eq(200)].ol_n.median(), 100 * (m[m.FP & m.log_status.eq(200)].ol_n < 25).mean()))

    # ---------------- per-opponent labelled set
    lab = m[m.truth.isin(["bot", "human"])].groupby("o_tag").truth.agg(lambda s: s.iloc[0] if s.nunique() == 1 else "conflict")
    P("\nLabelled opponents:", lab.value_counts().to_dict())
    L = o.set_index("o_tag").loc[lab[lab != "conflict"].index].copy()
    L["y"] = (lab[lab != "conflict"] == "bot").astype(int)
    P("\n## Signal evaluation (per labelled opponent; bots n=%d, humans n=%d)" % (L.y.sum(), (1 - L.y).sum()))
    P("| signal | recall on bots | false-positive rate on humans | precision at sample prevalence |")
    P("|---|---|---|---|")
    sigs = SIGNALS + [("FP", "FINGERPRINT: never in a clan & no YearsPlayed badge & expLevel at KT minimum & no clan")]
    for s, desc in sigs:
        if s in ("s_log_short_recent",):
            pass
        v = L[s].fillna(False).astype(bool)
        tp = (v & (L.y == 1)).sum(); fp_ = (v & (L.y == 0)).sum()
        P("| %s | %s | %s | %s |" % (desc, fmt_ci(tp, L.y.sum()), fmt_ci(fp_, (L.y == 0).sum()),
                                     fmt_ci(tp, tp + fp_) if tp + fp_ else "n/a"))
    P("\n## Hand-check recipes (combinations a player can read off a profile)")
    L["wl45"] = L.wl < 0.45
    recipes = [
        ("A: no clan AND no 'Years Played' badge", L.s_no_clan & L.s_no_years),
        ("B: A AND career win rate < 45%", L.s_no_clan & L.s_no_years & L.wl45),
        ("C: no clan AND XP level exactly at the minimum for its King Tower level", L.s_no_clan & L.s_exp_min_kt),
        ("D: no clan AND donations > 0 but 'Team Player' achievement not earned", L.s_no_clan & L.s_donate_no_clan),
        ("E: A AND C (full fingerprint)", L.FP),
    ]
    P("| recipe | recall on bots | false-positive rate on humans | precision |"); P("|---|---|---|---|")
    for nm, v in recipes:
        v = v.fillna(False).astype(bool)
        tp = int((v & (L.y == 1)).sum()); fp_ = int((v & (L.y == 0)).sum())
        P("| %s | %s | %s | %s |" % (nm, fmt_ci(tp, int(L.y.sum())), fmt_ci(fp_, int((L.y == 0).sum())), fmt_ci(tp, tp + fp_)))
    P("Bot career stats: win rate median %.2f (IQR %.2f-%.2f), battles median %d; humans: win rate median %.2f, battles median %d" % (
        L[L.y == 1].wl.median(), L[L.y == 1].wl.quantile(.25), L[L.y == 1].wl.quantile(.75), L[L.y == 1].p_battles.median(),
        L[L.y == 0].wl.median(), L[L.y == 0].p_battles.median()))

    P("\nScore (# of the 4 core signals) vs label:")
    P(pd.crosstab(L.score, L.y).to_string())

    # humans that hit the fingerprint / bots that miss it
    hfp = L[(L.y == 0) & L.FP]
    P("\nHumans matching the fingerprint:", len(hfp))
    if len(hfp):
        P(hfp[["p_name", "p_exp", "p_kt", "p_battles", "wl", "ol_n"]].head(20).to_string())
    bmiss = L[(L.y == 1) & ~L.FP]
    P("Bots missing the fingerprint:", len(bmiss))
    if len(bmiss):
        P(bmiss[["p_name", "prof_status", "p_exp", "p_kt", "p_clan", "p_years", "p_teamplayer", "p_battles", "wl"]].head(20).to_string())

    # ---------------- logistic model for comparison (5-fold CV)
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import cross_val_predict
        from sklearn.metrics import roc_auc_score
        feats = [s for s, _ in SIGNALS if s not in ("s_log_short_recent", "s_log_ladder_only", "s_prof404")]
        X = L[feats].fillna(False).astype(float).values
        pr = cross_val_predict(LogisticRegression(max_iter=1000, C=1.0), X, L.y.values, cv=5, method="predict_proba")[:, 1]
        P("\nLogistic regression on profile-only signals, 5-fold CV AUC: %.4f" % roc_auc_score(L.y, pr))
        P("Fingerprint rule as a classifier: accuracy %.4f" % ((L.FP.astype(int) == L.y).mean()))
    except Exception as e:
        P("sklearn failed", e)

    # ---------------- battle-only (what you can see without a profile lookup)
    P("\n## Battle-only signals (no profile lookup) on labelled battles")
    lb = m[m.truth.isin(["bot", "human"])].copy(); lb["y"] = (lb.truth == "bot").astype(int)
    lb["b_noclan"] = lb.o_clan.isna()
    lb["b_name"] = lb.o_name.fillna("").map(lambda s: bool(NAME_RE.match(s)))
    lb["b_eqtr"] = lb.f_start == lb.o_start
    for s, d in [("b_noclan", "opponent shows no clan in the battle"), ("b_name", "generated-looking name"),
                 ("b_eqtr", "identical starting trophies")]:
        v = lb[s]; tp = (v & (lb.y == 1)).sum(); fp_ = (v & (lb.y == 0)).sum()
        P(" %-40s recall %s   FPR %s" % (d, fmt_ci(tp, lb.y.sum()), fmt_ci(fp_, (lb.y == 0).sum())))
    P(" P(bot | no clan shown) = %s" % fmt_ci(((lb.y == 1) & lb.b_noclan).sum(), lb.b_noclan.sum()))
    allb = m[m.prof_status == 200].copy(); allb["band"] = (allb.f_start.fillna(0) // 1000).clip(upper=13)
    P(" On all battles with a profile-labelled opponent: P(bot | no clan shown) by 1000-trophy band:")
    P("   " + "; ".join("%d+: %s" % (k * 1000, fmt_ci(int(g.FP.sum()), len(g))) for k, g in allb[allb.o_clan.isna()].groupby("band")))
    P(" P(bot | clan shown)    = %s" % fmt_ci(((lb.y == 1) & ~lb.b_noclan).sum(), (~lb.b_noclan).sum()))

    # ---------------- reference accounts (false-positive check on clearly real players)
    # Profiles come from the raw cache when it is present (and are saved as the reference_profiles table);
    # without the cache, the saved table is used.
    refp = os.path.join(DATA, "reference.sqlite")
    R = None
    if os.path.exists(refp) and os.path.exists(os.path.join(DATA, "cache.sqlite")):
        c = Client()
        ref = pd.read_sql("SELECT * FROM ref", sqlite3.connect(refp))
        rows = []
        for r in ref.itertuples():
            x = c.cached("/players/" + enc_tag(r.tag))
            if x and x[1]:
                d = profile_features(x[1]); d.update({"o_tag": r.tag, "source": r.source, "prof_status": x[0]})
                d.update({"log_status": np.nan, "o_fetched": np.nan, "ol_n": np.nan, "ol_oldest": np.nan, "ol_n_main_ladder": np.nan})
                rows.append(d)
        R = pd.DataFrame(rows)
        write_table(R, "reference_profiles")
    elif table_exists("reference_profiles"):
        R = read_table("reference_profiles")
    if R is not None:
        R = add_opp_features(R); R["FP"] = fingerprint(R)
        P("\n## False positives on reference (clearly real) accounts")
        for src, g in R.groupby("source"):
            P(" %-18s fingerprint flagged %s; >=3 core signals %s" % (src, fmt_ci(g.FP.sum(), len(g)), fmt_ci((g[CORE].sum(axis=1) >= 3).sum(), len(g))))
            for s in CORE:
                P("     %-16s %s" % (s, fmt_ci(g[s].sum(), len(g))))

    # ---------------- final labels for every opponent
    o["label"] = np.where(o.prof_status == 200, np.where(o.FP, "bot", "human"),
                          np.where(o.skipped_clan.fillna(False), "human", "unknown"))
    o["label_method"] = np.where(o.prof_status == 200, "profile_fingerprint",
                                 np.where(o.skipped_clan.fillna(False), "clan_shown_in_battle", "none"))
    P("Label method counts:", o.label_method.value_counts().to_dict())
    # clan-shown rule validated on every opponent with a profile (not only the reciprocity set)
    mm = m[m.prof_status == 200]
    cs = mm.o_clan.notna()
    P("Clan shown in battle -> fingerprint bot: %s ; no clan shown -> fingerprint bot: %s" % (
        fmt_ci(int((cs & mm.FP).sum()), int(cs.sum())), fmt_ci(int((~cs & mm.FP).sum()), int((~cs).sum()))))
    write_table(o[["o_tag", "label", "label_method", "FP", "score"]], "labels")
    P("\nFinal label distribution over all opponents:", o.label.value_counts().to_dict())
    # agreement on all battles with any reciprocity info
    a = m[m.truth.isin(["bot", "human"])]
    P("Per-battle agreement fingerprint vs ground truth: %s" % fmt_ci(((a.truth == "bot") == a.FP).sum(), len(a)))
    # distinct bot accounts reuse
    bots = m[m.FP]
    P("Bot battles: %d, distinct bot accounts: %d, max times one bot account was met: %d" % (
        len(bots), bots.o_tag.nunique(), bots.o_tag.value_counts().max() if len(bots) else 0))
    open(os.path.join(RES, "bots.txt"), "w", encoding="utf-8").write("\n".join(OUT))

if __name__ == "__main__":
    main()
