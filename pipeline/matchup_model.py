"""Task 1: deck matchup model.

Fits ridge (L2) logistic models of the focal player's win on
  base   = card-level terms (avg/min level diff, evo/hero count diff, king-tower HP diff, trophy band)
  + deck = archetype strengths + antisymmetric archetype-pair interactions (optionally an expert-prior term)
         or card/evo token strengths + antisymmetric card-pair interactions
The deck terms are shrunk toward 0 (= 50%), the base terms are nearly unpenalised (column scaling).
Matchups are fitted on HUMAN-vs-HUMAN battles. Cross-fitting: players are split into 5 folds; every battle
(human or bot opponent) is scored only by models trained on the other 4 folds, so a battle's outcome
(and its player's other outcomes) never informs its own expected matchup.

Outputs: data/matchup_scores.parquet (out-of-fold deck logits per battle), data/matchup_params.json/.npz (per-fold
parameters for re-scoring arbitrary deck pairs), results/matchup_model.txt, results/matchup_table.csv,
results/matchup_archetype_rules.txt
"""
import os, sys, pickle, time, warnings
import numpy as np, pandas as pd
import scipy.sparse as sp
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from joblib import Parallel, delayed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import write_table, write_params
from matchup_common import prep, base_features, ArchSpace, CardSpace, sigmoid, DATA, RES
from matchup_arch import RULES_TEXT, archetype_prior, ARCH_COUNTERS

warnings.filterwarnings("ignore")
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s, flush=True)

NF = 5
BASE_SCALE = 10.0
N_JOBS = int(os.environ.get("N_JOBS", 4))


def make_folds(b, seed=0):
    players = np.array(sorted(b.focal.unique()))
    rng = np.random.default_rng(seed)
    f = dict(zip(players, rng.integers(0, NF, len(players))))
    return b.focal.map(f).values


def design(blocks):
    """blocks: list of (matrix, scale). Returns scaled CSR and the scale vector."""
    mats, scales = [], []
    for M, s in blocks:
        M = sp.csr_matrix(M) if not sp.issparse(M) else M.tocsr()
        mats.append(M * s); scales.append(np.full(M.shape[1], s))
    return sp.hstack(mats).tocsr(), np.concatenate(scales)


def fit(X, y, C):
    m = LogisticRegression(C=C, solver="lbfgs", max_iter=5000, tol=1e-6)
    m.fit(X, y)
    return m.intercept_[0], m.coef_[0]


class Spec:
    """A model specification: builds its blocks for a set of rows."""
    def __init__(self, name, kinds, with_bot=False):
        self.name, self.kinds, self.with_bot = name, kinds, with_bot


def build_blocks(F, idx, kinds, with_bot, hp):
    """F: dict of precomputed full matrices; idx: row indices; hp: dict of scales."""
    blocks = [(F["base_bot"] if with_bot else F["base"], BASE_SCALE)]
    names = ["base"]
    if "arch" in kinds:
        blocks += [(F["a_main"], 1.0), (F["a_pair"], hp.get("ps", 1.0))]; names += ["a_main", "a_pair"]
    if "prior" in kinds:
        blocks += [(F["prior"], 3.0)]; names += ["prior"]
    if "card" in kinds:
        blocks += [(F["c_main"], 1.0)]; names += ["c_main"]
    if "cpair" in kinds:
        blocks += [(F["c_pair"], hp.get("ps", 1.0))]; names += ["c_pair"]
    if "rule" in kinds:
        blocks += [(F["rule"], 3.0)]; names += ["rule"]
    blocks = [(M[idx], s) for M, s in blocks]
    sizes = [M.shape[1] for M, _ in blocks]
    X, scales = design(blocks)
    return X, scales, names, sizes


def split_coef(w, scales, names, sizes):
    w = w * scales
    out, k = {}, 0
    for n, s in zip(names, sizes):
        out[n] = w[k:k + s]; k += s
    return out


def deck_logit(F, idx, coefs):
    z = np.zeros(len(idx))
    for n in ["a_main", "a_pair", "prior", "c_main", "c_pair", "rule"]:
        if n in coefs:
            z += F[n][idx] @ coefs[n]
    return np.asarray(z).ravel()


def run_fold(F, y, train, test, kinds, with_bot, hp):
    X, sc, names, sizes = build_blocks(F, train, kinds, with_bot, hp)
    a0, w = fit(X, y[train], hp["C"])
    co = split_coef(w, sc, names, sizes)
    Xt, _, _, _ = build_blocks(F, test, kinds, with_bot, hp)
    z = a0 + Xt @ (w)
    return np.asarray(z).ravel(), deck_logit(F, test, co), a0, co


def main():
    t0 = time.time()
    b = prep(force=True)
    P("# Matchup model (main Trophy Road ladder)\n")
    P("Battles: %d (%d vs humans, %d vs bots), focal players %d" % (len(b), (b.bot == 0).sum(), (b.bot == 1).sum(), b.focal.nunique()))
    archs = sorted(set(b.fa) | set(b.oa))
    AS = ArchSpace(archs)
    CS = CardSpace(b)
    P("Archetypes (%d): %s" % (len(archs), ", ".join(archs)))
    P("Cards: %d base, %d tokens incl. evo/hero; card pairs: %d" % (CS.C, len(CS.tokens), CS.P))
    open(os.path.join(RES, "matchup_archetype_rules.txt"), "w", encoding="utf-8").write(
        RULES_TEXT + "\n\nExpert counter lists (opponent cards that counter each archetype's win condition):\n" +
        "\n".join("  %-18s: %s" % (k, ", ".join(sorted(v))) for k, v in ARCH_COUNTERS.items()) +
        "\n\nExpert archetype priors (logit, + = row favoured): siege (X-Bow, Mortar) -1 vs heavy beatdown "
        "(Golem, Giant Beatdown, Lava/Balloon, Elixir Golem, Electro Giant), +1 vs bridge spam (Pekka Bridge Spam, "
        "Bridge Spam, Royal Hogs, Ram Rider); Golem -1 vs Pekka Bridge Spam / Pekka.\n"
        "Rule-based counter score (opponent advantage) = #opp cards countering my win condition - #my cards countering "
        "theirs + prior(opp vs me). Lava/Balloon counts anti-air cards beyond 2; Log Bait counts small spells beyond 1; "
        "Graveyard counts Poison twice; each count capped at 4.\n")

    # ---- full design matrices
    F = {}
    Bh, bn = base_features(b, with_bot=False); F["base"] = sp.csr_matrix(Bh)
    Bb, bbn = base_features(b, with_bot=True); F["base_bot"] = sp.csr_matrix(Bb)
    F["a_main"], F["a_pair"] = AS.X(b.fa.values, b.oa.values)
    F["prior"] = sp.csr_matrix(b.prior.values[:, None].astype(float))
    F["rule"] = sp.csr_matrix(-b.rule.clip(-4, 4).values[:, None].astype(float))  # focal perspective
    cm, cpair, FB, OB, FT, OT = CS.X(b.f_cards.values, b.o_cards.values)
    F["c_main"], F["c_pair"] = cm, cpair
    P("design built in %.0fs" % (time.time() - t0))

    y = b.win.values
    fold = make_folds(b)
    b["fold"] = fold
    hum = (b.bot == 0).values

    specs = {
        "base": (["base"], False, [{"C": 1.0}]),
        "rule": (["rule"], False, [{"C": c} for c in [0.01, 0.1, 1.0]]),
        "arch": (["arch"], False, [{"C": c, "ps": ps} for c in [0.003, 0.01, 0.03, 0.1] for ps in [0.5, 1.0]]),
        "arch_prior": (["arch", "prior"], False, [{"C": c, "ps": ps} for c in [0.003, 0.01, 0.03, 0.1] for ps in [0.5, 1.0]]),
        "card": (["card"], False, [{"C": c} for c in [0.003, 0.01, 0.03, 0.1]]),
        "card_pair": (["card", "cpair"], False, [{"C": c, "ps": ps} for c in [0.003, 0.01, 0.03] for ps in [0.1, 0.25, 0.5]]),
        # all battles (bots included, bot terms in the base)
        "base_all": (["base"], True, [{"C": 1.0}]),
        "arch_all": (["arch"], True, [{"C": c, "ps": ps} for c in [0.003, 0.01, 0.03] for ps in [0.5, 1.0]]),
        "card_pair_all": (["card", "cpair"], True, [{"C": c, "ps": ps} for c in [0.003, 0.01, 0.03] for ps in [0.1, 0.25]]),
    }

    if os.environ.get("QUICK"):
        specs = {k: (v[0], v[1], v[2][:1]) for k, v in specs.items()}
    jobs = []
    for sname, (kinds, wb, grid) in specs.items():
        for gi, hp in enumerate(grid):
            for k in range(NF):
                tr_mask = (fold != k) & (np.ones(len(b), bool) if wb else hum)
                jobs.append((sname, gi, k, np.where(tr_mask)[0], np.where(fold == k)[0], kinds, wb, hp))
    P("fitting %d fold models with %d workers ..." % (len(jobs), N_JOBS))
    res = Parallel(n_jobs=N_JOBS, verbose=0)(delayed(run_fold)(F, y, tr, te, kinds, wb, hp)
                                            for (_, _, _, tr, te, kinds, wb, hp) in jobs)
    P("fits done in %.0fs" % (time.time() - t0))

    # assemble out-of-fold predictions per (spec, grid point)
    oof = {}
    for (sname, gi, k, tr, te, kinds, wb, hp), (z, dz, a0, co) in zip(jobs, res):
        d = oof.setdefault((sname, gi), {"z": np.full(len(b), np.nan), "dz": np.full(len(b), np.nan), "co": {}, "hp": hp})
        d["z"][te] = z; d["dz"][te] = dz; d["co"][k] = (a0, co)

    def metrics(z, mask):
        p = sigmoid(z[mask])
        return log_loss(y[mask], p), roc_auc_score(y[mask], p), np.mean((p - y[mask]) ** 2)

    best = {}
    P("\n## Held-out (cross-fitted, 5 folds by player) prediction of battle outcome")
    P("Human-opponent battles for *_h specs (trained on humans only); all battles for *_all specs (bot terms in base).")
    P("| model | best hyper-params | log loss | AUC | Brier | n |"); P("|---|---|---|---|---|---|")
    allm = np.ones(len(b), bool)
    for sname, (kinds, wb, grid) in specs.items():
        mask = allm if wb else hum
        scores = [(metrics(oof[(sname, gi)]["z"], mask)[0], gi) for gi in range(len(grid))]
        ll, gi = min(scores)
        best[sname] = gi
        m = metrics(oof[(sname, gi)]["z"], mask)
        P("| %s | %s | %.4f | %.4f | %.4f | %d |" % (sname, oof[(sname, gi)]["hp"], m[0], m[1], m[2], mask.sum()))
    P("(Hyper-parameters chosen by the same cross-validated log loss; one or two scalars, so the optimism is negligible.)")
    # metrics on bot battles using the human-trained deck terms: does the deck score predict wins vs bots?
    P("\nDo human-trained deck scores predict outcomes against bots? Logistic fit of win ~ base_all logit + deck logit on bot battles:")
    bm = ~hum
    for sname in ["arch", "card_pair", "rule"]:
        dz = oof[(sname, best[sname])]["dz"]
        zb = oof[("base_all", 0)]["z"]
        Xb = np.column_stack([zb[bm], dz[bm]])
        lr = LogisticRegression(C=1e6, max_iter=2000).fit(Xb, y[bm])
        P("  %s: coefficient on deck logit %.2f (1 = same effect as among humans); AUC base %.4f -> base+deck %.4f" % (
            sname, lr.coef_[0][1], roc_auc_score(y[bm], zb[bm]), roc_auc_score(y[bm], lr.decision_function(Xb))))

    # ---- save out-of-fold deck scores and per-fold params
    sc = pd.DataFrame({"bkey": b.bkey.values, "focal": b.focal.values, "fold": fold})
    for sname in ["arch", "arch_prior", "card", "card_pair", "rule", "arch_all", "card_pair_all"]:
        sc["dz_" + sname] = oof[(sname, best[sname])]["dz"]
    sc["z_base"] = oof[("base", 0)]["z"]; sc["z_base_all"] = oof[("base_all", 0)]["z"]
    write_table(sc, "matchup_scores")
    params = {"archs": AS.archs, "cards": CS.cards, "tokens": CS.tokens, "folds": {}}
    for k in range(NF):
        a_co = oof[("arch", best["arch"])]["co"][k][1]
        ap_co = oof[("arch_prior", best["arch_prior"])]["co"][k][1]
        c_co = oof[("card_pair", best["card_pair"])]["co"][k][1]
        params["folds"][k] = {
            "arch_L": AS.table(a_co["a_main"], a_co["a_pair"], 0.0), "arch_s": a_co["a_main"],
            "arch_prior_s": ap_co["a_main"],
            "arch_prior_L": AS.table(ap_co["a_main"], ap_co["a_pair"], float(ap_co["prior"][0])),
            "card_main": c_co["c_main"], "card_C": CS.pair_matrix(c_co["c_pair"]),
        }
    write_params(params)
    # sanity: re-scoring from params reproduces the oof deck logits
    fi = np.array([AS.ix[a] for a in b.fa]); oi = np.array([AS.ix[a] for a in b.oa])
    re_a = np.array([params["folds"][k]["arch_L"][i, j] for k, i, j in zip(fold, fi, oi)])
    P("\nre-scoring check (arch): max abs diff %.2e" % np.nanmax(np.abs(re_a - sc.dz_arch.values)))
    FTd, OTd, FBd, OBd = FT.toarray(), OT.toarray(), FB.toarray(), OB.toarray()
    re_c = np.zeros(len(b))
    for k in range(NF):
        m = fold == k; pk = params["folds"][k]
        re_c[m] = (FTd[m] - OTd[m]) @ pk["card_main"] + np.einsum("ij,jk,ik->i", FBd[m], pk["card_C"], OBd[m])
    P("re-scoring check (card_pair): max abs diff %.2e" % np.nanmax(np.abs(re_c - sc.dz_card_pair.values)))

    # ---- deck-score spread
    P("\n## How much do matchups matter? (out-of-fold deck-only expected win prob of the focal player, human battles)")
    for sname in ["arch", "arch_prior", "card", "card_pair"]:
        p = sigmoid(sc["dz_" + sname].values[hum])
        P("  %-10s: SD %.1f pp; 5-95%% range %.1f..%.1f%%; share <40%%: %.1f%%, >60%%: %.1f%%" % (
            sname, 100 * p.std(), 100 * np.percentile(p, 5), 100 * np.percentile(p, 95), 100 * (p < 0.4).mean(), 100 * (p > 0.6).mean()))
    P("  Correlation between deck scores (all battles): ")
    cc = sc[["dz_arch", "dz_arch_prior", "dz_card", "dz_card_pair", "dz_arch_all", "dz_card_pair_all"]].assign(
        rule_focal=-b.rule.values).corr().round(2)
    P(cc.to_string())

    # ---- final full fit for the archetype table + player-cluster bootstrap CIs
    kinds, _, grid = specs["arch"]; hp = grid[best["arch"]]
    hidx = np.where(hum)[0]
    Xh, scl, names, sizes = build_blocks(F, hidx, kinds, False, hp)
    yh = y[hidx]
    a0, w = fit(Xh, yh, hp["C"])
    co_full = split_coef(w, scl, names, sizes)
    L_full = AS.table(co_full["a_main"], co_full["a_pair"], 0.0)
    P("\nFull-data base coefficients (human battles): " + ", ".join("%s=%.3f" % (n, v) for n, v in zip(bn, co_full["base"])))
    hf = b.focal.values[hidx]
    players = np.unique(hf)
    by_p = pd.Series(np.arange(len(hidx))).groupby(hf).apply(lambda s: s.values).to_dict()
    NB = 10 if os.environ.get("QUICK") else 200
    rng = np.random.default_rng(12345)
    boots = [np.concatenate([by_p[p] for p in rng.choice(players, len(players), replace=True)]) for _ in range(NB)]
    ws = Parallel(n_jobs=N_JOBS)(delayed(fit)(Xh[ix], yh[ix], hp["C"]) for ix in boots)
    Ls = []
    for a0b, wb_ in ws:
        cob = split_coef(wb_, scl, names, sizes)
        Ls.append(AS.table(cob["a_main"], cob["a_pair"], 0.0))
    Ls = np.stack(Ls)
    lo = np.percentile(sigmoid(Ls), 2.5, axis=0); hi = np.percentile(sigmoid(Ls), 97.5, axis=0)
    Pm = sigmoid(L_full)

    # raw counts (human battles)
    hb = b[hum]
    rows = []
    for i, a in enumerate(AS.archs):
        for j, c in enumerate(AS.archs):
            g1 = hb[(hb.fa == a) & (hb.oa == c)]; g2 = hb[(hb.fa == c) & (hb.oa == a)]
            n = len(g1) + len(g2); w = g1.win.sum() + (len(g2) - g2.win.sum())
            ga = b[(b.fa == a) & (b.oa == c)]; gb = b[(b.fa == c) & (b.oa == a)]
            rows.append({"arch_a": a, "arch_b": c, "n_human_battles": n, "raw_winrate_a": (w / n) if n else np.nan,
                         "model_winrate_a": Pm[i, j], "ci95_lo": lo[i, j], "ci95_hi": hi[i, j],
                         "expert_prior_logit": archetype_prior(a, c), "n_all_battles": len(ga) + len(gb)})
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(RES, "matchup_table.csv"), index=False, float_format="%.4f")
    P("\n## Archetype x archetype table (human-vs-human, equal card levels, %d player-cluster bootstrap reps)" % NB)
    P("Overall archetype strength (mean model win rate vs all archetypes, weighted by opponent-archetype frequency):")
    freq = b.oa.value_counts(normalize=True).reindex(AS.archs).fillna(0).values
    strength = (Pm * freq[None, :]).sum(1)
    strength_b = (sigmoid(Ls) * freq[None, None, :]).sum(2)
    for i in np.argsort(-strength):
        P("  %-28s %.1f%% [%.1f-%.1f]  (decks in data: %d)" % (AS.archs[i], 100 * strength[i],
          100 * np.percentile(strength_b[:, i], 2.5), 100 * np.percentile(strength_b[:, i], 97.5),
          int((b.fa == AS.archs[i]).sum() + (b.oa == AS.archs[i]).sum())))
    u = tab[tab.arch_a < tab.arch_b].copy()
    u["dev"] = (u.model_winrate_a - 0.5).abs()
    u["sig"] = (u.ci95_lo > 0.5) | (u.ci95_hi < 0.5)
    P("\nMost lopsided archetype matchups (CI excludes 50%%: %d of %d pairs):" % (u.sig.sum(), len(u)))
    P("| A | B | model P(A wins) [95% CI] | raw human WR of A (n) | expert prior |"); P("|---|---|---|---|---|")
    for r in u.sort_values("dev", ascending=False).head(25).itertuples():
        a, c, p, l_, h_ = r.arch_a, r.arch_b, r.model_winrate_a, r.ci95_lo, r.ci95_hi
        raw, n = r.raw_winrate_a, r.n_human_battles
        if p < 0.5:
            a, c, p, l_, h_, raw = c, a, 1 - p, 1 - h_, 1 - l_, 1 - raw
        P("| %s | %s | %.1f%% [%.1f-%.1f]%s | %.1f%% (%d) | %+.0f |" % (a, c, 100 * p, 100 * l_, 100 * h_, " *" if r.sig else "",
          100 * raw, n, archetype_prior(a, c)))
    P("Spread of pairwise interaction: SD of model logit over off-diagonal pairs %.3f (=%.1f pp around 50%%)" % (
        np.std(L_full[np.triu_indices(len(archs), 1)]), 100 * np.std(Pm[np.triu_indices(len(archs), 1)])))

    # ---- expert prior agreement
    P("\n## Expert priors vs data")
    pr = tab[(tab.arch_a < tab.arch_b) & (tab.expert_prior_logit != 0)]
    agree = np.sign(pr.model_winrate_a - 0.5) == np.sign(pr.expert_prior_logit)
    P("Archetype pairs with a non-zero expert prior: %d; data agrees in direction for %d" % (len(pr), agree.sum()))
    for r in pr.itertuples():
        a, c, p, l_, h_ = r.arch_a, r.arch_b, r.model_winrate_a, r.ci95_lo, r.ci95_hi
        if r.expert_prior_logit < 0:
            a, c, p, l_, h_ = c, a, 1 - p, 1 - h_, 1 - l_
        P("  expert: %-18s favoured vs %-18s data: %.1f%% [%.1f-%.1f] (n=%d)" % (a, c, 100 * p, 100 * l_, 100 * h_, r.n_human_battles))
    taus = [float(oof[("arch_prior", best["arch_prior"])]["co"][k][1]["prior"][0]) for k in range(NF)]
    P("Empirical-Bayes weight on the expert archetype prior (arch_prior model, per fold): %s" % ", ".join("%.3f" % t for t in taus))
    rc = [float(oof[("rule", best["rule"])]["co"][k][1]["rule"][0]) for k in range(NF)]
    P("Rule-based counter score coefficient (logit per counter-score unit, focal perspective; positive = rule agrees), per fold: %s" % ", ".join("%.3f" % t for t in rc))
    P("Correlation of rule score (opp advantage) with data-driven opp advantage (-deck logit): arch %.3f, card_pair %.3f" % (
        np.corrcoef(b.rule, -sc.dz_arch)[0, 1], np.corrcoef(b.rule, -sc.dz_card_pair)[0, 1]))
    # rule score bins vs raw human win rate after base adjustment
    hb2 = b[hum].assign(z=sc.z_base.values[hum])
    hb2["rb"] = hb2.rule.clip(-3, 3).round()
    g = hb2.groupby("rb").agg(n=("win", "size"), wr=("win", "mean"), exp=("z", lambda z: sigmoid(z).mean()))
    P("Human battles by rule score (opp advantage, rounded, clipped +-3): actual vs level-only expected win rate:")
    for k2, r in g.iterrows():
        P("  %+d: n=%d actual %.1f%% expected %.1f%% diff %+.1f pp" % (k2, r.n, 100 * r.wr, 100 * r.exp, 100 * (r.wr - r.exp)))

    # ---- strongest card-pair interactions (full-fold average)
    Cavg = np.mean([params["folds"][k]["card_C"] for k in range(NF)], axis=0)
    cnt = (FBd.T @ OBd) + (OBd.T @ FBd)
    iu = np.triu_indices(CS.C, 1)
    order = np.argsort(-np.abs(Cavg[iu]))
    P("\n## Strongest card-vs-card interactions (card_pair model, fold average; logit, + = row card's deck favoured when facing the column card)")
    shown = 0
    for k in order:
        i, j = iu[0][k], iu[1][k]
        if cnt[i, j] < 300: continue
        v = Cavg[i, j]
        a, c = (CS.cards[i], CS.cards[j]) if v > 0 else (CS.cards[j], CS.cards[i])
        P("  %-18s vs %-18s %+.3f logit (~%+.1f pp)  co-occurrences %d" % (a, c, abs(v), 100 * (sigmoid(abs(v)) - 0.5), cnt[i, j]))
        shown += 1
        if shown >= 20: break
    P("\nTotal runtime %.0fs" % (time.time() - t0))
    open(os.path.join(RES, "matchup_model.txt"), "w", encoding="utf-8").write("\n".join(OUT))


if __name__ == "__main__":
    main()
