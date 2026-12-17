"""Parse ranked / competitive battles from the shared cache into tables.

Outputs (data/):
  ranked_battles.parquet  one row per (focal, battle) in a ranked mode; same columns as build.py's battles.parquet plus
                      mode-specific columns (see the schema at the bottom of results/ranked_report.txt)
  ranked_opps.parquet     one row per opponent: profile features, own-log features (for reciprocity)
  ranked_focal.parquet    one row per focal player

Focal players: everyone processed by ranked_crawl.py (entry pol_lb / clan_member / snowball) plus the ladder
crawl's focal players whose cached logs contain ranked battles (entry ladder_crawl:<entry>).
"""
import os, sqlite3, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import write_table
from crapi import Client, enc_tag, DATA_DIR
from build import parse_t, profile_features, norm_level
from ranked_crawl import mode_of

DATA = DATA_DIR

# CardLevelCap per PoL league. Current templates (ranked_leagues.csv templates 42-48, 7 leagues) set 16 = no cap;
# templates 35-41 used 15. Battle logs show uncapped levels (16 in league 1), so the cap is applied here.
POL_CAP = {L: 16 for L in range(1, 8)}
POL_CAP_ALT = {L: 15 for L in range(1, 8)}

def deck_stats(cards, cap=None):
    lv = [norm_level(c) for c in cards]
    lvc = [min(x, cap) for x in lv] if cap else lv
    evo = [c["name"] for c in cards if c.get("evolutionLevel") == 1]
    hero = [c["name"] for c in cards if c.get("evolutionLevel") == 2]
    n = len(lv)
    return {
        "avg_lvl": sum(lvc) / n if n else None,
        "min_lvl": min(lvc) if n else None,
        "max_lvl": max(lvc) if n else None,
        "lvl_spread": (max(lvc) - min(lvc)) if n else None,
        "avg_lvl_raw": sum(lv) / n if n else None,
        "avg_lvl_cap15": sum(min(x, 15) for x in lv) / n if n else None,
        "n_evo": len(evo), "n_hero": len(hero),
        "deck": "|".join(sorted(c["name"] for c in cards)),
        # same 3-tuple as build.py: (name, evolutionLevel, normalised level uncapped); star levels separately
        "cards": [(c["name"], c.get("evolutionLevel") or 0, norm_level(c)) for c in cards],
        "cards_star": [c.get("starLevel") or 0 for c in cards],
        "elixir": sum(c.get("elixirCost", 0) for c in cards) / max(1, n),
    }

def side_row(p, cap, prefix):
    d = {}
    for k, v in deck_stats(p.get("cards") or [], cap).items():
        d[prefix + k] = v
    sup = p.get("supportCards") or []
    d[prefix + "support"] = "|".join(s["name"] for s in sup) if sup else None
    d[prefix + "support_lvl"] = (sup[0]["level"] + 16 - sup[0]["maxLevel"]) if sup and "maxLevel" in sup[0] else None
    return d

def main():
    c = Client()
    rs = sqlite3.connect(os.path.join(DATA, "ranked_crawl.sqlite"))
    foc = pd.read_sql("SELECT * FROM focal WHERE status=200", rs)
    foc["source"] = "ranked_crawl"
    ladder_foc = pd.read_sql("SELECT tag, entry, detail FROM focal WHERE band >= 0", sqlite3.connect(os.path.join(DATA, "crawl.sqlite")))
    ladder_foc = ladder_foc[~ladder_foc.tag.isin(foc.tag)]
    ladder_foc["entry"] = "ladder_crawl:" + ladder_foc.entry
    ladder_foc["source"] = "ladder_crawl"
    ladder_foc["log_key"] = "/players/" + ladder_foc.tag.map(enc_tag) + "/battlelog"
    ladder_foc["prof_key"] = "/players/" + ladder_foc.tag.map(enc_tag)
    allf = pd.concat([foc[["tag", "entry", "detail", "source", "log_key", "prof_key"]],
                      ladder_foc[["tag", "entry", "detail", "source", "log_key", "prof_key"]]], ignore_index=True)
    opp_tbl = pd.read_sql("SELECT * FROM opp", rs).set_index("tag")

    rows, frows = [], []
    for f in allf.itertuples():
        r1 = c.cached(f.prof_key); r2 = c.cached(f.log_key)
        if not r1 or not r2 or not r1[1] or not isinstance(r2[1], list):
            continue
        prof, blog, t_fetch = r1[1], r2[1], r2[2]
        modes = [mode_of(b) for b in blog]
        if f.source == "ladder_crawl" and not any(modes):
            continue
        cur = prof.get("currentPathOfLegendSeasonResult") or {}
        best = prof.get("bestPathOfLegendSeasonResult") or {}
        last = prof.get("lastPathOfLegendSeasonResult") or {}
        pf = profile_features(prof)
        pf.update({"tag": f.tag, "entry": f.entry, "detail": f.detail, "source": f.source, "log_fetched": t_fetch,
                   "n_log": len(blog), "n_pol": modes.count("pol"), "n_seasonal": modes.count("seasonal"),
                   "n_duel": modes.count("duel"), "pol_league_now": cur.get("leagueNumber"),
                   "pol_rating_now": cur.get("trophies"), "pol_rank_now": cur.get("rank"),
                   "pol_best_league": best.get("leagueNumber"), "pol_best_rating": best.get("trophies"),
                   "pol_last_league": last.get("leagueNumber"), "pol_last_rating": last.get("trophies")})
        frows.append(pf)
        byt = sorted(blog, key=lambda b: b["battleTime"])
        all_modes_seq = [mode_of(b) or ("ladder" if b.get("type") == "PvP" and (b.get("gameMode") or {}).get("name") == "Ladder" else "other") for b in byt]
        for m in ("pol", "seasonal", "duel"):
            seq = [(i, b) for i, b in enumerate(byt) if mode_of(b) == m]
            for j, (i, b) in enumerate(seq):
                t = b["team"][0]; o = b["opponent"][0]
                L = b.get("leagueNumber")
                cap = POL_CAP.get(L) if m == "pol" else None
                res = 1 if t["crowns"] > o["crowns"] else (0 if t["crowns"] < o["crowns"] else 0.5)
                row = {
                    "focal": f.tag, "entry": f.entry, "battleTime": b["battleTime"], "t": parse_t(b["battleTime"]),
                    "log_fetched": t_fetch, "idx": j, "n_lad_in_log": len(seq), "n_mode_in_log": len(seq),
                    "idx_all": i, "n_log": len(byt),
                    "prev_mode_any": all_modes_seq[i - 1] if i > 0 else None,
                    "arena": (b.get("arena") or {}).get("rawName"),
                    "mode": m, "type": b.get("type"), "gm_name": (b.get("gameMode") or {}).get("name"),
                    "gm_id": (b.get("gameMode") or {}).get("id"), "league": L, "deckSelection": b.get("deckSelection"),
                    "eventTag": b.get("eventTag"), "card_cap": cap,
                    "f_start": t.get("startingTrophies"), "f_change": t.get("trophyChange"), "f_crowns": t["crowns"],
                    "f_kt_now": prof.get("kingTowerLevel"), "f_exp_now": prof.get("expLevel"),
                    "f_clan": (t.get("clan") or {}).get("tag"),
                    "o_tag": o["tag"], "o_name": o.get("name"), "o_clan": (o.get("clan") or {}).get("tag"),
                    "o_clan_name": (o.get("clan") or {}).get("name"),
                    "o_start": o.get("startingTrophies"), "o_change": o.get("trophyChange"), "o_crowns": o["crowns"],
                    "o_kthp": o.get("kingTowerHitPoints"), "f_kthp": t.get("kingTowerHitPoints"),
                    "o_pthp": sum(o.get("princessTowersHitPoints") or []), "f_pthp": sum(t.get("princessTowersHitPoints") or []),
                    "o_elixir_leaked": o.get("elixirLeaked"), "f_elixir_leaked": t.get("elixirLeaked"),
                    "f_global_rank": t.get("globalRank"), "o_global_rank": o.get("globalRank"),
                    "n_rounds": len(t.get("rounds") or []),
                    "result": res,
                }
                det = str(f.detail or "")
                row["referrer"] = det.split()[0][5:] if det.startswith("from=") else None
                row["f_tag"] = f.tag
                row.update(side_row(t, cap, "f_")); row.update(side_row(o, cap, "o_"))
                rows.append(row)
    bat = pd.DataFrame(rows); focal = pd.DataFrame(frows)
    print("battles", len(bat), "focal", len(focal), flush=True)

    # opponents: everyone met in a ranked battle that has a cached profile or log
    orows = []
    for ot, g in bat.groupby("o_tag"):
        rec = opp_tbl.loc[ot] if ot in opp_tbl.index else None
        pkey = rec.prof_key if rec is not None and isinstance(rec.prof_key, str) else "/players/" + enc_tag(ot)
        lkey = rec.log_key if rec is not None and isinstance(rec.log_key, str) else "/players/" + enc_tag(ot) + "/battlelog"
        r1 = c.cached(pkey); r2 = c.cached(lkey)
        d = {"o_tag": ot, "prof_status": r1[0] if r1 else None, "log_status": r2[0] if r2 else None,
             "o_fetched": r2[2] if r2 else None, "p_fetched": r1[2] if r1 else None,
             "crawl_rec": rec is not None, "log_key": lkey}
        if r1 and r1[1]:
            pp = r1[1]
            d.update(profile_features(pp))
            cur = pp.get("currentPathOfLegendSeasonResult") or {}
            d.update({"o_pol_league_now": cur.get("leagueNumber"), "o_pol_rating_now": cur.get("trophies"),
                      "o_pol_best_league": (pp.get("bestPathOfLegendSeasonResult") or {}).get("leagueNumber")})
        ol = (r2[1] if r2 else None) or []
        if not isinstance(ol, list):
            ol = []
        times = [x["battleTime"] for x in ol]
        d["ol_n"] = len(ol)
        d["ol_oldest"] = parse_t(min(times)) if times else None
        d["ol_newest"] = parse_t(max(times)) if times else None
        d["ol_times"] = set(times)
        d["ol_n_main_ladder"] = sum(1 for x in ol if x.get("type") == "PvP" and (x.get("gameMode") or {}).get("name") == "Ladder")
        d["ol_n_pol"] = sum(1 for x in ol if mode_of(x) == "pol")
        d["ol_n_seasonal"] = sum(1 for x in ol if mode_of(x) == "seasonal")
        d["ol_n_types"] = len(set((x.get("type"), (x.get("gameMode") or {}).get("name")) for x in ol))
        # activity shape of the opponent's own log (independent bot evidence: 24/7 play, one mode, low win rate)
        ts = sorted(parse_t(x) for x in times)
        gaps = np.diff(ts) / 3600 if len(ts) > 1 else np.array([])
        d["ol_span_h"] = (ts[-1] - ts[0]) / 3600 if ts else None
        d["ol_max_gap_h"] = float(gaps.max()) if len(gaps) else None
        d["ol_med_gap_min"] = float(np.median(gaps) * 60) if len(gaps) else None
        d["ol_hours_cov"] = len(set(int(x // 3600) % 24 for x in ts))
        d["ol_per_h"] = (len(ts) / d["ol_span_h"]) if ts and d["ol_span_h"] else None
        d["ol_share_seasonal"] = d["ol_n_seasonal"] / len(ol) if ol else None
        d["ol_share_pol"] = d["ol_n_pol"] / len(ol) if ol else None
        d["ol_wr"] = (sum(1 for x in ol if x["team"][0]["crowns"] > x["opponent"][0]["crowns"]) / len(ol)) if ol else None
        d["ol_own_clan_share"] = (sum(1 for x in ol if x["team"][0].get("clan")) / len(ol)) if ol else None
        d["ol_distinct_opp_share"] = (len(set(x["opponent"][0]["tag"] for x in ol)) / len(ol)) if ol else None
        own_clans = set((x["team"][0].get("clan") or {}).get("tag") for x in ol if x.get("team"))
        d["ol_clans"] = "|".join(sorted(t for t in own_clans if t))
        orows.append(d)
    opps = pd.DataFrame(orows)
    om = opps.set_index("o_tag")

    def recip(r):
        if r.o_tag not in om.index:
            return "unfetched"
        x = om.loc[r.o_tag]
        if pd.isna(x["log_status"]):
            return "nolog"
        if x["log_status"] != 200:
            return "log_" + str(int(x["log_status"]))
        if x["o_fetched"] < r.t + 60:
            return "log_before_battle"
        if r.battleTime in x["ol_times"]:
            return "present"
        if x["ol_n"] == 0:
            return "missing_emptylog"
        if x["ol_n"] < 25:
            return "missing_shortlog"
        if x["ol_oldest"] is not None and x["ol_oldest"] < r.t:
            return "missing_longlog"
        return "indeterminate"
    bat["recip"] = bat.apply(recip, axis=1)
    bat["bkey"] = bat.battleTime + "|" + bat.apply(lambda r: "|".join(sorted([r.focal, r.o_tag])), axis=1)
    bat["is_referrer_battle"] = bat.o_tag == bat.referrer
    pri = {"ranked_crawl": 0}
    bat["_src"] = bat.entry.str.startswith("ladder_crawl").astype(int)
    bat = bat.sort_values(["_src", "entry", "focal", "t"]).reset_index(drop=True).drop(columns="_src")
    bat["dup"] = bat.duplicated("bkey", keep="first")
    opps = opps.drop(columns=["ol_times"])
    write_table(bat, "ranked_battles_raw")
    write_table(opps, "ranked_opps")
    write_table(focal, "ranked_focal")
    print(bat.groupby(["mode", "league"], dropna=False).size().to_string())
    print(bat.recip.value_counts().to_string())

if __name__ == "__main__":
    main()
