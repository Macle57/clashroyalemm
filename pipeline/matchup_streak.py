"""Tasks 2-3: does the opponent's deck matchup depend on the player's preceding streak?

Per battle, cross-fitted scores of the matchup (matchup_model.py; each battle is scored by the fold model that never
saw that player's battles): card / arch expected win prob (deck terms only), their pure pair-interaction parts,
opponent-deck general strength, and the expert rule-based counter score.

Main test ("excess"): actual score minus the mean score of the same player's deck against the other same-type
opponents met by OTHER sample players in the same 100-trophy bin x 12-h block. Dose-response on the streak
(L5+..W5+), cluster-robust SEs, and a permutation null (opponent decks shuffled within cells).
Also: bot decks vs same-cell human decks; unusual decks; power by injection; and the within player x deck FE
regression with an outcome-resimulation null showing its dynamic-panel bias.
Outputs results/matchup_streak.txt, results/matchup_streak_perm.csv, data/matchup_streak_null.npz.
"""
import os, sys, pickle, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, read_params
from matchup_common import prep, CardSpace, ArchSpace, sigmoid, DATA, RES
from matchup_arch import ARCH_COUNTERS, archetype_prior

OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s, flush=True)

NPERM = int(os.environ.get("NPERM", 2000))
CATS = ["L5+", "L4", "L3", "L2", "L1", "W1", "W2", "W3", "W4", "W5+"]
REF = "L1"


def cat_of(s):
    s = int(s)
    return ("W" if s > 0 else "L") + (str(abs(s)) + ("+" if abs(s) == 5 else ""))


# ------------------------------------------------------------------ scoring engine
class Scorer:
    """Re-scores (focal deck i, opponent deck perm[i]) with the fold model of focal i."""
    def __init__(self, b, params):
        self.b = b
        n = len(b)
        CS = CardSpace.__new__(CardSpace)
        CS.cards = params["cards"]; CS.tokens = params["tokens"]
        CS.cix = {c: i for i, c in enumerate(CS.cards)}; CS.tix = {c: i for i, c in enumerate(CS.tokens)}
        CS.C = len(CS.cards)
        FB, FT = CS.onehots(list(b.f_cards)); OB, OT = CS.onehots(list(b.o_cards))
        self.FB = FB.toarray().astype(np.float32); self.OB = OB.toarray().astype(np.float32)
        archs = params["archs"]; ix = {a: i for i, a in enumerate(archs)}
        self.fa = np.array([ix[a] for a in b.fa]); self.oa = np.array([ix[a] for a in b.oa])
        self.fold = b.fold.values
        F = params["folds"]; nf = len(F)
        self.L = np.stack([F[k]["arch_L"] for k in range(nf)])
        S = np.stack([F[k]["arch_s"] for k in range(nf)])
        self.S = S
        self.M = self.L - (S[:, :, None] - S[:, None, :])
        Wm = np.stack([F[k]["card_main"] for k in range(nf)], 1)       # T x nf
        ftw = FT @ Wm; otw = OT @ Wm
        self.f_main = np.asarray(ftw)[np.arange(n), self.fold]            # focal deck strength under own fold
        self.o_main_all = np.asarray(otw)                                 # opp deck strength under each fold (n x nf)
        self.G = np.zeros((n, CS.C), np.float32)                          # FB @ C_fold
        for k in range(nf):
            m = self.fold == k
            self.G[m] = self.FB[m] @ F[k]["card_C"].astype(np.float32)
        # rule-score engine (raw archetypes)
        raw = sorted(set(b.fa_raw) | set(b.oa_raw)); rix = {a: i for i, a in enumerate(raw)}
        self.fr = np.array([rix[a] for a in b.fa_raw]); self.orw = np.array([rix[a] for a in b.oa_raw])
        self.Ind = np.zeros((len(raw), CS.C), np.float32)
        for a, cs in ARCH_COUNTERS.items():
            if a in rix:
                for c in cs:
                    if c in CS.cix: self.Ind[rix[a], CS.cix[c]] = 1
        self.raw = raw
        self.poison = CS.cix.get("Poison")
        self.adj = np.array([2 if a == "Lava/Balloon" else 1 if a == "Log Bait" else 0 for a in raw])
        self.gy = np.array([a in ("Graveyard", "Splashyard") for a in raw])
        # archetype prior uses merged archetypes (fa/oa) as in prep()
        self.Pr = np.array([[archetype_prior(a, c) for c in archs] for a in archs])
        self.Pr_raw = np.array([[archetype_prior(a, c) for c in raw] for a in raw])

    def _ncount(self, arch_idx, cards_onehot):
        n = (cards_onehot * self.Ind[arch_idx]).sum(1)
        n = np.maximum(0, n - self.adj[arch_idx])
        n = n + (self.gy[arch_idx] & (cards_onehot[:, self.poison] > 0))
        return np.minimum(n, 4)

    def score_pairs(self, I, J):
        """Scores for focal battle I[k] (its deck, its fold) against the opponent deck of battle J[k]."""
        fo = self.fold[I]
        fa = self.fa[I]; oa = self.oa[J]
        arch = self.L[fo, fa, oa]
        arch_int = self.M[fo, fa, oa]
        o_main = self.o_main_all[J, fo]
        OBp = self.OB[J]; FBp = self.FB[I]
        card_int = (self.G[I] * OBp).sum(1)
        card = self.f_main[I] - o_main + card_int
        orw = self.orw[J]; fr = self.fr[I]
        rule = (self._ncount(fr, OBp) - self._ncount(orw, FBp)) + self.Pr_raw[orw, fr]
        pc = sigmoid(card); pa = sigmoid(arch)
        return {"card": 100 * pc, "card_logit": card, "card_int": card_int, "arch": 100 * pa, "arch_int": arch_int,
                "opp_str": o_main, "rule": rule,
                "hard_counter": (pc < 0.40).astype(float), "hard_fav": (pc > 0.60).astype(float),
                "arch_hc45": (pa < 0.45).astype(float), "arch_hf55": (pa > 0.55).astype(float)}

    def score(self, perm=None):
        n = len(self.fa)
        I = np.arange(n)
        return self.score_pairs(I, I if perm is None else perm)


# ------------------------------------------------------------------ FE regression helpers
def demean(V, groups, tol=1e-9, maxit=200):
    """Alternating projections: remove group means for every grouping in `groups` (list of int arrays)."""
    V = V.astype(float).copy()
    if V.ndim == 1: V = V[:, None]
    for it in range(maxit):
        delta = 0.0
        for g in groups:
            cnt = np.bincount(g)
            for j in range(V.shape[1]):
                mu = np.bincount(g, V[:, j]) / np.maximum(cnt, 1)
                V[:, j] -= mu[g]
                delta = max(delta, np.abs(mu).max())
        if len(groups) == 1 or delta < tol:
            break
    return V


def ols_cluster(y, X, cl):
    XtX = X.T @ X
    inv = np.linalg.pinv(XtX)
    beta = inv @ X.T @ y
    e = y - X @ beta
    G = np.unique(cl).size
    u = np.zeros((cl.max() + 1, X.shape[1]))
    np.add.at(u, cl, X * e[:, None])
    meat = u.T @ u
    n, k = X.shape
    corr = G / (G - 1) * (n - 1) / max(n - k, 1)
    V = corr * inv @ meat @ inv
    return beta, np.sqrt(np.diag(V)), V


def codes(x):
    return pd.factorize(pd.Series(x))[0]


# ------------------------------------------------------------------ cell machinery
PAIR_KEYS = ["card", "card_int", "arch", "arch_int", "opp_str", "rule", "hard_counter", "hard_fav", "arch_hc45", "arch_hf55"]
UNITS = {"card": "pp of expected win prob", "arch": "pp of expected win prob", "card_int": "logit", "arch_int": "logit",
         "opp_str": "logit (+ = stronger opp deck)", "rule": "counter-score units (+ = opp favoured)",
         "hard_counter": "probability", "hard_fav": "probability", "arch_hc45": "probability", "arch_hf55": "probability",
         "arch_rarity": "-log freq", "card_rarity": "-log usage", "opp_wr": "career win rate", "opp_tr_gap": "trophies"}


def cell_rowsums(S, cell, ref_mask, excl, chunk=400_000):
    """For every battle i: sum and count of score(i, j) over j in the same cell with ref_mask[j] and not excl(i, j).
    i itself is included when ref_mask[i]."""
    n = len(cell)
    rs = {k: np.zeros(n) for k in PAIR_KEYS}; cnt = np.zeros(n)
    order = np.argsort(cell, kind="stable"); cs = cell[order]
    starts = np.r_[0, np.where(np.diff(cs) != 0)[0] + 1]; ends = np.r_[starts[1:], n]
    buf = {"I": [], "J": [], "nb": 0}

    def flush():
        if not buf["I"]:
            return
        I = np.concatenate(buf["I"]); J = np.concatenate(buf["J"])
        sc = S.score_pairs(I, J)
        for k in PAIR_KEYS:
            rs[k] += np.bincount(I, sc[k], minlength=n)
        cnt[:] += np.bincount(I, minlength=n)
        buf["I"], buf["J"], buf["nb"] = [], [], 0

    for a, e in zip(starts, ends):
        idx = order[a:e]
        ref = idx[ref_mask[idx]]
        if len(ref) == 0:
            continue
        I = np.repeat(idx, len(ref)); J = np.tile(ref, len(idx))
        ok = ~excl(I, J)
        buf["I"].append(I[ok]); buf["J"].append(J[ok]); buf["nb"] += ok.sum()
        if buf["nb"] > chunk:
            flush()
    flush()
    return rs, cnt


def excess_from(x, rowsum, cnt, self_in_ref):
    """Leave-self-out excess: x_i(actual opp) - mean over the reference set without the actual opponent."""
    with np.errstate(invalid="ignore", divide="ignore"):
        if self_in_ref:
            return np.where(cnt >= 2, (x * cnt - rowsum) / (cnt - 1), np.nan)
        return np.where(cnt >= 1, x - rowsum / cnt, np.nan)


def vec_excess(v, cell, focal):
    """Excess for a per-opponent quantity (NaN-aware): v_i minus the mean over the other focal players' opponents
    in the cell (all battles of the same focal player are excluded from the reference)."""
    s = pd.Series(v); ok = s.notna(); s0 = s.fillna(0); o = ok.astype(float)
    g = pd.Series(cell); gf = pd.Series(list(zip(cell, focal)))
    sm = s0.groupby(g).transform("sum") - s0.groupby(gf).transform("sum")
    ct = o.groupby(g).transform("sum") - o.groupby(gf).transform("sum")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ok & (ct >= 1), s - sm / ct, np.nan)


def seq_streaks(focal_codes, win):
    """Signed streak (capped +-5) before each battle within each focal sequence (data sorted by focal, t).
    NaN for the first battle and when the run reaches the start of the sequence with length < 7 (censored)."""
    n = len(win); out = np.full(n, np.nan)
    starts = np.r_[0, np.where(np.diff(focal_codes) != 0)[0] + 1]; ends = np.r_[starts[1:], n]
    for a, e in zip(starts, ends):
        w = win[a:e]; k = 0; last = -1
        for i in range(1, e - a):
            if w[i - 1] == last:
                k += 1
            else:
                last = w[i - 1]; k = 1
            if k == i and k < 7:   # run reaches the start of the log: length unknown
                continue
            out[a + i] = (1 if last == 1 else -1) * min(k, 5)
    return out


def design_dummies(st):
    cats = np.array([cat_of(v) for v in st])
    return cats, np.column_stack([(cats == c).astype(float) for c in CATS])


def reg_table(y, st, cl):
    """Means by streak category (cluster SE), slope per streak step and W5+ - L5+ contrast (cluster SE)."""
    cats, D = design_dummies(st)
    m = ~np.isnan(y); y, D, stt, clc = y[m], D[m], st[m], codes(cl[m])
    beta, se, V = ols_cluster(y, D, clc)
    X = np.column_stack([np.ones(len(y)), stt])
    bs, ses, _ = ols_cluster(y, X, clc)
    con = beta[-1] - beta[0]; cse = np.sqrt(V[-1, -1] + V[0, 0] - 2 * V[0, -1])
    return dict(means=beta, se=se, n=D.sum(0), slope=bs[1], slope_se=ses[1], con=con, con_se=cse)


def pval(o, nu):
    c = nu.mean()
    return (1 + np.sum(np.abs(nu - c) >= np.abs(o - c) - 1e-12)) / (len(nu) + 1)


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    b = prep()
    sc = read_table("matchup_scores")
    assert (sc.bkey.values == b.bkey.values).all()
    b["fold"] = sc.fold.values
    params = read_params()
    S = Scorer(b, params)
    obs = S.score()
    n = len(b)
    P("# Streak vs expected matchup (main Trophy Road ladder)\n")
    P("re-scoring checks vs matchup_model out-of-fold scores: card max|diff| %.1e, arch %.1e, rule %.1e" % (
        np.abs(obs["card_logit"] - sc.dz_card_pair.values).max(),
        np.abs(np.log(obs["arch"] / (100 - obs["arch"])) - sc.dz_arch.values).max(),
        np.abs(obs["rule"] - b.rule.values).max()))
    P("Scores (focal player's perspective unless noted): card = P(win) from the card+card-pair model's deck terms (levels, skill,")
    P("bot status held equal), arch = same from the archetype model, card_int / arch_int = pure pairwise-interaction part (logit),")
    P("opp_str = general strength of the opponent's deck (logit), rule = expert counter score (+ = opponent favoured),")
    P("hard_counter = card P(win) < 40%, hard_fav = > 60%; arch_hc45 / arch_hf55 = archetype P(win) < 45% / > 55%.")
    P("All model scores are cross-fitted: a battle is scored by the fold model that never saw its player's battles.")

    bot = b.bot.values.astype(int)
    focal = b.focal.values; otag = b.o_tag.values
    # Reference set for battle i: the other battles in its cell, EXCLUDING every battle of the same focal player (their
    # opponents determined his streak, so including them would feed his own outcomes back into the reference) and any
    # battle whose opponent is the focal player himself. Battle i itself is kept in the set (leave-self-out formula).
    excl = lambda I, J: (otag[J] == focal[I]) | ((focal[J] == focal[I]) & (J != I))
    cell = codes(list(zip(bot, b.tbin.values, b.blk12.values)))
    st_real = b.streak.values
    has = ~np.isnan(st_real)

    # ---------------- excess scores
    rs, cnt = cell_rowsums(S, cell, np.ones(n, bool), excl)
    EX = {k: excess_from(obs[k], rs[k], cnt, True) for k in PAIR_KEYS}
    allo = pd.DataFrame({"band": b.band.values, "oa": b.oa.values})
    fr = allo.groupby(["band", "oa"]).size() / allo.groupby("band").size()
    arch_rar = -np.log(np.array([fr[(bd, a)] for bd, a in zip(b.band.values, b.oa.values)]))
    use = pd.DataFrame(S.OB).groupby(b.band.values).mean()
    card_rar = np.array([(-np.log(use.loc[bd].values + 1e-4) * row).sum() / 8 for bd, row in zip(b.band.values, S.OB)])
    opps = read_table("opps").drop_duplicates("o_tag").set_index("o_tag")
    owr = (opps.p_wins / (opps.p_wins + opps.p_losses)).reindex(b.o_tag.values).values
    VEC = {"arch_rarity": arch_rar, "card_rarity": card_rar, "opp_wr": owr, "opp_tr_gap": (b.o_start - b.f_start).values}
    for k, v in VEC.items():
        EX[k] = vec_excess(v, cell, focal)
    ok_cell = cnt >= 2
    P("\nCells for the deck-blind comparison: opponent type x 100-trophy bin x 12-hour block: %d cells; battles with >=1 other "
      "opponent in the cell: %d of %d (median comparison set %d decks)" % (cell.max() + 1, ok_cell.sum(), n, np.median(cnt[ok_cell]) - 1))
    P("Excess = score vs the actual opponent's deck minus the mean score of the SAME player's deck against the other opponents")
    P("(same type) met by the sample in that cell. Under deck-blind matchmaking E[excess | anything about the player] = 0. This")
    P("removes the player's deck-vs-local-meta (reverse causality), trophy level, time of day and meta drift, and needs no")
    P("player fixed effects, so the dynamic-panel (Nickell) bias of within-player regressions (last section) does not arise.")

    subs = {}
    for name, tv in [("human", 0), ("bot", 1)]:
        idx = np.where(has & (bot == tv) & ok_cell)[0]
        st = st_real[idx].astype(int)
        cats, D = design_dummies(st)
        X = np.column_stack([np.ones(len(idx)), st])
        subs[name] = dict(idx=idx, st=st, cats=cats, A_D=np.linalg.pinv(D), A_X=np.linalg.pinv(X), tv=tv,
                          allidx=np.where((bot == tv) & ok_cell)[0])
        P("\n%s opponents: %d battles with a known streak and a comparison set; %d players" % (name, len(idx), len(np.unique(focal[idx]))))
        P("  streak counts: " + ", ".join("%s=%d" % (c, (cats == c).sum()) for c in CATS))

    def perm_stats(ex, sub):
        y = ex[sub["idx"]]
        bd = sub["A_D"] @ y
        return np.array([(sub["A_X"] @ y)[1], bd[-1] - bd[0], np.nanmean(ex[sub["allidx"]])])

    for name, sub in subs.items():
        idx = sub["idx"]
        P("\n" + "=" * 100)
        P("## %s opponents: dose-response of the matchup on the player's preceding streak" % name.upper())
        P("Raw means (actual opponent, no adjustment):")
        P("| streak | n | card P(win) | arch P(win) | rule | P(card<40%) | P(card>60%) | opp_str |"); P("|---|---|---|---|---|---|---|---|")
        for c in CATS:
            ii = idx[sub["cats"] == c]
            P("| %s | %d | %.2f | %.2f | %+.3f | %.3f | %.3f | %+.3f |" % (c, len(ii), obs["card"][ii].mean(), obs["arch"][ii].mean(),
              obs["rule"][ii].mean(), obs["hard_counter"][ii].mean(), obs["hard_fav"][ii].mean(), obs["opp_str"][ii].mean()))
        P("\nExcess over the deck-blind expectation, mean by streak (cluster-robust SE by player):")
        keys_show = PAIR_KEYS + ["arch_rarity", "card_rarity", "opp_tr_gap"] + (["opp_wr"] if name == "human" else [])
        P("| score | " + " | ".join(CATS) + " | slope/step (SE) | W5+ minus L5+ [95% CI] |"); P("|---" * (len(CATS) + 3) + "|")
        for k in keys_show:
            r = reg_table(EX[k][idx], sub["st"], focal[idx])
            P("| %s | " % k + " | ".join("%+.3f (%.3f)" % (m_, s_) for m_, s_ in zip(r["means"], r["se"])) +
              " | %+.4f (%.4f) | %+.3f [%+.3f, %+.3f] |" % (r["slope"], r["slope_se"], r["con"], r["con"] - 1.96 * r["con_se"], r["con"] + 1.96 * r["con_se"]))
        sub["obs"] = {k: perm_stats(EX[k], sub) for k in PAIR_KEYS}

    # ---------------- permutation null
    rng = np.random.default_rng(2026)
    base_order = np.argsort(cell, kind="stable")
    csz = np.bincount(cell); cst = np.r_[0, np.cumsum(csz)[:-1]]
    ar = np.arange(n)

    def draw_perm(rg):
        """Shuffle opponents within cells; re-draw (with replacement, within the cell) any assignment of a battle of the
        same focal player or of an opponent who is the focal player himself, which the reference set excludes."""
        order = np.lexsort((rg.random(n), cell))
        perm = np.empty(n, int); perm[base_order] = order
        for _ in range(20):
            coll = ((focal[perm] == focal) & (perm != ar)) | (otag[perm] == focal)
            if not coll.any():
                break
            ci = cell[coll]
            perm[coll] = base_order[cst[ci] + (rg.random(coll.sum()) * csz[ci]).astype(int)]
        coll = ((focal[perm] == focal) & (perm != ar)) | (otag[perm] == focal)
        return perm, coll.mean()
    NULL = {name: {k: np.zeros((NPERM, 3)) for k in PAIR_KEYS} for name in subs}
    keep_perms = []
    t1 = time.time()
    resid = []
    for r in range(NPERM):
        perm, rc = draw_perm(rng); resid.append(rc)
        xp = S.score(perm)
        for k in PAIR_KEYS:
            e = excess_from(xp[k], rs[k], cnt, True)
            for name, sub in subs.items():
                NULL[name][k][r] = perm_stats(e, sub)
        if r < 200:
            keep_perms.append(perm)
        if r % 250 == 0:
            print("perm", r, "%.0fs" % (time.time() - t1), flush=True)
    P("\n%d permutations (opponent decks shuffled within opponent type x 100-trophy bin x 12-h cells, never giving a player"
      " his own other opponents) in %.0fs; residual same-player assignments %.4f%%" % (NPERM, time.time() - t1, 100 * np.mean(resid)))
    P("\n## Permutation test on the excess scores")
    P("Counter-matchmaking on win streaks / easy matchups on losing streaks predicts: slope < 0 and W5+-L5+ < 0 for card, card_int,")
    P("arch, arch_int, hard_fav, arch_hf55; > 0 for rule, opp_str, hard_counter, arch_hc45.")
    P("Last three columns: mean excess over all battles of that type (any deck-aware pairing at all, regardless of streak).")
    P("| opp | score | observed slope | null 95% band | p | observed W5+-L5+ | null 95% band | p | mean excess | null 95% band | p |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    rows = []
    for name, sub in subs.items():
        for k in PAIR_KEYS:
            o = sub["obs"][k]; nu = NULL[name][k]
            ps = [pval(o[j], nu[:, j]) for j in range(3)]
            P("| %s | %s | %+.4f | [%+.4f, %+.4f] | %.3f | %+.3f | [%+.3f, %+.3f] | %.3f | %+.4f | [%+.4f, %+.4f] | %.3f |" % (
                name, k, o[0], *np.percentile(nu[:, 0], [2.5, 97.5]), ps[0], o[1], *np.percentile(nu[:, 1], [2.5, 97.5]), ps[1],
                o[2], *np.percentile(nu[:, 2], [2.5, 97.5]), ps[2]))
            rows.append((name, k, o[0], nu[:, 0].mean(), nu[:, 0].std(), ps[0], o[1], nu[:, 1].mean(), nu[:, 1].std(), ps[1],
                         o[2], nu[:, 2].mean(), nu[:, 2].std(), ps[2]))
    pd.DataFrame(rows, columns=["opp", "score", "obs_slope", "null_slope_mean", "null_slope_sd", "p_slope", "obs_W5_minus_L5",
                                "null_con_mean", "null_con_sd", "p_con", "obs_mean_excess", "null_mean", "null_sd", "p_mean"]).to_csv(
        os.path.join(RES, "matchup_streak_perm.csv"), index=False, float_format="%.5f")
    np.savez(os.path.join(DATA, "matchup_streak_null.npz"), **{"%s_%s" % (nm, k): NULL[nm][k] for nm in subs for k in PAIR_KEYS})

    # ---------------- power
    P("\n## Power / minimum detectable effect (permutation-null SDs; MDE = 2.8 SD for 80% power at two-sided alpha .05)")
    for name in subs:
        for k in ["card", "arch", "rule", "hard_counter"]:
            nu = NULL[name][k]
            P("  %-5s %-12s slope MDE %.4f per step (%.3f over the 10-step range); W5+-L5+ MDE %.3f  [%s]" % (
                name, k, 2.8 * nu[:, 0].std(), 28 * nu[:, 0].std(), 2.8 * nu[:, 1].std(), UNITS[k]))
    P("Injection simulation (card score). Start from a deck-blind world (a permutation); on W3+ streaks, with probability q, the")
    P("matchmaker instead gives whichever of two same-cell candidate decks is worse for the player; on L3+ the better one.")
    P("Power = share of the simulated worlds whose excess slope falls outside the central 95% of the deck-blind null.")
    PC = np.stack([S.score(p)["card"] for p in keep_perms]); NP = len(keep_perms)
    m_w = has & (np.nan_to_num(st_real) >= 3); m_l = has & (np.nan_to_num(st_real) <= -3)
    band95 = {name: np.percentile(NULL[name]["card"][:, 0], [2.5, 97.5]) for name in subs}
    for q in [0.05, 0.1, 0.2, 0.35, 0.5, 1.0]:
        line = []
        for name, sub in subs.items():
            hits = 0; shifts = []
            for r in range(NP):
                y = PC[r].copy(); alt = PC[(r + 1) % NP]
                u = np.random.default_rng(r).random(n) < q
                sw = m_w & u & (alt < y); y[sw] = alt[sw]
                sl = m_l & u & (alt > y); y[sl] = alt[sl]
                e = excess_from(y, rs["card"], cnt, True)
                s_ = perm_stats(e, sub)
                shifts.append(s_[1]); hits += (s_[0] < band95[name][0]) or (s_[0] > band95[name][1])
            line.append("%s: W5+-L5+ %+.2f pp, power %.2f" % (name, np.mean(shifts), hits / NP))
        P("  q=%.2f  " % q + " | ".join(line))

    # ---------------- bots vs human decks at the same trophies/time
    P("\n" + "=" * 100)
    P("## Bot decks vs the human decks met in the same 100-trophy bin x 12-h block ('designed to lose'?)")
    cell2 = codes(list(zip(b.tbin.values, b.blk12.values)))
    rs2, cnt2 = cell_rowsums(S, cell2, bot == 0, excl)
    for k in ["card", "card_int", "arch", "arch_int", "opp_str", "rule", "hard_counter", "hard_fav"]:
        e_b = excess_from(obs[k], rs2[k], cnt2, False)
        e_h = excess_from(obs[k], rs2[k], cnt2, True)
        mb = (bot == 1) & ~np.isnan(e_b); mh = (bot == 0) & (cnt2 >= 2)
        bb, sb, _ = ols_cluster(e_b[mb], np.ones((mb.sum(), 1)), codes(focal[mb]))
        P("  %-12s bot deck minus same-cell human decks: %+.4f (SE %.4f), n=%d   [human control, leave-self-out: %+.4f]  [%s]" % (
            k, bb[0], sb[0], mb.sum(), np.nanmean(e_h[mh]), UNITS[k]))
    mb = (bot == 1) & has & (cnt2 >= 1)
    for k in ["card", "card_int", "opp_str"]:
        e_b = excess_from(obs[k], rs2[k], cnt2, False)
        r = reg_table(e_b[mb], st_real[mb].astype(int), focal[mb])
        P("Bots, %s excess over same-cell human decks by streak: " % k + ", ".join("%s %+.3f (%.3f)" % (c, m_, s_) for c, m_, s_ in zip(CATS, r["means"], r["se"])))
        P("    slope %+.4f (SE %.4f); W5+-L5+ %+.3f [%+.3f, %+.3f] [%s]" % (r["slope"], r["slope_se"], r["con"], r["con"] - 1.96 * r["con_se"],
          r["con"] + 1.96 * r["con_se"], UNITS[k]))

    # ---------------- naive within-player FE regression and its bias
    P("\n" + "=" * 100)
    P("## Within player x deck fixed-effects regression (the 'obvious' design) and its dynamic-panel bias")
    P("Streaks recomputed from the outcomes in this table, so observed and simulated statistics use the same definition.")
    fc = codes(focal)
    win = b.win.values
    st_rows = seq_streaks(fc, win)
    P("(agreement of recomputed vs original streaks where both defined: %.3f)" % np.mean(
        st_rows[has & ~np.isnan(st_rows)] == st_real[has & ~np.isnan(st_rows)]))
    pd_codes = codes(b.pdeck.values)

    def fe_stat(y, st, tv):
        m = ~np.isnan(st) & (bot == tv)
        g = codes(pd_codes[m]); k = np.bincount(g)[g] >= 2
        g = codes(g[k]); yy = y[m][k]; ss = st[m][k]
        c_ = np.bincount(g)
        yd = yy - (np.bincount(g, yy) / c_)[g]; sd = ss - (np.bincount(g, ss) / c_)[g]
        slope = (yd * sd).sum() / (sd * sd).sum()
        _, D = design_dummies(ss.astype(int))
        Dd = D - np.column_stack([(np.bincount(g, D[:, j]) / c_)[g] for j in range(D.shape[1])])
        Dd = np.delete(Dd, CATS.index(REF), 1)
        beta = np.linalg.lstsq(Dd, yd, rcond=None)[0]
        return np.array([slope, beta[-1] - beta[0]])

    for name, tv in [("human", 0), ("bot", 1)]:
        idx = np.where(~np.isnan(st_rows) & (bot == tv))[0]
        g = codes(pd_codes[idx]); idx = idx[np.bincount(g)[g] >= 2]
        groups = [codes(pd_codes[idx]), codes(b.tbin.values[idx]), codes(b.day.values[idx]), codes(b.hour.values[idx])]
        Xf = demean(st_rows[idx][:, None], groups); clp = codes(focal[idx])
        for k in ["card", "card_int", "rule", "hard_counter"]:
            yf = demean(obs[k][idx], groups)[:, 0]
            be, se_, _ = ols_cluster(yf, Xf, clp)
            P("  %-5s %-12s FE slope per streak step (player x deck, 100-trophy, day, hour FE; cluster SE): %+.4f (SE %.4f, z=%.2f)" % (
                name, k, be[0], se_[0], be[0] / se_[0]))
    from sklearn.linear_model import LogisticRegression
    zb = sc.z_base_all.values
    coefs = {}
    for tv in (0, 1):
        m = bot == tv
        lr = LogisticRegression(C=1e6, max_iter=2000).fit(np.column_stack([zb[m], obs["card_logit"][m]]), win[m])
        coefs[tv] = (lr.intercept_[0], *lr.coef_[0])
    P("Outcome model used to simulate results: logit P(win) = a + b1*(cross-fitted level/bot/band logit) + b2*(card deck logit)")
    for tv in (0, 1):
        P("  %s: a=%.3f b1=%.3f b2=%.3f" % (["human", "bot"][tv], *coefs[tv]))
    NSIM = int(os.environ.get("NSIM", 500))
    obs_fe = {name: fe_stat(obs["card"], st_rows, tv) for name, tv in [("human", 0), ("bot", 1)]}
    simfe = {name: np.zeros((NSIM, 2)) for name in obs_fe}
    simfe_same = {name: np.zeros((NSIM, 2)) for name in obs_fe}
    rng2 = np.random.default_rng(7)
    a_ = np.array([coefs[0][0], coefs[1][0]])[bot]; b1 = np.array([coefs[0][1], coefs[1][1]])[bot]; b2 = np.array([coefs[0][2], coefs[1][2]])[bot]
    p0 = sigmoid(a_ + b1 * zb + b2 * obs["card_logit"])
    t2 = time.time()
    for r in range(NSIM):
        perm, _ = draw_perm(rng2)
        xp = S.score(perm)
        ws = (rng2.random(n) < sigmoid(a_ + b1 * zb + b2 * xp["card_logit"])).astype(int)
        sts = seq_streaks(fc, ws)
        ws0 = (rng2.random(n) < p0).astype(int); sts0 = seq_streaks(fc, ws0)
        for name, tv in [("human", 0), ("bot", 1)]:
            simfe[name][r] = fe_stat(xp["card"], sts, tv)
            simfe_same[name][r] = fe_stat(obs["card"], sts0, tv)
    P("%d simulations in %.0fs. Card score (pp), within player x deck FE:" % (NSIM, time.time() - t2))
    P("  'deck-blind sim' = opponent decks shuffled within cells AND outcomes simulated from the outcome model;")
    P("  'actual-deck sim' = actual opponent decks, outcomes simulated (no matchmaking of any kind can act on simulated streaks).")
    for name in obs_fe:
        nu = simfe[name]; nu0 = simfe_same[name]
        P("  %-5s slope: observed %+.4f | deck-blind sim mean %+.4f [%+.4f, %+.4f], p %.3f | actual-deck sim mean %+.4f [%+.4f, %+.4f], p %.3f" % (
            name, obs_fe[name][0], nu[:, 0].mean(), *np.percentile(nu[:, 0], [2.5, 97.5]), pval(obs_fe[name][0], nu[:, 0]),
            nu0[:, 0].mean(), *np.percentile(nu0[:, 0], [2.5, 97.5]), pval(obs_fe[name][0], nu0[:, 0])))
        P("  %-5s W5+-L5+: observed %+.3f | deck-blind sim mean %+.3f [%+.3f, %+.3f], p %.3f | actual-deck sim mean %+.3f [%+.3f, %+.3f], p %.3f" % (
            name, obs_fe[name][1], nu[:, 1].mean(), *np.percentile(nu[:, 1], [2.5, 97.5]), pval(obs_fe[name][1], nu[:, 1]),
            nu0[:, 1].mean(), *np.percentile(nu0[:, 1], [2.5, 97.5]), pval(obs_fe[name][1], nu0[:, 1])))

    P("\nTotal runtime %.0fs" % (time.time() - t0))
    open(os.path.join(RES, "matchup_streak.txt"), "w", encoding="utf-8").write("\n".join(OUT))


if __name__ == "__main__":
    main()
