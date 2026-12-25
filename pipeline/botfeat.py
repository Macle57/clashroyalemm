"""Bot-detection features shared by the analysis scripts."""
import re
import numpy as np
import pandas as pd

# minimum expLevel per King Tower level, from exp_levels.csv (TowerLevel column) in APK 17.456
MIN_EXP_FOR_KT = {1: 1, 2: 2, 3: 3, 4: 5, 5: 7, 6: 10, 7: 14, 8: 18, 9: 22, 10: 26, 11: 30,
                  12: 34, 13: 38, 14: 42, 15: 54, 16: 75}

TAG_ALPHA = "0289PYLQGRJCUV"

def tag_id(tag):
    n = 0
    for ch in tag.lstrip("#"):
        n = n * 14 + TAG_ALPHA.index(ch)
    return n

def tag_low(tag):
    try:
        return tag_id(tag) >> 8
    except ValueError:
        return np.nan

# generated-looking names: optional gamer prefix + Capitalised word(s), optional decoration suffix
_PREFIX = r"(XX|XD|NA|QQ|GG|OOF|Oof|ZZ|UwU|OG|SK|Pog|Yeet|Rekt|Giga|Sigma|Skibidi|Chonky|Cringe|Woke|Mac|Epic|Glitched|Doom|Lunar|Void|Abyssal|Mystic|Royal|Fearless|Reckless|Raging|Swift|Fast|Lucky|Deadly|Freaky|Bold|Zany|Troll|Cozy|Master|Big|Glacier|Clumsy|Brutal|Chaotic|Celestial|Nimble|Relentless|Balanced|Light|NoScope|Holy)"
NAME_RE = re.compile(r"^" + _PREFIX + r"[_ ]?[A-Za-z]{2,}[0-9]{0,3}[~‼★|¿♡⚡☯♔✡]?$")
DECOR_RE = re.compile(r"[~‼★|¿♡⚡☯♔✡]$")

def add_opp_features(o):
    """o: DataFrame of opponent profiles (opps.parquet). Adds boolean bot-signal columns."""
    o = o.copy()
    ok = o.prof_status == 200
    wl = o.p_wins / (o.p_wins + o.p_losses).replace(0, np.nan)
    o["wl"] = wl
    o["s_prof404"] = o.prof_status == 404
    o["s_no_clan"] = ok & o.p_clan.isna()
    o["s_no_years"] = ok & o.p_years.isna()
    o["s_never_clan"] = ok & (o.p_teamplayer == 0)
    o["s_donate_no_clan"] = ok & (o.p_teamplayer == 0) & (o.p_totdon > 0)
    o["s_exp_min_kt"] = ok & (o.p_exp == o.p_kt.map(MIN_EXP_FOR_KT))
    o["s_low_wl"] = ok & (wl < 0.40)
    o["s_no_clan_activity"] = ok & (o.p_battles > 2000) & (o.p_ccc == 0) & (o.p_wdw == 0)
    o["s_no_legacy"] = ok & o.p_legacy.isna()
    o["s_no_tourn"] = ok & (o.p_tbc == 0)
    o["s_no_starpoints"] = ok & o.p_starpoints.isna()
    o["s_totexp0"] = ok & (o.p_totexp == 0)
    o["s_new_tag"] = ok & (o.o_tag.map(lambda t: tag_id(t) if isinstance(t, str) else 0) >= 20.3e9)
    o["s_name_pattern"] = ok & o.p_name.fillna("").map(lambda s: bool(NAME_RE.match(s)))
    o["s_name_decor"] = ok & o.p_name.fillna("").map(lambda s: bool(DECOR_RE.search(s)))
    o["tag_low"] = o.o_tag.map(tag_low)
    # log-shape (not ground truth): short log that starts within 24h of the fetch
    o["s_log_short_recent"] = (o.log_status == 200) & (o.ol_n < 25) & ((o.o_fetched - o.ol_oldest) < 24 * 3600)
    o["s_log_ladder_only"] = (o.log_status == 200) & (o.ol_n > 0) & (o.ol_n_main_ladder == o.ol_n)
    return o

SIGNALS = [
    ("s_prof404", "profile returns 404"),
    ("s_no_clan", "no clan on profile"),
    ("s_no_years", "no 'YearsPlayed' badge"),
    ("s_never_clan", "'Team Player' achievement = 0 (never joined a clan)"),
    ("s_donate_no_clan", "totalDonations > 0 but never joined a clan"),
    ("s_exp_min_kt", "expLevel == minimum expLevel for its King Tower level"),
    ("s_low_wl", "career win rate < 40%"),
    ("s_no_clan_activity", ">2000 battles but 0 clan cards & 0 war wins"),
    ("s_no_legacy", "legacyTrophyRoadHighScore missing"),
    ("s_no_tourn", "tournamentBattleCount = 0"),
    ("s_no_starpoints", "starPoints field absent (API only)"),
    ("s_totexp0", "totalExpPoints = 0 (API only)"),
    ("s_new_tag", "tag id >= 20.3e9 (account created recently)"),
    ("s_name_pattern", "generated-looking name (prefix+Word)"),
    ("s_name_decor", "name ends in decoration glyph (~ ‼ ★ | ...)"),
    ("s_log_short_recent", "battle log < 25 entries, all within 24h"),
    ("s_log_ladder_only", "battle log contains only Trophy Road ladder"),
]
