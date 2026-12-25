"""Test the 'bots show a clan you cannot find / full of bots' lead.

1. Main-ladder opponents: does any fingerprinted bot show a clan (in battle or on profile)?
2. Seasonal Trophy Road ('trail' + Ladder, also bots-enabled per trails.toml): sample opponents from
   focal logs, fetch profiles, fingerprint them, look at their clans.
3. For clans shown by bots (if any) and a random sample of clans shown by humans:
   /clans/{tag} resolves?  found via /clans?name= search?  member count?  share of sampled members
   (up to 8 per clan) that match the bot fingerprint?
Writes results/clans.txt.
"""
import os, sys, random, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import read_table
from crapi import Client, enc_tag, DATA_DIR, RES_DIR
from build import profile_features, is_seasonal_ladder
from botfeat import add_opp_features
from analyze_bots import fmt_ci

DATA = DATA_DIR; RES = RES_DIR
OUT = []
def P(*a):
    s = " ".join(str(x) for x in a); OUT.append(s); print(s)

def fp_of(profiles):
    df = add_opp_features(pd.DataFrame(profiles))
    return (df.s_never_clan & df.s_no_years & df.s_exp_min_kt & df.s_no_clan)

def prof_row(tag, p, status):
    d = profile_features(p) if p else {}
    d.update({"o_tag": tag, "prof_status": status, "log_status": np.nan, "o_fetched": np.nan, "ol_n": np.nan,
              "ol_oldest": np.nan, "ol_n_main_ladder": np.nan})
    return d

def main():
    c = Client(rate=9.0)
    rng = random.Random(5)
    b = read_table("battles")
    lab = read_table("labels").set_index("o_tag")
    opps = read_table("opps").set_index("o_tag")
    b["label"] = b.o_tag.map(lab.label)
    P("# Clan lead\n")
    bots = b[b.label == "bot"]
    P("1. Main ladder: bot battles where the bot shows a clan in the battle: %s" % fmt_ci(int(bots.o_clan.notna().sum()), len(bots)))
    bt = bots.o_tag.unique()
    pc = opps.loc[[t for t in bt if t in opps.index]].p_clan
    P("   bot profiles with a clan: %s" % fmt_ci(int(pc.notna().sum()), len(pc)))
    bot_clans = set(bots.o_clan.dropna()) | set(pc.dropna())

    # 2. seasonal trophy road opponents from focal logs
    foc = read_table("focal")
    seas = []
    for t in foc.tag:
        r = c.cached("/players/" + enc_tag(t) + "/battlelog")
        for x in ((r[1] if r else None) or []):
            if isinstance(x, dict) and is_seasonal_ladder(x):
                o = x["opponent"][0]
                seas.append({"focal": t, "o_tag": o["tag"], "o_clan": (o.get("clan") or {}).get("tag"),
                             "o_clan_name": (o.get("clan") or {}).get("name"), "f_start": x["team"][0].get("startingTrophies"),
                             "battleTime": x["battleTime"], "res": x["team"][0]["crowns"] > o["crowns"]})
    S = pd.DataFrame(seas).drop_duplicates("o_tag")
    P("\n2. Seasonal Trophy Road battles in focal logs: %d distinct opponents; showing a clan: %s" % (
        len(S), fmt_ci(int(S.o_clan.notna().sum()), len(S))))
    samp = S.sample(min(500, len(S)), random_state=1)
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda t: (t, c.player(t)), samp.o_tag))
    rows = [prof_row(t, p, s) for t, (s, p) in res]
    SP = pd.DataFrame(rows).merge(samp, on="o_tag")
    SP["FP"] = fp_of(rows).values
    ok = SP.prof_status == 200
    P("   sampled %d, profiles resolved %d, fingerprint bots: %s" % (len(SP), ok.sum(), fmt_ci(int(SP[ok].FP.sum()), int(ok.sum()))))
    P("   fingerprint bots that show a clan in battle: %s ; on profile: %s" % (
        fmt_ci(int((SP.FP & SP.o_clan.notna()).sum()), int(SP.FP.sum())), fmt_ci(int((SP.FP & SP.p_clan.notna()).sum()), int(SP.FP.sum()))))
    # clan-showing seasonal opponents that look odd (no YearsPlayed / exp at minimum) even if not full FP
    add = add_opp_features(SP)
    odd = add[ok & SP.o_clan.notna() & add.s_exp_min_kt & add.s_no_years]
    P("   clan-showing seasonal opponents with expLevel at KT minimum and no YearsPlayed badge: %d" % len(odd))
    bot_clans |= set(SP[SP.FP].o_clan.dropna()) | set(odd.o_clan.dropna())

    # 3. clan checks
    pinned = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clancheck_human_sample.txt")
    if os.path.exists(pinned) and not os.environ.get("CLANCHECK_NEW_SAMPLE"):
        hum_sample = [l.strip() for l in open(pinned, encoding="utf-8") if l.strip() and not l.startswith("//")]
    else:  # new deterministic draw (needs the API for clans not in the cache)
        hum_clans = sorted(set(b[(b.label == "human")].o_clan.dropna()))
        rng.shuffle(hum_clans)
        hum_sample = hum_clans[:250]
    groups = {"bot_or_odd": sorted(bot_clans), "human_sample": hum_sample}
    names = dict(zip(b.o_clan, b.o_clan_name)); names.update(dict(zip(S.o_clan, S.o_clan_name)))
    for gname, tags in groups.items():
        rec = []
        def one(tag):
            s1, cl = c.get("/clans/%s" % enc_tag(tag))
            nm = (cl or {}).get("name") or names.get(tag) or ""
            found = None
            if nm.strip():
                s2, sr = c.get("/clans?name=%s&limit=100" % urllib.parse.quote(nm.strip(), safe=""))
                found = any(x.get("tag") == tag for x in ((sr or {}).get("items") or [])) if s2 == 200 else None
            mem = (cl or {}).get("memberList") or []
            mt = [m["tag"] for m in mem]
            random.Random(tag).shuffle(mt)
            mp = []
            for t in mt[:8]:
                s3, p = c.player(t)
                mp.append(prof_row(t, p, s3))
            fpm = fp_of(mp).mean() if mp else np.nan
            return {"clan": tag, "status": s1, "members": (cl or {}).get("members"), "found_by_name": found,
                    "short_name": len(nm.strip()) < 3, "member_fp_share": fpm, "type": (cl or {}).get("type"),
                    "score": (cl or {}).get("clanScore")}
        with ThreadPoolExecutor(8) as ex:
            rec = list(ex.map(one, tags))
        R = pd.DataFrame(rec)
        if not len(R):
            P("\n3. %s: no clans" % gname); continue
        P("\n3. %s clans: n=%d" % (gname, len(R)))
        P("   /clans/{tag} resolves (200): %s ; 404: %d" % (fmt_ci(int((R.status == 200).sum()), len(R)), int((R.status == 404).sum())))
        f = R[R.found_by_name.notna()]
        P("   found by exact name search (top-100 results): %s" % fmt_ci(int(f.found_by_name.sum()), len(f)))
        P("   members: median %s, share with <=5 members %.1f%%" % (R.members.median(), 100 * (R.members <= 5).mean()))
        P("   share of sampled members matching the bot fingerprint: mean %.1f%%, clans with any bot-like member %.1f%%" % (
            100 * R.member_fp_share.mean(), 100 * (R.member_fp_share > 0).mean()))
        R.to_csv(os.path.join(RES, "clans_%s.csv" % gname), index=False)
    open(os.path.join(RES, "clans.txt"), "w", encoding="utf-8").write("\n".join(OUT))

if __name__ == "__main__":
    main()
