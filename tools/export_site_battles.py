"""Maintainer tool: write the data behind the site's battle table (docs/battles.html).

  python tools/export_site_battles.py path/to/docs/assets/battles-data.js

One row per analysed battle in all four modes, stored by column as gzipped JSON in a small script file, so the page
also works when opened from disk. The page turns it back into a table and a CSV download.
"""
import base64, gzip, json, os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from tableio import read_table

MODES = ["Trophy Road", "Path of Legends", "Seasonal Trophy Road", "Royal Duel"]


def main(out):
    c = read_table("claims_battles")
    c["m"] = 0
    c["league"] = pd.NA
    c["is_bot"] = c.bot
    c["streak"] = (c.streak_sign.map({"W": 1, "L": -1}) * c.streak_len)
    r = read_table("ranked_battles")
    r = r[~r.dup & ~r.is_referrer_battle & r.o_bot.notna()].copy()
    r["m"] = r["mode"].map({"pol": 1, "seasonal": 2, "duel": 3})
    r["is_bot"] = r.o_bot
    r["streak"] = r.streak_signed.where(~r.streak_censored.astype(bool) & (r.streak_signed != 0))
    r["league"] = r.league.where(r["mode"] == "pol")
    r.loc[r["mode"].isin(["pol", "duel"]), "f_start"] = pd.NA
    cols = ["m", "battleTime", "f_tag", "f_start", "league", "streak", "result", "o_tag", "o_name", "is_bot",
            "f_avg_lvl", "o_avg_lvl", "f_deck", "o_deck"]
    d = pd.concat([c[cols], r[cols]], ignore_index=True).sort_values(["m", "f_tag", "battleTime"])
    cards = sorted({x for col in ("f_deck", "o_deck") for s in d[col].dropna().unique() for x in s.split("|")})
    code = {x: chr(0x100 + i) for i, x in enumerate(cards)}   # one character per card
    pack = lambda s: "".join(code[x] for x in s.split("|")) if isinstance(s, str) else ""
    players = list(dict.fromkeys(d.f_tag)); pix = {p: i for i, p in enumerate(players)}
    ints = lambda s: [None if pd.isna(x) else int(x) for x in s]
    t = d.battleTime
    data = {
        "modes": MODES, "cards": cards, "players": players, "n": len(d),
        "mode": ints(d.m), "time": [x[:8] + x[9:13] for x in t], "player": [pix[p] for p in d.f_tag],
        "trophies": ints(d.f_start), "league": ints(d.league), "streak": ints(d.streak),
        "result": ["L" if x == 0 else "W" if x == 1 else "D" for x in d.result],
        "tag": list(d.o_tag), "name": ["" if pd.isna(x) else x for x in d.o_name], "bot": ints(d.is_bot),
        "level": [round(float(x), 2) for x in d.f_avg_lvl], "oppLevel": [round(float(x), 2) for x in d.o_avg_lvl],
        "deck": [pack(s) for s in d.f_deck], "oppDeck": [pack(s) for s in d.o_deck],
    }
    raw = gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
    with open(out, "w", encoding="ascii", newline="\n") as f:
        f.write('window.battleData="' + base64.b64encode(raw).decode() + '"\n')
    print("%d battles: %s; %d cards; %.1f MB" % (len(d), d.m.value_counts().sort_index().to_dict(), len(cards), os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main(sys.argv[1])
