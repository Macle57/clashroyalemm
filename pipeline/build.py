"""Parse the raw cache into analysis tables (data/battles.parquet, data/opps.parquet, data/focal.parquet).

Battles: main Trophy Road ladder only (type == 'PvP' and gameMode.name == 'Ladder'),
from focal players' battle logs. One row per (focal, battle).
"""
import os, sqlite3, sys, json, zlib, pickle
from datetime import datetime, timezone
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tableio import write_table
from crapi import Client, enc_tag, DATA_DIR

DATA = DATA_DIR

def parse_t(s):
    return datetime.strptime(s[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp()

def is_main_ladder(b):
    return b.get("type") == "PvP" and (b.get("gameMode") or {}).get("name") == "Ladder"

def is_seasonal_ladder(b):
    return b.get("type") == "trail" and (b.get("gameMode") or {}).get("name") == "Ladder"

def norm_level(card):
    # API levels are rarity-relative; common maxLevel is 16, so shift every rarity to that scale.
    return card["level"] + (16 - card["maxLevel"])

def deck_stats(cards):
    lv = [norm_level(c) for c in cards]
    evo = [c["name"] for c in cards if c.get("evolutionLevel") == 1]
    hero = [c["name"] for c in cards if c.get("evolutionLevel") == 2]
    return {
        "avg_lvl": sum(lv) / len(lv) if lv else None,
        "min_lvl": min(lv) if lv else None,
        "max_lvl": max(lv) if lv else None,
        "lvl_spread": (max(lv) - min(lv)) if lv else None,
        "n_evo": len(evo), "n_hero": len(hero),
        "deck": "|".join(sorted(c["name"] for c in cards)),
        "cards": [(c["name"], c.get("evolutionLevel") or 0, norm_level(c)) for c in cards],
        "elixir": sum(c.get("elixirCost", 0) for c in cards) / max(1, len(cards)),
    }

def badge(p, name):
    for b in p.get("badges", []) or []:
        if b.get("name") == name:
            return b
    return None

def ach(p, name):
    for a in p.get("achievements", []) or []:
        if a.get("name") == name:
            return a.get("value")
    return None

def profile_features(p):
    yp = badge(p, "YearsPlayed")
    clan = p.get("clan") or {}
    cur = p.get("currentDeck") or []
    lv = [norm_level(c) for c in p.get("cards", []) or []]
    lv_sorted = sorted(lv, reverse=True)
    top8 = lv_sorted[:8]
    return {
        "p_name": p.get("name"),
        "p_exp": p.get("expLevel"), "p_kt": p.get("kingTowerLevel"),
        "p_exppts": p.get("expPoints"), "p_totexp": p.get("totalExpPoints"),
        "p_trophies": p.get("trophies"), "p_best": p.get("bestTrophies"),
        "p_wins": p.get("wins"), "p_losses": p.get("losses"), "p_battles": p.get("battleCount"),
        "p_3c": p.get("threeCrownWins"), "p_ccw": p.get("challengeCardsWon"),
        "p_cmw": p.get("challengeMaxWins"), "p_tbc": p.get("tournamentBattleCount"),
        "p_streak": p.get("currentWinLoseStreak"),
        "p_don": p.get("donations"), "p_totdon": p.get("totalDonations"),
        "p_wdw": p.get("warDayWins"), "p_ccc": p.get("clanCardsCollected"),
        "p_clan": clan.get("tag"), "p_clan_name": clan.get("name"), "p_role": p.get("role"),
        "p_years": yp.get("level") if yp else None, "p_years_progress": yp.get("progress") if yp else None,
        "p_nbadges": len(p.get("badges") or []),
        "p_teamplayer": ach(p, "Team Player"), "p_practice": ach(p, "Practice with Friends"),
        "p_tvroyale": ach(p, "TV Royale"), "p_tourn_player": ach(p, "Tournament Player"),
        "p_ncards": len(p.get("cards") or []), "p_coll": p.get("collectionLevel"),
        "p_legacy": p.get("legacyTrophyRoadHighScore"),
        "p_pol_null": p.get("currentPathOfLegendSeasonResult") is None,
        "p_pol_best_league": (p.get("bestPathOfLegendSeasonResult") or {}).get("leagueNumber"),
        "p_starpoints": p.get("starPoints"),
        "p_fav": (p.get("currentFavouriteCard") or {}).get("name"),
        "p_top8_lvl": sum(top8) / len(top8) if top8 else None,
        "p_avg_lvl": sum(lv) / len(lv) if lv else None,
        "p_curdeck": "|".join(sorted(c["name"] for c in cur)),
        "p_curdeck_lvl": (sum(norm_level(c) for c in cur) / len(cur)) if cur else None,
    }

def main():
    c = Client()
    st = sqlite3.connect(os.path.join(DATA, "crawl.sqlite"))
    focal = pd.read_sql("SELECT * FROM focal WHERE band >= 0", st)
    opp_tbl = pd.read_sql("SELECT * FROM opp", st)
    rows, frows = [], []
    opp_battles = {}  # opp tag -> list of (battleTime, focal tag)
    for f in focal.itertuples():
        r1 = c.cached("/players/" + enc_tag(f.tag)); r2 = c.cached("/players/" + enc_tag(f.tag) + "/battlelog")
        if not r1 or not r2 or not r1[1]:
            continue
        prof, blog, t_fetch = r1[1], r2[1] or [], r2[2]
        pf = profile_features(prof)
        pf.update({"tag": f.tag, "entry": f.entry, "band": f.band, "log_fetched": t_fetch,
                   "n_log": len(blog), "n_main_ladder": sum(map(is_main_ladder, blog)),
                   "n_seasonal_ladder": sum(map(is_seasonal_ladder, blog))})
        frows.append(pf)
        # chronological order oldest -> newest
        lad = sorted([b for b in blog if is_main_ladder(b)], key=lambda b: b["battleTime"])
        for i, b in enumerate(lad):
            t = b["team"][0]; o = b["opponent"][0]
            ts, os_ = deck_stats(t["cards"]), deck_stats(o["cards"])
            res = 1 if t["crowns"] > o["crowns"] else (0 if t["crowns"] < o["crowns"] else 0.5)
            row = {
                "focal": f.tag, "entry": f.entry, "battleTime": b["battleTime"], "t": parse_t(b["battleTime"]),
                "log_fetched": t_fetch, "idx": i, "n_lad_in_log": len(lad),
                "arena": (b.get("arena") or {}).get("rawName"),
                "f_start": t.get("startingTrophies"), "f_change": t.get("trophyChange"), "f_crowns": t["crowns"],
                "f_kt_now": prof.get("kingTowerLevel"), "f_exp_now": prof.get("expLevel"),
                "f_clan": (t.get("clan") or {}).get("tag"),
                "o_tag": o["tag"], "o_name": o.get("name"), "o_clan": (o.get("clan") or {}).get("tag"),
                "o_clan_name": (o.get("clan") or {}).get("name"),
                "o_start": o.get("startingTrophies"), "o_change": o.get("trophyChange"), "o_crowns": o["crowns"],
                "o_kthp": o.get("kingTowerHitPoints"), "f_kthp": t.get("kingTowerHitPoints"),
                "o_elixir_leaked": o.get("elixirLeaked"), "f_elixir_leaked": t.get("elixirLeaked"),
                "result": res,
            }
            row["referrer"] = f.detail[5:] if (f.entry == "snowball" and str(f.detail).startswith("from=")) else None
            row["f_tag"] = f.tag
            for k, v in ts.items(): row["f_" + k] = v
            for k, v in os_.items(): row["o_" + k] = v
            rows.append(row)
            opp_battles.setdefault(o["tag"], []).append(b["battleTime"])
    bat = pd.DataFrame(rows); foc = pd.DataFrame(frows)
    # opponents
    orows = []
    for o in opp_tbl.itertuples():
        r1 = c.cached("/players/" + enc_tag(o.tag)); r2 = c.cached("/players/" + enc_tag(o.tag) + "/battlelog")
        d = {"o_tag": o.tag, "prof_status": r1[0] if r1 else None, "log_status": r2[0] if r2 else None,
             "o_fetched": r2[2] if r2 else None, "p_fetched": r1[2] if r1 else None,
             "skipped_clan": o.prof_status == -2}
        if r1 and r1[1]:
            d.update(profile_features(r1[1]))
        ol = (r2[1] if r2 else None) or []
        if not isinstance(ol, list):
            d["log_body"] = str(ol)[:100]; ol = []
        times = [x["battleTime"] for x in ol]
        d["ol_n"] = len(ol)
        d["ol_oldest"] = parse_t(min(times)) if times else None
        d["ol_newest"] = parse_t(max(times)) if times else None
        d["ol_times"] = set(times)
        d["ol_n_main_ladder"] = sum(map(is_main_ladder, ol))
        d["ol_n_types"] = len(set((x.get("type"), (x.get("gameMode") or {}).get("name")) for x in ol))
        # in the opponent's own log: how often are their starting trophies identical to their opponent's?
        eq = [1 for x in ol if is_main_ladder(x) and x["team"][0].get("startingTrophies") == x["opponent"][0].get("startingTrophies")]
        d["ol_eq_trophy_frac"] = (len(eq) / d["ol_n_main_ladder"]) if d["ol_n_main_ladder"] else None
        decks = set("|".join(sorted(cc["name"] for cc in x["team"][0]["cards"])) for x in ol if is_main_ladder(x))
        d["ol_n_decks"] = len(decks)
        own_clans = set((x["team"][0].get("clan") or {}).get("tag") for x in ol if x.get("team"))
        d["ol_clans"] = "|".join(sorted(t for t in own_clans if t))
        orows.append(d)
    opps = pd.DataFrame(orows)
    # reciprocity per battle
    om = opps.set_index("o_tag")
    def recip(r):
        if r.o_tag not in om.index:
            return "unfetched"
        x = om.loc[r.o_tag]
        if x["log_status"] != 200:
            return "nolog" if pd.isna(x["log_status"]) else "log_" + str(int(x["log_status"]))
        if r.battleTime in x["ol_times"]:
            return "present"
        if x["ol_n"] == 0:
            return "missing_emptylog"
        if x["ol_n"] < 25:
            return "missing_shortlog"     # short log (<25 entries) that lacks the battle
        if x["ol_oldest"] is not None and x["ol_oldest"] < r.t:
            return "missing_longlog"      # long log spanning the battle time but lacking it (API keeps per-type windows)
        return "indeterminate"            # log full and rolled past the battle
    if len(bat):
        bat["recip"] = bat.apply(recip, axis=1)
        # battle identity: same time + same unordered pair of tags
        bat["bkey"] = bat.battleTime + "|" + bat.apply(lambda r: "|".join(sorted([r.focal, r.o_tag])), axis=1)
        bat["is_referrer_battle"] = bat.o_tag == bat.referrer
        # keep first focal perspective of each battle; flag duplicates
        bat = bat.sort_values(["entry", "focal"]).reset_index(drop=True)
        bat["dup"] = bat.duplicated("bkey", keep="first")
    opps = opps.drop(columns=["ol_times"])
    write_table(bat, "battles")
    write_table(opps, "opps")
    write_table(foc, "focal")
    print("battles", len(bat), "focal", len(foc), "opps", len(opps))
    if len(bat):
        print(bat["recip"].value_counts())

if __name__ == "__main__":
    main()
