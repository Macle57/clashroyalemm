"""Shared data prep and feature builders for the matchup analysis.

prep() -> DataFrame of main-ladder battles (deduplicated, referrer battles removed, opponent label known,
no draws) with archetypes, streak features (from claims_battles.parquet, computed on each focal player's full
ladder sequence) and controls. Cached at data/matchup_base.parquet.
"""
import os, sys
import numpy as np, pandas as pd
import scipy.sparse as sp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table, write_table, table_path
from crapi import DATA_DIR, RES_DIR
from matchup_arch import archetype, archetype_prior, rule_score, n_counters

DATA = DATA_DIR; RES = RES_DIR
MIN_ARCH = 300  # archetypes with fewer decks (both sides) are merged into "Other"


def prep(force=False):
    path = table_path("matchup_base")
    if os.path.exists(path) and not force:
        return read_table("matchup_base")
    b = read_table("battles")
    c = read_table("claims_battles")
    b = b[~b.dup & ~b.is_referrer_battle]
    c = c[["focal", "bkey", "label", "bot", "band", "streak_len", "streak_sign", "prev_bot"]]
    b = b.merge(c, on=["focal", "bkey"], how="inner")
    b = b[b.label.isin(["bot", "human"]) & (b.result != 0.5)].copy()
    b["win"] = (b.result == 1).astype(int)
    b["f_names"] = b.f_cards.map(lambda cs: [x[0] for x in cs])
    b["o_names"] = b.o_cards.map(lambda cs: [x[0] for x in cs])
    b["fa_raw"] = [archetype(n, e) for n, e in zip(b.f_names, b.f_elixir)]
    b["oa_raw"] = [archetype(n, e) for n, e in zip(b.o_names, b.o_elixir)]
    cnt = pd.concat([b.fa_raw, b.oa_raw]).value_counts()
    keep = set(cnt[cnt >= MIN_ARCH].index)
    b["fa"] = b.fa_raw.where(b.fa_raw.isin(keep), "Other")
    b["oa"] = b.oa_raw.where(b.oa_raw.isin(keep), "Other")
    b["f_start"] = b.f_start.fillna(b.o_start)
    b = b[b.f_start.notna()].copy()   # a few battles (seasonal-arena edge cases) have no trophy count
    b["tbin"] = (b.f_start // 100).astype(int)          # 100-trophy bins
    b["tbin200"] = (b.f_start // 200).astype(int)
    b["band"] = (b.f_start // 1000).clip(upper=13).astype(int)
    b["hour"] = ((b.t // 3600) % 24).astype(int)
    b["day"] = (b.t // 86400).astype(int)
    b["blk12"] = (b.t // (12 * 3600)).astype(int)
    b["blk6"] = (b.t // (6 * 3600)).astype(int)
    b["blk24"] = (b.t // 86400).astype(int)
    # streak: signed, W positive / L negative, capped at 5; NaN when censored or previous was a draw / first in log
    ok = b.streak_len.notna() & b.streak_sign.isin(["W", "L"]) & (b.streak_len > 0)
    b["streak"] = np.where(ok, np.where(b.streak_sign == "W", 1, -1) * b.streak_len.clip(upper=5), np.nan)
    b["rule"] = [rule_score(fa, fn, oa, on) for fa, fn, oa, on in zip(b.fa_raw, b.f_names, b.oa_raw, b.o_names)]
    b["rule_cnt_vs_me"] = [n_counters(fa, on) for fa, on in zip(b.fa_raw, b.o_names)]
    b["prior"] = [archetype_prior(fa, oa) for fa, oa in zip(b.fa, b.oa)]
    b["pdeck"] = b.focal + "##" + b.f_deck
    b = b.sort_values(["focal", "t"]).reset_index(drop=True)
    write_table(b, "matchup_base")
    return b


# ---------------------------------------------------------------- base (card level) features
def base_features(b, with_bot):
    ld = (b.f_avg_lvl - b.o_avg_lvl).clip(-4, 4).values
    X = {
        "ld": ld, "ld_pos": np.maximum(ld - 1, 0), "ld_neg": np.minimum(ld + 1, 0),
        "minlvl_d": (b.f_min_lvl - b.o_min_lvl).clip(-4, 4).values,
        "evo_d": (b.f_n_evo - b.o_n_evo).values, "hero_d": (b.f_n_hero - b.o_n_hero).values,
        "kthp_d": ((b.f_kthp - b.o_kthp) / 1000.0).clip(-3, 3).values,
    }
    for k in range(1, 14):
        X["band%d" % k] = (b.band.values == k).astype(float)
    if with_bot:
        bot = b.bot.values.astype(float)
        X["bot"] = bot
        X["bot_ld"] = bot * ld
        X["bot_evo_d"] = bot * X["evo_d"]
        for k in range(1, 14):
            X["bot_band%d" % k] = bot * X["band%d" % k]
    names = list(X)
    return np.column_stack([X[n] for n in names]).astype(float), names


# ---------------------------------------------------------------- archetype features
class ArchSpace:
    def __init__(self, archs):
        self.archs = sorted(archs)
        self.ix = {a: i for i, a in enumerate(self.archs)}
        K = len(self.archs)
        self.K = K
        self.pairs = [(i, j) for i in range(K) for j in range(i + 1, K)]
        self.pix = {p: k for k, p in enumerate(self.pairs)}

    def X(self, fa, oa):
        n = len(fa); K = self.K; P = len(self.pairs)
        fi = np.array([self.ix[a] for a in fa]); oi = np.array([self.ix[a] for a in oa])
        rows = np.arange(n)
        M = sp.coo_matrix((np.r_[np.ones(n), -np.ones(n)], (np.r_[rows, rows], np.r_[fi, oi])), shape=(n, K)).tocsr()
        lo = np.minimum(fi, oi); hi = np.maximum(fi, oi); sgn = np.where(fi < oi, 1.0, -1.0)
        m = fi != oi
        pc = np.array([self.pix[(a, c)] for a, c in zip(lo[m], hi[m])], dtype=int)
        Pm = sp.coo_matrix((sgn[m], (rows[m], pc)), shape=(n, P)).tocsr()
        return M, Pm

    def table(self, s, mpair, tau=0.0):
        """logit matrix L[a, b] for archetype a vs b (antisymmetric)."""
        K = self.K
        L = s[:, None] - s[None, :]
        Mm = np.zeros((K, K))
        for (i, j), k in self.pix.items():
            Mm[i, j] = mpair[k]; Mm[j, i] = -mpair[k]
        Pr = np.array([[archetype_prior(a, c) for c in self.archs] for a in self.archs])
        return L + Mm + tau * Pr


# ---------------------------------------------------------------- card features
class CardSpace:
    def __init__(self, b):
        base = set()
        tok = set()
        for cs in list(b.f_cards) + list(b.o_cards):
            for nm, e, _ in cs:
                base.add(nm)
                if e == 1: tok.add(nm + " (Evo)")
                if e == 2: tok.add(nm + " (Hero)")
        self.cards = sorted(base)
        self.tokens = self.cards + sorted(tok)
        self.cix = {c: i for i, c in enumerate(self.cards)}
        self.tix = {c: i for i, c in enumerate(self.tokens)}
        C = len(self.cards)
        self.C = C
        # pair index for i<j
        self.pidx = -np.ones((C, C), dtype=int)
        k = 0
        for i in range(C):
            for j in range(i + 1, C):
                self.pidx[i, j] = k; k += 1
        self.P = k

    def onehots(self, cards_col):
        """base-card multi-hot (n x C) and token multi-hot (n x T) as CSR."""
        r1, c1, r2, c2 = [], [], [], []
        for r, cs in enumerate(cards_col):
            for nm, e, _ in cs:
                i = self.cix.get(nm)
                if i is None: continue
                r1.append(r); c1.append(i)
                r2.append(r); c2.append(self.tix[nm])
                if e in (1, 2):
                    t = self.tix.get(nm + (" (Evo)" if e == 1 else " (Hero)"))
                    if t is not None:
                        r2.append(r); c2.append(t)
        n = len(cards_col)
        B = sp.coo_matrix((np.ones(len(r1)), (r1, c1)), shape=(n, self.C)).tocsr()
        T = sp.coo_matrix((np.ones(len(r2)), (r2, c2)), shape=(n, len(self.tokens))).tocsr()
        B.data[:] = 1; T.data[:] = 1
        return B, T

    def X(self, f_cards, o_cards):
        FB, FT = self.onehots(list(f_cards)); OB, OT = self.onehots(list(o_cards))
        main = (FT - OT).tocsr()
        n = FB.shape[0]
        rows, cols, vals = [], [], []
        FBc = FB.tocoo(); OBl = [OB.indices[OB.indptr[r]:OB.indptr[r + 1]] for r in range(n)]
        Fl = [FB.indices[FB.indptr[r]:FB.indptr[r + 1]] for r in range(n)]
        for r in range(n):
            fi = Fl[r]; oi = OBl[r]
            if len(fi) == 0 or len(oi) == 0: continue
            I, J = np.meshgrid(fi, oi, indexing="ij"); I = I.ravel(); J = J.ravel()
            m = I != J; I = I[m]; J = J[m]
            lo = np.minimum(I, J); hi = np.maximum(I, J)
            rows.append(np.full(len(I), r)); cols.append(self.pidx[lo, hi]); vals.append(np.where(I < J, 1.0, -1.0))
        rows = np.concatenate(rows); cols = np.concatenate(cols); vals = np.concatenate(vals)
        pair = sp.coo_matrix((vals, (rows, cols)), shape=(n, self.P)).tocsr()
        pair.sum_duplicates()
        return main, pair, FB, OB, FT, OT

    def pair_matrix(self, w_pair):
        Cm = np.zeros((self.C, self.C))
        iu = np.triu_indices(self.C, 1)
        Cm[iu] = w_pair[self.pidx[iu]]
        return Cm - Cm.T


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def sigmoid(x):
    return 1 / (1 + np.exp(-x))
