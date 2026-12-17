# Client datamine

The game client ships its balance and configuration data as compressed CSV/TOML files. We decoded three Android
builds to check what the client says about trophies, King Tower gating and bots. Supercell's files are not
republished here: `cited/` holds only the rows and constants the report cites, each tagged with the build it came from.

## Builds

| Build | Release | Source |
|---|---|---|
| 17.456.261206 | 2026-12-01 | APKPure XAPK |
| 14.593.15 | ~2026-05 | APKPure XAPK |
| 9.198.22 | ~2025-01 | APKPure XAPK |

## What is cited

| File | From | Used for |
|---|---|---|
| `cited/globals.csv` | `csv_logic/globals.csv`, all 3 builds | `K_FACTOR` = 60 (one tier at threshold 0), `K_FACTOR_GATED` = 10 (so ±5 trophies), identical since at least Jan 2025; `REQUIRED_CARDS_KING_TOWER_LEVEL`, `RANKED_DRAW_SCORE_PENALTY_PERCENT` (17.456) |
| `cited/arenas_required_king_level.csv` | `csv_logic/arenas.csv`, 17.456 | `RequiredKingLevel` per arena: drives the "+5 trophies" gating. Read by `pipeline/analyze_claims.py` |
| `cited/exp_levels_tower.csv` | `csv_logic/exp_levels.csv`, 17.456 | King Tower level per XP level, which gives the minimum XP level for each tower level (the bot fingerprint; hard-coded as `MIN_EXP_FOR_KT` in `pipeline/botfeat.py`) |
| `cited/texts.csv` | `csv_client/texts.csv`, all 3 builds | `TID_INFO_BLOCKED_BY_KINGLEVEL`, the English message gated players see |
| `cited/trails_bots.txt` | `csv_logic/trails.toml`, 17.456 | `BotsEnabled` per trophy road: true only for `[Default]` (Trophy Road) and `[SeasonalDualTrophyRoad]`; false for `[PathOfLegends]` and the rest |
| `cited/game_modes_botbattle.csv` | `csv_logic/game_modes_base.csv`, 17.456 | the `BotBattle` mode (`Players=PvBot`, `ValidLadderMode=true`) |
| `cited/ranked_leagues_pol.csv` | `csv_logic/ranked_leagues.csv`, 17.456 | Path of Legends league templates 42–48: 7 leagues, `IsEloBased` only in the last, `CardLevelCap` 16, season-reset win multipliers |

## Method

1. Download the XAPK for a build (we used APKPure; any source of the official package works).
2. `sh datamine/tools/extract_apk_assets.sh <file.xapk> <out_dir>` unzips the base and asset-pack APKs, takes
   `assets/csv_logic`, `assets/csv_client` and `assets/version.number`, and decodes every file with
   `tools/decode_sc.py`. Files may carry a `Sig:` prefix and an `SC` header; the payload is either classic Supercell
   LZMA (5 property bytes + a 4-byte size, padded to the 8-byte `.lzma` header) or zstd.
3. `python -I datamine/extract_cited.py <decoded_root> datamine/cited` writes the files above. It expects one folder
   per build named `v17.456.261206`, `v140593015` and `v90198022`.
4. `tools/row.py <file.csv> <Name>` prints the non-empty columns of a row; `tools/globals_cmp.py <decoded_root> <builds...>`
   compares `globals.csv` across builds.
