"""Extract only the game-file rows and constants this study cites, from decoded client CSV/TOML files.

Usage: python -I datamine/extract_cited.py <decoded_root> <out_dir>
  <decoded_root> holds one folder per build (e.g. v17.456.261206/csv_logic/...), as written by tools/decode_sc.py.
Writes small CSV/TXT files into <out_dir>; each row carries the build it came from.
"""
import csv, os, re, sys

BUILDS = {  # folder -> (version name, approximate release)
    "v17.456.261206": ("17.456.261206", "2026-12-01"),
    "v140593015": ("14.593.15", "~2026-05"),
    "v90198022": ("9.198.22", "~2025-01"),
}
GLOBALS = ["K_FACTOR", "K_FACTOR_THRESHOLDS", "K_FACTOR_GATED", "REQUIRED_CARDS_KING_TOWER_LEVEL",
           "RANKED_DRAW_SCORE_PENALTY_PERCENT"]
TEXTS = ["TID_INFO_BLOCKED_BY_KINGLEVEL"]
TRAIL_SECTIONS = ["Default", "SeasonalTrophyRoad", "SeasonalDualTrophyRoad"]
LEAGUE_COLS = ["Name", "TemplateIndex", "LeagueIndex", "DivisionIndex", "RequiredWins", "LossSubtraction",
               "CardLevelCap", "GameMode", "IsEloBased", "WinsToCreateFloor", "SeasonResetWinMultiplier"]


def rows(path):
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        r = list(csv.reader(f))
    return r[0], r[2:]  # header, data (row 1 is the type row)


def main(root, out):
    os.makedirs(out, exist_ok=True)
    W = lambda name: csv.writer(open(os.path.join(out, name), "w", newline="", encoding="utf-8"))

    # globals.csv: the rating constants, every build
    w = W("globals.csv")
    w.writerow(["build", "Name", "NumberValue", "NumberArray", "raw_row"])
    for folder, (ver, _) in BUILDS.items():
        p = os.path.join(root, folder, "csv_logic", "globals.csv")
        if not os.path.exists(p):
            continue
        hdr, data = rows(p)
        for r in data:
            if r and r[0] in GLOBALS:
                d = dict(zip(hdr, r))
                w.writerow([ver, r[0], d.get("NumberValue", ""), d.get("NumberArray", ""), ",".join(r)])

    latest = os.path.join(root, "v17.456.261206")
    ver = BUILDS["v17.456.261206"][0]

    # arenas.csv: King Tower level required per arena (drives the +5 trophy gating)
    hdr, data = rows(os.path.join(latest, "csv_logic", "arenas.csv"))
    w = W("arenas_required_king_level.csv")
    cols = ["Name", "TrophyRoad", "IsInUse", "TrophyLimit", "RequiredKingLevel"]
    w.writerow(["build"] + cols)
    for r in data:
        d = dict(zip(hdr, r))
        if d.get("RequiredKingLevel"):
            w.writerow([ver] + [d.get(c, "") for c in cols])

    # exp_levels.csv: King Tower level reached at each XP level (gives the minimum XP per tower level)
    hdr, data = rows(os.path.join(latest, "csv_logic", "exp_levels.csv"))
    w = W("exp_levels_tower.csv")
    w.writerow(["build", "ExpLevel", "TowerLevel"])
    for r in data:
        d = dict(zip(hdr, r))
        w.writerow([ver, d["Name"], d["TowerLevel"]])

    # game_modes_base.csv: the BotBattle mode (non-empty columns only)
    hdr, data = rows(os.path.join(latest, "csv_logic", "game_modes_base.csv"))
    w = W("game_modes_botbattle.csv")
    w.writerow(["build", "column", "value"])
    for r in data:
        if r and r[0] == "BotBattle":
            for h, v in zip(hdr, r):
                if v:
                    w.writerow([ver, h, v])

    # ranked_leagues.csv: the Path of Legends league templates seen in the API data
    hdr, data = rows(os.path.join(latest, "csv_logic", "ranked_leagues.csv"))
    w = W("ranked_leagues_pol.csv")
    w.writerow(["build"] + LEAGUE_COLS)
    for r in data:
        d = dict(zip(hdr, r))
        if d.get("TemplateIndex", "").isdigit() and 42 <= int(d["TemplateIndex"]) <= 48:
            w.writerow([ver] + [d.get(c, "") for c in LEAGUE_COLS])

    # texts.csv: the English string shown to gated players
    w = W("texts.csv")
    w.writerow(["build", "TID", "EN"])
    for folder, (v, _) in BUILDS.items():
        p = os.path.join(root, folder, "csv_client", "texts.csv")
        if not os.path.exists(p):
            continue
        hdr, data = rows(p)
        for r in data:
            if r and r[0] in TEXTS:
                w.writerow([v, r[0], dict(zip(hdr, r)).get("EN", "")])

    # trails.toml: which trophy roads allow bots
    lines = open(os.path.join(latest, "csv_logic", "trails.toml"), encoding="utf-8").read().splitlines()
    with open(os.path.join(out, "trails_bots.txt"), "w", encoding="utf-8") as f:
        f.write("# build %s, csv_logic/trails.toml: BotsEnabled per trophy-road section (line numbers in the decoded file)\n" % ver)
        sec = None
        for i, line in enumerate(lines, 1):
            m = re.match(r"^\[(.+)\]\s*$", line.strip())
            if m:
                sec = m.group(1)
            elif "BotsEnabled" in line:
                f.write("[%s] line %d: %s\n" % (sec, i, line.strip()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
