"""Supplementary checks: joint model for claims 2+3, gating restricted to fresh battles, bot timing."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table
from crapi import DATA_DIR, RES_DIR
from analyze_bots import fmt_ci
from analyze_claims import logit

DATA = DATA_DIR; RES = RES_DIR
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s)

b = read_table("claims_battles")
P("# Supplementary checks\n")

# joint model: streak + deck strength + band + previous opponent
d = b.dropna(subset=["streak_len", "delta", "prev_bot"]).copy()
d = d[d.streak_sign.isin(["W", "L"])]
d["streak5"] = (np.where(d.streak_sign == "L", -1, 1) * d.streak_len.clip(upper=5)).astype(int)
d["dq"] = pd.cut(d.delta, [-99, -1.25, -0.75, 0.75, 1.25, 1.75, 99]).astype(str)
orr = logit(d, "bot", ["streak5", "dq", "band", "prev_bot"])
P("Joint logistic model bot ~ streak + deck-strength bin + band + previous-opponent-bot (n=%d). Odds ratios:" % len(d))
P("  streak (ref L1): " + ", ".join("%s=%.2f" % (k[8:], v) for k, v in orr.items() if k.startswith("streak5")))
P("  deck strength (ref typical -0.75..0.75): " + ", ".join("%s=%.2f" % (k[3:], v) for k, v in orr.items() if k.startswith("dq_")))
P("  previous opponent bot: %.2f" % orr[[k for k in orr.index if k.startswith("prev")][0]])

# deck-ahead players: how often are they currently below their best / on a losing run?
P("\nShare of battles where the focal player came off a loss, by deck-strength bin:")
for k, g in d.groupby("dq"):
    P("  %-16s after-loss %.1f%%, median trophies %d, n=%d" % (k, 100 * (g.streak_sign == "L").mean(), g.f_start.median(), len(g)))

# gating among fresh battles
w = b[(b.result == 1) & b.f_change.notna()].copy()
w["gated"] = w.f_change <= 12
fresh = w[(w.log_fetched - w.t) < 24 * 3600]
ok = fresh[fresh.kt_gap >= 0]
P("\nGated wins (<=12 trophies) among wins <24h before the profile fetch:")
P("  KT below arena requirement: %s" % fmt_ci(int(fresh[fresh.kt_gap < 0].gated.sum()), int((fresh.kt_gap < 0).sum())))
P("  KT ok, deck <=-1.25 behind peers: %s" % fmt_ci(int(ok[ok.delta <= -1.25].gated.sum()), int((ok.delta <= -1.25).sum())))
P("  KT ok, deck typical: %s" % fmt_ci(int(ok[ok.delta.abs() < 0.75].gated.sum()), int((ok.delta.abs() < 0.75).sum())))
P("  KT ok, any deck: %s" % fmt_ci(int(ok.gated.sum()), len(ok)))
og = w[(w.kt_gap >= 0) & w.gated]
P("Older gated wins with current KT >= requirement: %d; of these with KT gap exactly 0 (KT likely raised since): %d" % (len(og), int((og.kt_gap == 0).sum())))
P("Trophy changes for gated players' losses vs their opponents' gains:")
lg = b[(b.result == 0) & (b.kt_gap < 0) & b.f_change.notna()]
P("  gated player loses %s; opponent gains %s" % (lg.f_change.value_counts().to_dict(), lg.o_change.describe().round(1).to_dict()))

# bot share by hour of day (UTC) -- queue population effect?
b["hour"] = pd.to_datetime(b.t, unit="s").dt.hour
P("\nBot share by UTC hour (band-standardised):")
w8 = b.band.value_counts(normalize=True)
hrs = []
for h, g in b.groupby("hour"):
    r = g.groupby("band").bot.mean(); ww = w8[r.index]
    hrs.append("%02d:%.0f%%" % (h, 100 * (r * ww).sum() / ww.sum()))
P("  " + " ".join(hrs))

# card win rates standardised by trophy band for reel-named cards
open(os.path.join(RES, "supplement.txt"), "w", encoding="utf-8").write("\n".join(OUT))
