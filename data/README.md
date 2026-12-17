# Data

The tables are too big for git; they are on the GitHub release
[`data-v1`](https://github.com/Macle57/clashroyalemm/releases/tag/data-v1). `python tools/download_data.py` fetches
them into this folder and checks them against `SHA256SUMS.txt`.

## Downloads

| Asset | Size | Contents |
|---|---|---|
| [`clashroyalemm-tables-v1.zip`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/clashroyalemm-tables-v1.zip) | 58 MB | every table below plus the matchup-model parameters and the crawl state, in one file |
| `<table>.parquet` | see below | each table on its own |
| [`claims_battles.csv.gz`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/claims_battles.csv.gz), [`ranked_battles.csv.gz`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/ranked_battles.csv.gz), [`labels.csv.gz`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/labels.csv.gz) | 16 MB together | the main tables as gzipped CSV; list columns are JSON text |
| [`matchup_params.json`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/matchup_params.json) + [`.npz`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/matchup_params.npz) | 0.6 MB | per-fold matchup-model parameters (archetype, card and card-pair strengths); load with `pipeline/tableio.read_params` |
| [`matchup_streak_null.npz`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/matchup_streak_null.npz) | 1 MB | permutation null distributions from `matchup_streak.py` |
| [`crawl.sqlite`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/crawl.sqlite) | 16 MB | ladder crawl state: clans found and sampled, candidates, focal players with how they entered the sample (`entry`, `detail`), opponents fetched |
| [`ranked_crawl.sqlite`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/ranked_crawl.sqlite) | 10 MB | the same for the ranked crawl (`stratum` = mode/league) |
| [`reference.sqlite`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/reference.sqlite) | 0.1 MB | the 1,000 reference accounts (`pol_top1000`, `clan_elder_donor`) |
| [`cache.sqlite`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/cache.sqlite) | 1.5 GB | every raw API response: table `resp(path, status, fetched, body)`, body = zlib-compressed JSON; `path` is the API path, e.g. `/players/%23TAG/battlelog` |
| [`SHA256SUMS.txt`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/SHA256SUMS.txt) | | checksums of every asset |

Player tags and names are public Clash Royale API data. Times are UTC. `battleTime` is the API's
`YYYYMMDDTHHMMSS.sssZ` string; columns named `t`, `*_fetched`, `ol_oldest`/`ol_newest` are Unix seconds.

## Reading the tables

```python
import pandas as pd
b = pd.read_parquet("data/claims_battles.parquet")           # any Parquet reader works (pandas, polars, R arrow, DuckDB)
# or, to get decks back as lists of (card, evo, level) tuples exactly as the pipeline uses them:
import sys; sys.path.insert(0, "pipeline")
from tableio import read_table
b = read_table("battles")
```

Conventions: `f_` = the sampled ("focal") player, `o_` = the opponent, `p_` = from the opponent's `/players`
profile, `ol_` = from the opponent's own battle log. Card levels are normalised to the 16-level scale:
level + (16 − maxLevel). Decks (`f_cards`, `o_cards`) are lists of (card name, evolution level 0/1/2, level); in
Parquet they are `list<struct<name, evo, level>>`.

## Tables

- [`claims_battles`](#claims_battles)
- [`battles`](#battles)
- [`opps`](#opps)
- [`labels`](#labels)
- [`focal`](#focal)
- [`reference_profiles`](#reference_profiles)
- [`ranked_battles`](#ranked_battles)
- [`ranked_battles_raw`](#ranked_battles_raw)
- [`ranked_opps`](#ranked_opps)
- [`ranked_focal`](#ranked_focal)
- [`matchup_base`](#matchup_base)
- [`matchup_scores`](#matchup_scores)

### claims_battles

battles rows deduplicated, referrer battles removed and opponent label known, plus bot label, streak, deck-strength and King Tower features (deck card lists dropped). Written by pipeline/analyze_claims.py.

67045 rows, 59 columns, 5.8 MB. Download: [`claims_battles.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/claims_battles.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `focal` | string | 0 | Tag of the focal (sampled) player whose battle log this row comes from (same as f_tag). |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `battleTime` | string | 0 | Battle time as the API string (UTC, e.g. 20261208T195238.158Z). |
| `t` | double | 0 | battleTime as Unix seconds (UTC). |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `idx` | int64 | 0 | 0-based position of the battle among the focal's battles of the same kind in the fetched log, oldest = 0 (ladder tables: main Trophy Road ladder battles; ranked tables: battles of the same mode). |
| `n_lad_in_log` | int64 | 0 | Number of battles of the same kind in the focal's fetched log (ladder tables: main Trophy Road ladder battles; ranked tables: battles of this row's mode, equal to n_mode_in_log). |
| `arena` | string | 0 | Arena rawName of the battle from the API (e.g. Arena_L13; in ranked modes e.g. Arena_competitive, SeasonalArenas_202612_Arena1). |
| `f_start` | double | 0 | Focal player's startingTrophies in the battle (trophies). Ladder battles/claims_battles/matchup_base: Trophy Road trophies (claims_battles fills null with 0; matchup_base fills null from o_start and drops rows still null). Ranked tables: seasonal trophies, PoL league-7 Elo rating or duel steps; null in PoL leagues 1-6. |
| `f_change` | double | 2 | Focal player's trophyChange from the battle (trophies, or rating/steps in ranked modes); null when the API omits it. |
| `f_crowns` | int64 | 0 | Crowns the focal player took in the battle (0-3). |
| `f_kt_now` | int64 | 0 | Focal player's King Tower level from their profile at fetch time (current, not necessarily the level at battle time). |
| `f_exp_now` | int64 | 0 | Focal player's experience level (expLevel) from their profile at fetch time. |
| `f_clan` | string | 25 | Clan tag the focal player showed in the battle; null if none. |
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `o_name` | string | 0 | Opponent's in-game name as shown in the battle. |
| `o_clan` | string | 66 | Clan tag the opponent showed in the battle; null if none (a key bot cue). |
| `o_clan_name` | string | 66 | Name of the clan the opponent showed in the battle; null if none. |
| `o_start` | double | 0 | Opponent's startingTrophies in the battle (same units and null rules as f_start). |
| `o_change` | double | 4 | Opponent's trophyChange from the battle (trophies, or rating/steps in ranked modes). |
| `o_crowns` | int64 | 0 | Crowns the opponent took in the battle (0-3). |
| `o_kthp` | int64 | 0 | Opponent's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `f_kthp` | int64 | 0 | Focal player's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `o_elixir_leaked` | double | 0 | Elixir the opponent leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_elixir_leaked` | double | 0 | Elixir the focal player leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `result` | double | 0 | Battle outcome for the focal player by crowns: 1 = win, 0 = loss, 0.5 = draw. |
| `referrer` | string | 49 | For snowball focal players: tag of the earlier focal player in whose battle they were found; null otherwise. |
| `f_tag` | string | 0 | Focal player's tag (duplicate of focal). |
| `f_avg_lvl` | double | 0 | Mean normalised card level of the focal player's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `f_min_lvl` | int64 | 0 | Lowest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_max_lvl` | int64 | 0 | Highest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the focal player's deck (levels). |
| `f_n_evo` | int64 | 0 | Number of cards in the focal player's deck played as an evolution (evolutionLevel 1). |
| `f_n_hero` | int64 | 0 | Number of cards in the focal player's deck played as a hero (evolutionLevel 2). |
| `f_deck` | string | 0 | The focal player's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `f_elixir` | double | 0 | Average elixir cost of the focal player's deck's cards. |
| `o_avg_lvl` | double | 0 | Mean normalised card level of the opponent's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `o_min_lvl` | int64 | 0 | Lowest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_max_lvl` | int64 | 0 | Highest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the opponent's deck (levels). |
| `o_n_evo` | int64 | 0 | Number of cards in the opponent's deck played as an evolution (evolutionLevel 1). |
| `o_n_hero` | int64 | 0 | Number of cards in the opponent's deck played as a hero (evolutionLevel 2). |
| `o_deck` | string | 0 | The opponent's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `o_elixir` | double | 0 | Average elixir cost of the opponent's deck's cards. |
| `recip` | string | 0 | Reciprocity check of the battle against the opponent's own battle log: present, missing_shortlog (log <25 entries lacks it), missing_emptylog, missing_longlog (log spans the battle time but lacks it), indeterminate (log rolled past it), nolog (opponent log not fetched), unfetched, log_<status>; ranked tables add log_before_battle (log fetched <60 s after the battle). |
| `bkey` | string | 0 | Battle identity: battleTime + '/' + the two player tags sorted and joined by '/' (same battle seen from both sides gets one key). |
| `is_referrer_battle` | bool | 0 | True when the opponent is this focal player's referrer (the battle that led the crawl to them); excluded from analyses. |
| `dup` | bool | 0 | True for the second and later copies of a battle (same bkey) seen from another focal player's perspective; keep ~dup for unique battles (ranked tables keep ranked-crawl focal players' copies first). |
| `label` | string | 0 | Opponent bot label: 'bot' (profile fetched and matches the fingerprint FP), 'human' (profile fetched without the fingerprint, or lookup skipped because a clan was shown in the battle), 'unknown' (no profile, no clan shown). |
| `bot` | double | 0 | 1.0 if the opponent's label is 'bot', else 0.0. |
| `band` | int64 | 0 | Trophy band. focal table: min(profile trophies at crawl time // 1000, 14). claims_battles and matchup_base: focal's starting trophies (f_start) // 1000, capped at 13. |
| `streak_len` | double | 16 | Length of the run of identical results right before this battle in the focal's log. claims_battles/matchup_base: main-ladder sequence, capped at 7, 0 if the previous battle was a draw, null for the first battle or when the run reaches the start of the log at < 7 (censored). ranked_battles: per mode, uncapped, 1 for a draw, null only for the first in-mode battle (censoring in streak_censored). |
| `streak_sign` | string | 5 | Result that forms that run: 'W' wins, 'L' losses, 'D' previous battle was a draw; null for the first battle in the sequence. |
| `prev_bot` | double | 5 | Whether the previous battle's opponent (in the focal's chronological sequence; ladder: full ladder log before dedup; ranked: same mode) was a bot (1/0; ranked uses o_bot, so can be null); null for the first battle. |
| `ref_lvl` | double | 0 | Reference deck level: median deck avg level (normalised) of human players (focal decks + human-opponent decks) in the focal's 200-trophy bin of f_start. |
| `delta` | double | 0 | Focal deck strength relative to trophy peers: f_avg_lvl - ref_lvl (levels; negative = under-levelled). |
| `dbin` | dictionary<values=string, indices=int8, ordered=1> | 0 | delta binned into 7 labelled bands (<=-1.75 ... typical (+-0.75) ... >=+1.75 levels). |
| `req_kt` | int64 | 0 | RequiredKingLevel of the highest Trophy Road arena whose trophy limit is <= f_start (arenas.csv, client 17.456); 0 below the first gated arena. |
| `kt_gap` | int64 | 0 | f_kt_now - req_kt: focal's current King Tower level minus the arena's required King level (negative = below requirement). |

### battles

One row per (focal player, main Trophy Road ladder battle) from the focal's battle log (a battle met by two focal players appears twice; see dup). Written by pipeline/build.py.

68361 rows, 50 columns, 6.6 MB. Download: [`battles.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/battles.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `focal` | string | 0 | Tag of the focal (sampled) player whose battle log this row comes from (same as f_tag). |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `battleTime` | string | 0 | Battle time as the API string (UTC, e.g. 20261208T195238.158Z). |
| `t` | double | 0 | battleTime as Unix seconds (UTC). |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `idx` | int64 | 0 | 0-based position of the battle among the focal's battles of the same kind in the fetched log, oldest = 0 (ladder tables: main Trophy Road ladder battles; ranked tables: battles of the same mode). |
| `n_lad_in_log` | int64 | 0 | Number of battles of the same kind in the focal's fetched log (ladder tables: main Trophy Road ladder battles; ranked tables: battles of this row's mode, equal to n_mode_in_log). |
| `arena` | string | 0 | Arena rawName of the battle from the API (e.g. Arena_L13; in ranked modes e.g. Arena_competitive, SeasonalArenas_202612_Arena1). |
| `f_start` | double | 0 | Focal player's startingTrophies in the battle (trophies). Ladder battles/claims_battles/matchup_base: Trophy Road trophies (claims_battles fills null with 0; matchup_base fills null from o_start and drops rows still null). Ranked tables: seasonal trophies, PoL league-7 Elo rating or duel steps; null in PoL leagues 1-6. |
| `f_change` | double | 2 | Focal player's trophyChange from the battle (trophies, or rating/steps in ranked modes); null when the API omits it. |
| `f_crowns` | int64 | 0 | Crowns the focal player took in the battle (0-3). |
| `f_kt_now` | int64 | 0 | Focal player's King Tower level from their profile at fetch time (current, not necessarily the level at battle time). |
| `f_exp_now` | int64 | 0 | Focal player's experience level (expLevel) from their profile at fetch time. |
| `f_clan` | string | 26 | Clan tag the focal player showed in the battle; null if none. |
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `o_name` | string | 0 | Opponent's in-game name as shown in the battle. |
| `o_clan` | string | 65 | Clan tag the opponent showed in the battle; null if none (a key bot cue). |
| `o_clan_name` | string | 65 | Name of the clan the opponent showed in the battle; null if none. |
| `o_start` | double | 0 | Opponent's startingTrophies in the battle (same units and null rules as f_start). |
| `o_change` | double | 4 | Opponent's trophyChange from the battle (trophies, or rating/steps in ranked modes). |
| `o_crowns` | int64 | 0 | Crowns the opponent took in the battle (0-3). |
| `o_kthp` | int64 | 0 | Opponent's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `f_kthp` | int64 | 0 | Focal player's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `o_elixir_leaked` | double | 0 | Elixir the opponent leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_elixir_leaked` | double | 0 | Elixir the focal player leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `result` | double | 0 | Battle outcome for the focal player by crowns: 1 = win, 0 = loss, 0.5 = draw. |
| `referrer` | string | 48 | For snowball focal players: tag of the earlier focal player in whose battle they were found; null otherwise. |
| `f_tag` | string | 0 | Focal player's tag (duplicate of focal). |
| `f_avg_lvl` | double | 0 | Mean normalised card level of the focal player's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `f_min_lvl` | int64 | 0 | Lowest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_max_lvl` | int64 | 0 | Highest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the focal player's deck (levels). |
| `f_n_evo` | int64 | 0 | Number of cards in the focal player's deck played as an evolution (evolutionLevel 1). |
| `f_n_hero` | int64 | 0 | Number of cards in the focal player's deck played as a hero (evolutionLevel 2). |
| `f_deck` | string | 0 | The focal player's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `f_cards` | list<card> | 0 | The focal player's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `f_elixir` | double | 0 | Average elixir cost of the focal player's deck's cards. |
| `o_avg_lvl` | double | 0 | Mean normalised card level of the opponent's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `o_min_lvl` | int64 | 0 | Lowest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_max_lvl` | int64 | 0 | Highest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the opponent's deck (levels). |
| `o_n_evo` | int64 | 0 | Number of cards in the opponent's deck played as an evolution (evolutionLevel 1). |
| `o_n_hero` | int64 | 0 | Number of cards in the opponent's deck played as a hero (evolutionLevel 2). |
| `o_deck` | string | 0 | The opponent's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `o_cards` | list<card> | 0 | The opponent's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `o_elixir` | double | 0 | Average elixir cost of the opponent's deck's cards. |
| `recip` | string | 0 | Reciprocity check of the battle against the opponent's own battle log: present, missing_shortlog (log <25 entries lacks it), missing_emptylog, missing_longlog (log spans the battle time but lacks it), indeterminate (log rolled past it), nolog (opponent log not fetched), unfetched, log_<status>; ranked tables add log_before_battle (log fetched <60 s after the battle). |
| `bkey` | string | 0 | Battle identity: battleTime + '/' + the two player tags sorted and joined by '/' (same battle seen from both sides gets one key). |
| `is_referrer_battle` | bool | 0 | True when the opponent is this focal player's referrer (the battle that led the crawl to them); excluded from analyses. |
| `dup` | bool | 0 | True for the second and later copies of a battle (same bkey) seen from another focal player's perspective; keep ~dup for unique battles (ranked tables keep ranked-crawl focal players' copies first). |

### opps

One row per opponent met in the ladder crawl, with profile features (p_*) and features of the opponent's own battle log (ol_*). Written by pipeline/build.py.

63983 rows, 54 columns, 4.6 MB. Download: [`opps.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/opps.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `prof_status` | double | 24 | HTTP status of the cached /players profile fetch (200 ok, 404 not found); null when the profile was never fetched. |
| `log_status` | double | 69 | HTTP status of the cached /players/{tag}/battlelog fetch (200 ok); null when the log was never fetched (NaN placeholder in reference_profiles). |
| `o_fetched` | double | 69 | Unix seconds when the opponent's battle log was fetched; null if not fetched (NaN placeholder in reference_profiles). |
| `p_fetched` | double | 24 | Unix seconds when the opponent's profile was fetched; null if not fetched. |
| `skipped_clan` | bool | 0 | True when the crawler skipped this opponent's profile/log lookup because they showed a clan in the battle (such opponents are labelled human). |
| `p_name` | string | 24 | Player name from the profile. |
| `p_exp` | double | 24 | Experience (King) level, expLevel, from the profile. |
| `p_kt` | double | 24 | King Tower level (kingTowerLevel) from the profile. |
| `p_exppts` | double | 24 | expPoints from the profile: XP collected toward the next experience level. |
| `p_totexp` | double | 24 | totalExpPoints from the profile (lifetime XP; 0 is a bot signal). |
| `p_trophies` | double | 24 | Current Trophy Road trophies from the profile. |
| `p_best` | double | 24 | Best (highest ever) trophies, bestTrophies, from the profile. |
| `p_wins` | double | 24 | Career wins from the profile. |
| `p_losses` | double | 24 | Career losses from the profile. |
| `p_battles` | double | 24 | Career battle count (battleCount) from the profile. |
| `p_3c` | double | 24 | Career three-crown wins from the profile. |
| `p_ccw` | double | 24 | challengeCardsWon from the profile (cards won in challenges). |
| `p_cmw` | double | 24 | challengeMaxWins from the profile (best wins in a single challenge run). |
| `p_tbc` | double | 24 | tournamentBattleCount from the profile (0 is a bot signal). |
| `p_streak` | double | 24 | currentWinLoseStreak from the profile (signed current streak as reported by the API). |
| `p_don` | double | 24 | donations from the profile (cards donated in the current clan week). |
| `p_totdon` | double | 24 | totalDonations from the profile (lifetime cards donated). |
| `p_wdw` | double | 24 | warDayWins from the profile (clan war day wins). |
| `p_ccc` | double | 24 | clanCardsCollected from the profile. |
| `p_clan` | string | 86 | Tag of the player's current clan from the profile; null if not in a clan. |
| `p_clan_name` | string | 86 | Name of the player's current clan; null if not in a clan. |
| `p_role` | string | 86 | Role in current clan (member, elder, coLeader, leader); null if not in a clan. |
| `p_years` | double | 79 | Level of the 'YearsPlayed' badge (years); null when the badge is absent (a bot signal). |
| `p_years_progress` | double | 79 | Progress value of the 'YearsPlayed' badge (raw API number, 365-3993 in the data; unit not stated, reads like days played); null without the badge. |
| `p_nbadges` | double | 24 | Number of badges on the profile. |
| `p_teamplayer` | double | 24 | Value of the 'Team Player' achievement (clan joining); 0 = never joined a clan. |
| `p_practice` | double | 24 | Value of the 'Practice with Friends' achievement. |
| `p_tvroyale` | double | 24 | Value of the 'TV Royale' achievement. |
| `p_tourn_player` | double | 24 | Value of the 'Tournament Player' achievement. |
| `p_ncards` | double | 24 | Number of distinct cards in the player's collection. |
| `p_coll` | double | 24 | collectionLevel from the profile. |
| `p_legacy` | double | 89 | legacyTrophyRoadHighScore (best score on the old Trophy Road); null when absent (a bot signal). |
| `p_pol_null` | bool | 24 | True when the profile has no currentPathOfLegendSeasonResult. |
| `p_pol_best_league` | double | 54 | League number of the best Path of Legend season result; null if none. |
| `p_starpoints` | double | 66 | starPoints from the profile; null when the field is absent (a bot signal). |
| `p_fav` | string | 24 | Name of the current favourite card; null if none. |
| `p_top8_lvl` | double | 24 | Mean normalised level (16-level scale) of the player's 8 highest-level cards in the collection. |
| `p_avg_lvl` | double | 24 | Mean normalised level (16-level scale) over all cards in the player's collection. |
| `p_curdeck` | string | 24 | Current deck on the profile: card names sorted and joined by '/'. |
| `p_curdeck_lvl` | double | 24 | Mean normalised level (16-level scale) of the profile's current deck; null if no current deck. |
| `ol_n` | int64 | 0 | Number of entries in the opponent's own battle log (all modes); 0 when the log was not fetched (check log_status; NaN in reference_profiles). |
| `ol_oldest` | double | 73 | Unix seconds of the oldest entry in the opponent's own battle log; null if the log is empty/unfetched. |
| `ol_newest` | double | 73 | Unix seconds of the newest entry in the opponent's own battle log; null if the log is empty/unfetched. |
| `ol_n_main_ladder` | int64 | 0 | Number of main Trophy Road ladder battles (type PvP, gameMode Ladder) in the opponent's own log. |
| `ol_n_types` | int64 | 0 | Number of distinct (battle type, game mode name) combinations in the opponent's own log. |
| `ol_eq_trophy_frac` | double | 73 | Share of the opponent's own main-ladder battles in which their startingTrophies equal their opponent's; null if no main-ladder battles. |
| `ol_n_decks` | int64 | 0 | Number of distinct decks (by card names) the opponent used in main-ladder battles in their own log. |
| `ol_clans` | string | 0 | Clan tags the opponent showed in their own log, sorted and joined by '/'; empty string if none. |

### labels

One row per ladder opponent with the final bot/human label, its method, the fingerprint flag and signal count. Written by pipeline/analyze_bots.py.

63983 rows, 5 columns, 0.5 MB. Download: [`labels.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/labels.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `label` | string | 0 | Opponent bot label: 'bot' (profile fetched and matches the fingerprint FP), 'human' (profile fetched without the fingerprint, or lookup skipped because a clan was shown in the battle), 'unknown' (no profile, no clan shown). |
| `label_method` | string | 0 | How the bot label was obtained: profile_fingerprint (profile fetched), clan_shown_in_battle (no profile, opponent showed a clan in the battle -> human), none (unlabelled). |
| `FP` | bool | 0 | Bot fingerprint: profile fetched AND 'Team Player' achievement 0 AND no YearsPlayed badge AND expLevel exactly the minimum for its King Tower level AND no clan; False when no profile. |
| `score` | int64 | 0 | Number of the 4 fingerprint signals the profile hits (0-4; 4 = FP); 0 when no profile. |

### focal

One row per focal (sampled) ladder player with their profile features and battle-log counts. Written by pipeline/build.py.

3631 rows, 47 columns, 0.4 MB. Download: [`focal.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/focal.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `p_name` | string | 0 | Player name from the profile. |
| `p_exp` | int64 | 0 | Experience (King) level, expLevel, from the profile. |
| `p_kt` | int64 | 0 | King Tower level (kingTowerLevel) from the profile. |
| `p_exppts` | int64 | 0 | expPoints from the profile: XP collected toward the next experience level. |
| `p_totexp` | int64 | 0 | totalExpPoints from the profile (lifetime XP; 0 is a bot signal). |
| `p_trophies` | int64 | 0 | Current Trophy Road trophies from the profile. |
| `p_best` | int64 | 0 | Best (highest ever) trophies, bestTrophies, from the profile. |
| `p_wins` | int64 | 0 | Career wins from the profile. |
| `p_losses` | int64 | 0 | Career losses from the profile. |
| `p_battles` | int64 | 0 | Career battle count (battleCount) from the profile. |
| `p_3c` | int64 | 0 | Career three-crown wins from the profile. |
| `p_ccw` | int64 | 0 | challengeCardsWon from the profile (cards won in challenges). |
| `p_cmw` | int64 | 0 | challengeMaxWins from the profile (best wins in a single challenge run). |
| `p_tbc` | int64 | 0 | tournamentBattleCount from the profile (0 is a bot signal). |
| `p_streak` | int64 | 0 | currentWinLoseStreak from the profile (signed current streak as reported by the API). |
| `p_don` | int64 | 0 | donations from the profile (cards donated in the current clan week). |
| `p_totdon` | int64 | 0 | totalDonations from the profile (lifetime cards donated). |
| `p_wdw` | int64 | 0 | warDayWins from the profile (clan war day wins). |
| `p_ccc` | int64 | 0 | clanCardsCollected from the profile. |
| `p_clan` | string | 17 | Tag of the player's current clan from the profile; null if not in a clan. |
| `p_clan_name` | string | 17 | Name of the player's current clan; null if not in a clan. |
| `p_role` | string | 17 | Role in current clan (member, elder, coLeader, leader); null if not in a clan. |
| `p_years` | double | 34 | Level of the 'YearsPlayed' badge (years); null when the badge is absent (a bot signal). |
| `p_years_progress` | double | 34 | Progress value of the 'YearsPlayed' badge (raw API number, 365-3993 in the data; unit not stated, reads like days played); null without the badge. |
| `p_nbadges` | int64 | 0 | Number of badges on the profile. |
| `p_teamplayer` | int64 | 0 | Value of the 'Team Player' achievement (clan joining); 0 = never joined a clan. |
| `p_practice` | int64 | 0 | Value of the 'Practice with Friends' achievement. |
| `p_tvroyale` | int64 | 0 | Value of the 'TV Royale' achievement. |
| `p_tourn_player` | int64 | 0 | Value of the 'Tournament Player' achievement. |
| `p_ncards` | int64 | 0 | Number of distinct cards in the player's collection. |
| `p_coll` | int64 | 0 | collectionLevel from the profile. |
| `p_legacy` | double | 64 | legacyTrophyRoadHighScore (best score on the old Trophy Road); null when absent (a bot signal). |
| `p_pol_null` | bool | 0 | True when the profile has no currentPathOfLegendSeasonResult. |
| `p_pol_best_league` | double | 33 | League number of the best Path of Legend season result; null if none. |
| `p_starpoints` | int64 | 0 | starPoints from the profile; null when the field is absent (a bot signal). |
| `p_fav` | string | 0 | Name of the current favourite card; null if none. |
| `p_top8_lvl` | double | 0 | Mean normalised level (16-level scale) of the player's 8 highest-level cards in the collection. |
| `p_avg_lvl` | double | 0 | Mean normalised level (16-level scale) over all cards in the player's collection. |
| `p_curdeck` | string | 0 | Current deck on the profile: card names sorted and joined by '/'. |
| `p_curdeck_lvl` | double | 0 | Mean normalised level (16-level scale) of the profile's current deck; null if no current deck. |
| `tag` | string | 0 | Focal player's tag. |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `band` | int64 | 0 | Trophy band. focal table: min(profile trophies at crawl time // 1000, 14). claims_battles and matchup_base: focal's starting trophies (f_start) // 1000, capped at 13. |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `n_log` | int64 | 0 | Number of entries (all modes) in the focal player's fetched battle log. |
| `n_main_ladder` | int64 | 0 | Number of main Trophy Road ladder battles (type PvP, gameMode Ladder) in the focal's log. |
| `n_seasonal_ladder` | int64 | 0 | Number of seasonal ladder battles (type trail, gameMode Ladder) in the focal's log. |

### reference_profiles

One row per reference account (1,000 clearly real players: clan elder donors and PoL top 1000) with profile features, used to measure fingerprint false positives. Written by pipeline/analyze_bots.py.

1000 rows, 48 columns, 0.2 MB. Download: [`reference_profiles.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/reference_profiles.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `p_name` | string | 1 | Player name from the profile. |
| `p_exp` | double | 1 | Experience (King) level, expLevel, from the profile. |
| `p_kt` | double | 1 | King Tower level (kingTowerLevel) from the profile. |
| `p_exppts` | double | 1 | expPoints from the profile: XP collected toward the next experience level. |
| `p_totexp` | double | 1 | totalExpPoints from the profile (lifetime XP; 0 is a bot signal). |
| `p_trophies` | double | 1 | Current Trophy Road trophies from the profile. |
| `p_best` | double | 1 | Best (highest ever) trophies, bestTrophies, from the profile. |
| `p_wins` | double | 1 | Career wins from the profile. |
| `p_losses` | double | 1 | Career losses from the profile. |
| `p_battles` | double | 1 | Career battle count (battleCount) from the profile. |
| `p_3c` | double | 1 | Career three-crown wins from the profile. |
| `p_ccw` | double | 1 | challengeCardsWon from the profile (cards won in challenges). |
| `p_cmw` | double | 1 | challengeMaxWins from the profile (best wins in a single challenge run). |
| `p_tbc` | double | 1 | tournamentBattleCount from the profile (0 is a bot signal). |
| `p_streak` | double | 1 | currentWinLoseStreak from the profile (signed current streak as reported by the API). |
| `p_don` | double | 1 | donations from the profile (cards donated in the current clan week). |
| `p_totdon` | double | 1 | totalDonations from the profile (lifetime cards donated). |
| `p_wdw` | double | 1 | warDayWins from the profile (clan war day wins). |
| `p_ccc` | double | 1 | clanCardsCollected from the profile. |
| `p_clan` | string | 6 | Tag of the player's current clan from the profile; null if not in a clan. |
| `p_clan_name` | string | 6 | Name of the player's current clan; null if not in a clan. |
| `p_role` | string | 6 | Role in current clan (member, elder, coLeader, leader); null if not in a clan. |
| `p_years` | double | 6 | Level of the 'YearsPlayed' badge (years); null when the badge is absent (a bot signal). |
| `p_years_progress` | double | 6 | Progress value of the 'YearsPlayed' badge (raw API number, 365-3993 in the data; unit not stated, reads like days played); null without the badge. |
| `p_nbadges` | int64 | 0 | Number of badges on the profile. |
| `p_teamplayer` | double | 1 | Value of the 'Team Player' achievement (clan joining); 0 = never joined a clan. |
| `p_practice` | double | 1 | Value of the 'Practice with Friends' achievement. |
| `p_tvroyale` | double | 1 | Value of the 'TV Royale' achievement. |
| `p_tourn_player` | double | 1 | Value of the 'Tournament Player' achievement. |
| `p_ncards` | int64 | 0 | Number of distinct cards in the player's collection. |
| `p_coll` | double | 1 | collectionLevel from the profile. |
| `p_legacy` | double | 23 | legacyTrophyRoadHighScore (best score on the old Trophy Road); null when absent (a bot signal). |
| `p_pol_null` | bool | 0 | True when the profile has no currentPathOfLegendSeasonResult. |
| `p_pol_best_league` | double | 2 | League number of the best Path of Legend season result; null if none. |
| `p_starpoints` | double | 1 | starPoints from the profile; null when the field is absent (a bot signal). |
| `p_fav` | string | 1 | Name of the current favourite card; null if none. |
| `p_top8_lvl` | double | 1 | Mean normalised level (16-level scale) of the player's 8 highest-level cards in the collection. |
| `p_avg_lvl` | double | 1 | Mean normalised level (16-level scale) over all cards in the player's collection. |
| `p_curdeck` | string | 0 | Current deck on the profile: card names sorted and joined by '/'. |
| `p_curdeck_lvl` | double | 1 | Mean normalised level (16-level scale) of the profile's current deck; null if no current deck. |
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `source` | string | 0 | Origin of the row. ranked_focal: 'ranked_crawl' (focal of the ranked crawl) or 'ladder_crawl' (ladder-crawl focal with ranked battles). reference_profiles: reference set the account came from ('clan_elder_donor' or 'pol_top1000'). |
| `prof_status` | int64 | 0 | HTTP status of the cached /players profile fetch (200 ok, 404 not found); null when the profile was never fetched. |
| `log_status` | double | 100 | HTTP status of the cached /players/{tag}/battlelog fetch (200 ok); null when the log was never fetched (NaN placeholder in reference_profiles). |
| `o_fetched` | double | 100 | Unix seconds when the opponent's battle log was fetched; null if not fetched (NaN placeholder in reference_profiles). |
| `ol_n` | double | 100 | Number of entries in the opponent's own battle log (all modes); 0 when the log was not fetched (check log_status; NaN in reference_profiles). |
| `ol_oldest` | double | 100 | Unix seconds of the oldest entry in the opponent's own battle log; null if the log is empty/unfetched. |
| `ol_n_main_ladder` | double | 100 | Number of main Trophy Road ladder battles (type PvP, gameMode Ladder) in the opponent's own log. |

### ranked_battles

Hand-off table: ranked_battles_raw rows plus opponent profile/log features, bot labels and ground truth, strength differences and streaks. Written by pipeline/ranked_analyze.py.

51974 rows, 112 columns, 6.4 MB. Download: [`ranked_battles.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/ranked_battles.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `focal` | string | 0 | Tag of the focal (sampled) player whose battle log this row comes from (same as f_tag). |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `battleTime` | string | 0 | Battle time as the API string (UTC, e.g. 20261208T195238.158Z). |
| `t` | double | 0 | battleTime as Unix seconds (UTC). |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `idx` | int64 | 0 | 0-based position of the battle among the focal's battles of the same kind in the fetched log, oldest = 0 (ladder tables: main Trophy Road ladder battles; ranked tables: battles of the same mode). |
| `n_lad_in_log` | int64 | 0 | Number of battles of the same kind in the focal's fetched log (ladder tables: main Trophy Road ladder battles; ranked tables: battles of this row's mode, equal to n_mode_in_log). |
| `n_mode_in_log` | int64 | 0 | Number of battles of this row's mode in the focal's fetched log. |
| `idx_all` | int64 | 0 | 0-based position of the battle in the focal's whole fetched log sorted oldest first (all modes). |
| `n_log` | int64 | 0 | Number of entries (all modes) in the focal player's fetched battle log. |
| `prev_mode_any` | string | 3 | Mode of the battle immediately before this one in the focal's whole log: pol, seasonal, duel, ladder or other; null if first. |
| `arena` | string | 0 | Arena rawName of the battle from the API (e.g. Arena_L13; in ranked modes e.g. Arena_competitive, SeasonalArenas_202612_Arena1). |
| `mode` | string | 0 | Ranked mode: pol (Path of Legend, type pathOfLegend), seasonal (type trail + Ladder) or duel (type competitiveDuel). |
| `type` | string | 0 | API battle type (pathOfLegend, trail, competitiveDuel). |
| `gm_name` | string | 0 | API gameMode.name (e.g. Ranked1v1_NewArena, Ladder, Competitive_Multideck). |
| `gm_id` | int64 | 0 | API gameMode.id (numeric). |
| `league` | int64 | 0 | Battle's leagueNumber: Path of Legend league 1-7 for PoL; seasonal and duel battles also report 1. |
| `deckSelection` | string | 0 | API deckSelection: 'collection' or 'quadDeckPick' (duels). |
| `eventTag` | string | 70 | API eventTag of the event the battle belongs to (seasonal/duel); null for PoL. |
| `card_cap` | double | 30 | Card level cap applied to the *_avg/min/max_lvl columns: 16 for PoL (no-op), null for other modes. |
| `f_start` | double | 63 | Focal player's startingTrophies in the battle (trophies). Ladder battles/claims_battles/matchup_base: Trophy Road trophies (claims_battles fills null with 0; matchup_base fills null from o_start and drops rows still null). Ranked tables: seasonal trophies, PoL league-7 Elo rating or duel steps; null in PoL leagues 1-6. |
| `f_change` | double | 30 | Focal player's trophyChange from the battle (trophies, or rating/steps in ranked modes); null when the API omits it. |
| `f_crowns` | int64 | 0 | Crowns the focal player took in the battle (0-3). |
| `f_kt_now` | int64 | 0 | Focal player's King Tower level from their profile at fetch time (current, not necessarily the level at battle time). |
| `f_exp_now` | int64 | 0 | Focal player's experience level (expLevel) from their profile at fetch time. |
| `f_clan` | string | 12 | Clan tag the focal player showed in the battle; null if none. |
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `o_name` | string | 0 | Opponent's in-game name as shown in the battle. |
| `o_clan` | string | 18 | Clan tag the opponent showed in the battle; null if none (a key bot cue). |
| `o_clan_name` | string | 18 | Name of the clan the opponent showed in the battle; null if none. |
| `o_start` | double | 63 | Opponent's startingTrophies in the battle (same units and null rules as f_start). |
| `o_change` | double | 36 | Opponent's trophyChange from the battle (trophies, or rating/steps in ranked modes). |
| `o_crowns` | int64 | 0 | Crowns the opponent took in the battle (0-3). |
| `o_kthp` | int64 | 0 | Opponent's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `f_kthp` | int64 | 0 | Focal player's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `o_pthp` | int64 | 0 | Sum of the opponent's princess towers' remaining hit points at the end of the battle (destroyed towers contribute 0). |
| `f_pthp` | int64 | 0 | Sum of the focal player's princess towers' remaining hit points at the end of the battle (destroyed towers contribute 0). |
| `o_elixir_leaked` | double | 0 | Elixir the opponent leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_elixir_leaked` | double | 0 | Elixir the focal player leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_global_rank` | double | 99 | Focal player's globalRank as shown in the battle (top PoL leaderboard players only); null otherwise. |
| `o_global_rank` | double | 99 | Opponent's globalRank as shown in the battle (top PoL leaderboard players only); null otherwise. |
| `n_rounds` | int64 | 0 | Number of rounds in the battle (2 or 3 in duels, 0 otherwise). |
| `result` | double | 0 | Battle outcome for the focal player by crowns: 1 = win, 0 = loss, 0.5 = draw. |
| `referrer` | string | 5 | For snowball focal players: tag of the earlier focal player in whose battle they were found; null otherwise. |
| `f_tag` | string | 0 | Focal player's tag (duplicate of focal). |
| `f_avg_lvl` | double | 0 | Mean normalised card level of the focal player's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `f_min_lvl` | int64 | 0 | Lowest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_max_lvl` | int64 | 0 | Highest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the focal player's deck (levels). |
| `f_avg_lvl_raw` | double | 0 | Mean normalised card level of the focal player's deck without any cap. |
| `f_avg_lvl_cap15` | double | 0 | Mean normalised card level of the focal player's deck with each card capped at 15. |
| `f_n_evo` | int64 | 0 | Number of cards in the focal player's deck played as an evolution (evolutionLevel 1). |
| `f_n_hero` | int64 | 0 | Number of cards in the focal player's deck played as a hero (evolutionLevel 2). |
| `f_deck` | string | 0 | The focal player's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `f_cards` | list<card> | 0 | The focal player's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `f_cards_star` | list<int64> | 0 | Star levels of the focal player's cards (0 = none), aligned with f_cards. |
| `f_elixir` | double | 0 | Average elixir cost of the focal player's deck's cards. |
| `f_support` | string | 2 | The focal player's support card(s) (tower troop, e.g. Tower Princess), joined by '/'; null if none (duels). |
| `f_support_lvl` | double | 2 | Normalised level (16-level scale) of the focal player's first support card; null if none. |
| `o_avg_lvl` | double | 0 | Mean normalised card level of the opponent's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `o_min_lvl` | int64 | 0 | Lowest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_max_lvl` | int64 | 0 | Highest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the opponent's deck (levels). |
| `o_avg_lvl_raw` | double | 0 | Mean normalised card level of the opponent's deck without any cap. |
| `o_avg_lvl_cap15` | double | 0 | Mean normalised card level of the opponent's deck with each card capped at 15. |
| `o_n_evo` | int64 | 0 | Number of cards in the opponent's deck played as an evolution (evolutionLevel 1). |
| `o_n_hero` | int64 | 0 | Number of cards in the opponent's deck played as a hero (evolutionLevel 2). |
| `o_deck` | string | 0 | The opponent's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `o_cards` | list<card> | 0 | The opponent's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `o_cards_star` | list<int64> | 0 | Star levels of the opponent's cards (0 = none), aligned with o_cards. |
| `o_elixir` | double | 0 | Average elixir cost of the opponent's deck's cards. |
| `o_support` | string | 2 | The opponent's support card(s) (tower troop, e.g. Tower Princess), joined by '/'; null if none (duels). |
| `o_support_lvl` | double | 2 | Normalised level (16-level scale) of the opponent's first support card; null if none. |
| `recip` | string | 0 | Reciprocity check of the battle against the opponent's own battle log: present, missing_shortlog (log <25 entries lacks it), missing_emptylog, missing_longlog (log spans the battle time but lacks it), indeterminate (log rolled past it), nolog (opponent log not fetched), unfetched, log_<status>; ranked tables add log_before_battle (log fetched <60 s after the battle). |
| `bkey` | string | 0 | Battle identity: battleTime + '/' + the two player tags sorted and joined by '/' (same battle seen from both sides gets one key). |
| `is_referrer_battle` | bool | 0 | True when the opponent is this focal player's referrer (the battle that led the crawl to them); excluded from analyses. |
| `dup` | bool | 0 | True for the second and later copies of a battle (same bkey) seen from another focal player's perspective; keep ~dup for unique battles (ranked tables keep ranked-crawl focal players' copies first). |
| `o_pol_league_now` | double | 60 | Opponent's current Path of Legend league (profile currentPathOfLegendSeasonResult.leagueNumber); null if none. |
| `o_pol_rating_now` | double | 60 | Opponent's current Path of Legend rating (currentPathOfLegendSeasonResult.trophies; 0 below the rated league in the data). |
| `o_pol_best_league` | double | 60 | Opponent's best Path of Legend league (bestPathOfLegendSeasonResult.leagueNumber); null if none. |
| `ol_hours_cov` | int64 | 0 | Number of distinct UTC hours of day (0-24) with at least one battle in the opponent's own log. |
| `ol_per_h` | double | 76 | Battles per hour in the opponent's own log (entries / ol_span_h); null if span is 0 or log empty. |
| `ol_wr` | double | 76 | Opponent's win rate in their own log (crowns won > lost, all modes; draws count as non-wins); null if empty. |
| `ol_span_h` | double | 76 | Hours between the oldest and newest entries of the opponent's own log; null if empty. |
| `a_log100` | bool | 0 | Opponent's own log has >= 100 entries (False if the opponent's log was not fetched). |
| `a_247` | bool | 0 | Persistent-log bot flag: opponent's own log has > 60 entries, >= 99% of them one ranked mode (seasonal or PoL) and never shows a clan (False if the opponent's log was not fetched). |
| `a_pace` | bool | 0 | Opponent's own log has >= 100 entries spanning >= 12 h at >= 3 battles per hour (False if the opponent's log was not fetched). |
| `a_one_mode` | bool | 0 | Opponent's own log has >= 20 entries, >= 99% seasonal or >= 99% PoL (False if the opponent's log was not fetched). |
| `a_low_wr` | bool | 0 | Opponent's own log has >= 20 entries and a win rate (ol_wr) below 35% (False if the opponent's log was not fetched). |
| `a_no_own_clan` | bool | 0 | Opponent's own log is non-empty and never shows them in a clan (False if the opponent's log was not fetched). |
| `o_bot` | double | 3 | Opponent bot label: 1 = profile matches the fingerprint, 0 = profile without fingerprint or (no profile and clan shown in battle), null = unlabelled. |
| `label_method` | string | 0 | How the bot label was obtained: profile_fingerprint (profile fetched), clan_shown_in_battle (no profile, opponent showed a clan in the battle -> human), none (unlabelled). |
| `o_kt_now` | double | 60 | Opponent's King Tower level from their current profile (p_kt); null without profile. |
| `o_wl` | double | 60 | Opponent's career win rate from the profile: wins / (wins + losses); null without profile. |
| `age_h` | double | 76 | Hours from the battle to the fetch of the opponent's battle log (o_fetched - t); null if not fetched. |
| `span_h` | double | 76 | Hours from the oldest entry of the opponent's own log to its fetch (o_fetched - ol_oldest); null if not fetched/empty. |
| `truth_recip_only` | string | 87 | Reciprocity-only ground truth: 'bot' if missing from a short (<25) or empty opponent log, 'human' if present and the log reaches back > 24 h, else null. |
| `truth` | string | 83 | Extended ground truth: 'bot' (missing from a short/empty log), 'bot_247' (a_247 opponent), 'human' (present, log reaches back > 24 h, <= 60 entries, not a_247), 'present_transient' (present but log spans <= 24 h), null otherwise. |
| `stratum` | string | 0 | Analysis stratum: 'pol_L<league>' for Path of Legend, else the mode ('seasonal', 'duel'). |
| `kt_diff` | double | 60 | Opponent minus focal King Tower level, both from current profiles (levels). |
| `lvl_diff` | double | 0 | o_avg_lvl - f_avg_lvl: opponent minus focal mean deck level after the mode's cap (levels). |
| `lvl_diff_raw` | double | 0 | o_avg_lvl_raw - f_avg_lvl_raw: uncapped deck level difference (levels). |
| `lvl_diff_cap15` | double | 0 | o_avg_lvl_cap15 - f_avg_lvl_cap15: deck level difference with cards capped at 15 (levels). |
| `rating_diff` | double | 64 | o_start - f_start, only for seasonal and PoL league-7 battles with both values (trophies/rating); null otherwise. |
| `elo_E` | double | 64 | Elo expected score of the focal player: 1 / (1 + 10^(rating_diff/400)); null when rating_diff is null. |
| `streak_sign` | string | 5 | Result that forms that run: 'W' wins, 'L' losses, 'D' previous battle was a draw; null for the first battle in the sequence. |
| `streak_len` | double | 5 | Length of the run of identical results right before this battle in the focal's log. claims_battles/matchup_base: main-ladder sequence, capped at 7, 0 if the previous battle was a draw, null for the first battle or when the run reaches the start of the log at < 7 (censored). ranked_battles: per mode, uncapped, 1 for a draw, null only for the first in-mode battle (censoring in streak_censored). |
| `streak_censored` | bool | 0 | True when the streak run reaches the focal's first in-mode battle in the log (true length unknown), including the first battle itself. |
| `prev_result` | double | 5 | Focal's result in the previous battle of the same mode (1/0/0.5); null for the first. |
| `prev_bot` | double | 8 | Whether the previous battle's opponent (in the focal's chronological sequence; ladder: full ladder log before dedup; ranked: same mode) was a bot (1/0; ranked uses o_bot, so can be null); null for the first battle. |
| `streak_cat` | string | 5 | Streak category before the battle: W1, W2, W3-4, W5+, L1, L2, L3-4, L5+; null for draws or the first battle. |
| `streak_signed` | double | 5 | +streak_len for a win run, -streak_len for a loss run, capped at 6 in magnitude; 0 after a draw; null for the first battle. |

### ranked_battles_raw

One row per (focal player, ranked battle: Path of Legend, seasonal ladder or competitive duel), with ladder battles' columns plus mode/deck extras. Written by pipeline/ranked_build.py.

51974 rows, 77 columns, 5.6 MB. Download: [`ranked_battles_raw.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/ranked_battles_raw.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `focal` | string | 0 | Tag of the focal (sampled) player whose battle log this row comes from (same as f_tag). |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `battleTime` | string | 0 | Battle time as the API string (UTC, e.g. 20261208T195238.158Z). |
| `t` | double | 0 | battleTime as Unix seconds (UTC). |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `idx` | int64 | 0 | 0-based position of the battle among the focal's battles of the same kind in the fetched log, oldest = 0 (ladder tables: main Trophy Road ladder battles; ranked tables: battles of the same mode). |
| `n_lad_in_log` | int64 | 0 | Number of battles of the same kind in the focal's fetched log (ladder tables: main Trophy Road ladder battles; ranked tables: battles of this row's mode, equal to n_mode_in_log). |
| `n_mode_in_log` | int64 | 0 | Number of battles of this row's mode in the focal's fetched log. |
| `idx_all` | int64 | 0 | 0-based position of the battle in the focal's whole fetched log sorted oldest first (all modes). |
| `n_log` | int64 | 0 | Number of entries (all modes) in the focal player's fetched battle log. |
| `prev_mode_any` | string | 3 | Mode of the battle immediately before this one in the focal's whole log: pol, seasonal, duel, ladder or other; null if first. |
| `arena` | string | 0 | Arena rawName of the battle from the API (e.g. Arena_L13; in ranked modes e.g. Arena_competitive, SeasonalArenas_202612_Arena1). |
| `mode` | string | 0 | Ranked mode: pol (Path of Legend, type pathOfLegend), seasonal (type trail + Ladder) or duel (type competitiveDuel). |
| `type` | string | 0 | API battle type (pathOfLegend, trail, competitiveDuel). |
| `gm_name` | string | 0 | API gameMode.name (e.g. Ranked1v1_NewArena, Ladder, Competitive_Multideck). |
| `gm_id` | int64 | 0 | API gameMode.id (numeric). |
| `league` | int64 | 0 | Battle's leagueNumber: Path of Legend league 1-7 for PoL; seasonal and duel battles also report 1. |
| `deckSelection` | string | 0 | API deckSelection: 'collection' or 'quadDeckPick' (duels). |
| `eventTag` | string | 70 | API eventTag of the event the battle belongs to (seasonal/duel); null for PoL. |
| `card_cap` | double | 30 | Card level cap applied to the *_avg/min/max_lvl columns: 16 for PoL (no-op), null for other modes. |
| `f_start` | double | 63 | Focal player's startingTrophies in the battle (trophies). Ladder battles/claims_battles/matchup_base: Trophy Road trophies (claims_battles fills null with 0; matchup_base fills null from o_start and drops rows still null). Ranked tables: seasonal trophies, PoL league-7 Elo rating or duel steps; null in PoL leagues 1-6. |
| `f_change` | double | 30 | Focal player's trophyChange from the battle (trophies, or rating/steps in ranked modes); null when the API omits it. |
| `f_crowns` | int64 | 0 | Crowns the focal player took in the battle (0-3). |
| `f_kt_now` | int64 | 0 | Focal player's King Tower level from their profile at fetch time (current, not necessarily the level at battle time). |
| `f_exp_now` | int64 | 0 | Focal player's experience level (expLevel) from their profile at fetch time. |
| `f_clan` | string | 12 | Clan tag the focal player showed in the battle; null if none. |
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `o_name` | string | 0 | Opponent's in-game name as shown in the battle. |
| `o_clan` | string | 18 | Clan tag the opponent showed in the battle; null if none (a key bot cue). |
| `o_clan_name` | string | 18 | Name of the clan the opponent showed in the battle; null if none. |
| `o_start` | double | 63 | Opponent's startingTrophies in the battle (same units and null rules as f_start). |
| `o_change` | double | 36 | Opponent's trophyChange from the battle (trophies, or rating/steps in ranked modes). |
| `o_crowns` | int64 | 0 | Crowns the opponent took in the battle (0-3). |
| `o_kthp` | int64 | 0 | Opponent's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `f_kthp` | int64 | 0 | Focal player's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `o_pthp` | int64 | 0 | Sum of the opponent's princess towers' remaining hit points at the end of the battle (destroyed towers contribute 0). |
| `f_pthp` | int64 | 0 | Sum of the focal player's princess towers' remaining hit points at the end of the battle (destroyed towers contribute 0). |
| `o_elixir_leaked` | double | 0 | Elixir the opponent leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_elixir_leaked` | double | 0 | Elixir the focal player leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_global_rank` | double | 99 | Focal player's globalRank as shown in the battle (top PoL leaderboard players only); null otherwise. |
| `o_global_rank` | double | 99 | Opponent's globalRank as shown in the battle (top PoL leaderboard players only); null otherwise. |
| `n_rounds` | int64 | 0 | Number of rounds in the battle (2 or 3 in duels, 0 otherwise). |
| `result` | double | 0 | Battle outcome for the focal player by crowns: 1 = win, 0 = loss, 0.5 = draw. |
| `referrer` | string | 5 | For snowball focal players: tag of the earlier focal player in whose battle they were found; null otherwise. |
| `f_tag` | string | 0 | Focal player's tag (duplicate of focal). |
| `f_avg_lvl` | double | 0 | Mean normalised card level of the focal player's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `f_min_lvl` | int64 | 0 | Lowest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_max_lvl` | int64 | 0 | Highest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the focal player's deck (levels). |
| `f_avg_lvl_raw` | double | 0 | Mean normalised card level of the focal player's deck without any cap. |
| `f_avg_lvl_cap15` | double | 0 | Mean normalised card level of the focal player's deck with each card capped at 15. |
| `f_n_evo` | int64 | 0 | Number of cards in the focal player's deck played as an evolution (evolutionLevel 1). |
| `f_n_hero` | int64 | 0 | Number of cards in the focal player's deck played as a hero (evolutionLevel 2). |
| `f_deck` | string | 0 | The focal player's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `f_cards` | list<card> | 0 | The focal player's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `f_cards_star` | list<int64> | 0 | Star levels of the focal player's cards (0 = none), aligned with f_cards. |
| `f_elixir` | double | 0 | Average elixir cost of the focal player's deck's cards. |
| `f_support` | string | 2 | The focal player's support card(s) (tower troop, e.g. Tower Princess), joined by '/'; null if none (duels). |
| `f_support_lvl` | double | 2 | Normalised level (16-level scale) of the focal player's first support card; null if none. |
| `o_avg_lvl` | double | 0 | Mean normalised card level of the opponent's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `o_min_lvl` | int64 | 0 | Lowest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_max_lvl` | int64 | 0 | Highest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the opponent's deck (levels). |
| `o_avg_lvl_raw` | double | 0 | Mean normalised card level of the opponent's deck without any cap. |
| `o_avg_lvl_cap15` | double | 0 | Mean normalised card level of the opponent's deck with each card capped at 15. |
| `o_n_evo` | int64 | 0 | Number of cards in the opponent's deck played as an evolution (evolutionLevel 1). |
| `o_n_hero` | int64 | 0 | Number of cards in the opponent's deck played as a hero (evolutionLevel 2). |
| `o_deck` | string | 0 | The opponent's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `o_cards` | list<card> | 0 | The opponent's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `o_cards_star` | list<int64> | 0 | Star levels of the opponent's cards (0 = none), aligned with o_cards. |
| `o_elixir` | double | 0 | Average elixir cost of the opponent's deck's cards. |
| `o_support` | string | 2 | The opponent's support card(s) (tower troop, e.g. Tower Princess), joined by '/'; null if none (duels). |
| `o_support_lvl` | double | 2 | Normalised level (16-level scale) of the opponent's first support card; null if none. |
| `recip` | string | 0 | Reciprocity check of the battle against the opponent's own battle log: present, missing_shortlog (log <25 entries lacks it), missing_emptylog, missing_longlog (log spans the battle time but lacks it), indeterminate (log rolled past it), nolog (opponent log not fetched), unfetched, log_<status>; ranked tables add log_before_battle (log fetched <60 s after the battle). |
| `bkey` | string | 0 | Battle identity: battleTime + '/' + the two player tags sorted and joined by '/' (same battle seen from both sides gets one key). |
| `is_referrer_battle` | bool | 0 | True when the opponent is this focal player's referrer (the battle that led the crawl to them); excluded from analyses. |
| `dup` | bool | 0 | True for the second and later copies of a battle (same bkey) seen from another focal player's perspective; keep ~dup for unique battles (ranked tables keep ranked-crawl focal players' copies first). |

### ranked_opps

One row per opponent met in a ranked battle, with profile features and activity features of their own battle log. Written by pipeline/ranked_build.py.

45322 rows, 68 columns, 3.4 MB. Download: [`ranked_opps.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/ranked_opps.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `prof_status` | double | 62 | HTTP status of the cached /players profile fetch (200 ok, 404 not found); null when the profile was never fetched. |
| `log_status` | double | 77 | HTTP status of the cached /players/{tag}/battlelog fetch (200 ok); null when the log was never fetched (NaN placeholder in reference_profiles). |
| `o_fetched` | double | 77 | Unix seconds when the opponent's battle log was fetched; null if not fetched (NaN placeholder in reference_profiles). |
| `p_fetched` | double | 62 | Unix seconds when the opponent's profile was fetched; null if not fetched. |
| `crawl_rec` | bool | 0 | True if the opponent has a record in the ranked crawl's opp table (ranked_crawl.sqlite). |
| `log_key` | string | 0 | Cache key (API path) used for the opponent's battle log, e.g. /players/%23TAG/battlelog. |
| `ol_n` | int64 | 0 | Number of entries in the opponent's own battle log (all modes); 0 when the log was not fetched (check log_status; NaN in reference_profiles). |
| `ol_oldest` | double | 77 | Unix seconds of the oldest entry in the opponent's own battle log; null if the log is empty/unfetched. |
| `ol_newest` | double | 77 | Unix seconds of the newest entry in the opponent's own battle log; null if the log is empty/unfetched. |
| `ol_n_main_ladder` | int64 | 0 | Number of main Trophy Road ladder battles (type PvP, gameMode Ladder) in the opponent's own log. |
| `ol_n_pol` | int64 | 0 | Number of Path of Legend battles in the opponent's own log. |
| `ol_n_seasonal` | int64 | 0 | Number of seasonal ladder battles in the opponent's own log. |
| `ol_n_types` | int64 | 0 | Number of distinct (battle type, game mode name) combinations in the opponent's own log. |
| `ol_span_h` | double | 77 | Hours between the oldest and newest entries of the opponent's own log; null if empty. |
| `ol_max_gap_h` | double | 77 | Longest gap between consecutive battles in the opponent's own log (hours); null with < 2 entries. |
| `ol_med_gap_min` | double | 77 | Median gap between consecutive battles in the opponent's own log (minutes); null with < 2 entries. |
| `ol_hours_cov` | int64 | 0 | Number of distinct UTC hours of day (0-24) with at least one battle in the opponent's own log. |
| `ol_per_h` | double | 77 | Battles per hour in the opponent's own log (entries / ol_span_h); null if span is 0 or log empty. |
| `ol_share_seasonal` | double | 77 | Share of the opponent's own log entries that are seasonal ladder battles; null if empty. |
| `ol_share_pol` | double | 77 | Share of the opponent's own log entries that are Path of Legend battles; null if empty. |
| `ol_wr` | double | 77 | Opponent's win rate in their own log (crowns won > lost, all modes; draws count as non-wins); null if empty. |
| `ol_own_clan_share` | double | 77 | Share of the opponent's own log entries in which they showed a clan; null if empty. |
| `ol_distinct_opp_share` | double | 77 | Distinct opponent tags / entries in the opponent's own log; null if empty. |
| `ol_clans` | string | 0 | Clan tags the opponent showed in their own log, sorted and joined by '/'; empty string if none. |
| `p_name` | string | 62 | Player name from the profile. |
| `p_exp` | double | 62 | Experience (King) level, expLevel, from the profile. |
| `p_kt` | double | 62 | King Tower level (kingTowerLevel) from the profile. |
| `p_exppts` | double | 62 | expPoints from the profile: XP collected toward the next experience level. |
| `p_totexp` | double | 62 | totalExpPoints from the profile (lifetime XP; 0 is a bot signal). |
| `p_trophies` | double | 62 | Current Trophy Road trophies from the profile. |
| `p_best` | double | 62 | Best (highest ever) trophies, bestTrophies, from the profile. |
| `p_wins` | double | 62 | Career wins from the profile. |
| `p_losses` | double | 62 | Career losses from the profile. |
| `p_battles` | double | 62 | Career battle count (battleCount) from the profile. |
| `p_3c` | double | 62 | Career three-crown wins from the profile. |
| `p_ccw` | double | 62 | challengeCardsWon from the profile (cards won in challenges). |
| `p_cmw` | double | 62 | challengeMaxWins from the profile (best wins in a single challenge run). |
| `p_tbc` | double | 62 | tournamentBattleCount from the profile (0 is a bot signal). |
| `p_streak` | double | 62 | currentWinLoseStreak from the profile (signed current streak as reported by the API). |
| `p_don` | double | 62 | donations from the profile (cards donated in the current clan week). |
| `p_totdon` | double | 62 | totalDonations from the profile (lifetime cards donated). |
| `p_wdw` | double | 62 | warDayWins from the profile (clan war day wins). |
| `p_ccc` | double | 62 | clanCardsCollected from the profile. |
| `p_clan` | string | 77 | Tag of the player's current clan from the profile; null if not in a clan. |
| `p_clan_name` | string | 77 | Name of the player's current clan; null if not in a clan. |
| `p_role` | string | 77 | Role in current clan (member, elder, coLeader, leader); null if not in a clan. |
| `p_years` | double | 66 | Level of the 'YearsPlayed' badge (years); null when the badge is absent (a bot signal). |
| `p_years_progress` | double | 66 | Progress value of the 'YearsPlayed' badge (raw API number, 365-3993 in the data; unit not stated, reads like days played); null without the badge. |
| `p_nbadges` | double | 62 | Number of badges on the profile. |
| `p_teamplayer` | double | 62 | Value of the 'Team Player' achievement (clan joining); 0 = never joined a clan. |
| `p_practice` | double | 62 | Value of the 'Practice with Friends' achievement. |
| `p_tvroyale` | double | 62 | Value of the 'TV Royale' achievement. |
| `p_tourn_player` | double | 62 | Value of the 'Tournament Player' achievement. |
| `p_ncards` | double | 62 | Number of distinct cards in the player's collection. |
| `p_coll` | double | 62 | collectionLevel from the profile. |
| `p_legacy` | double | 71 | legacyTrophyRoadHighScore (best score on the old Trophy Road); null when absent (a bot signal). |
| `p_pol_null` | bool | 62 | True when the profile has no currentPathOfLegendSeasonResult. |
| `p_pol_best_league` | double | 62 | League number of the best Path of Legend season result; null if none. |
| `p_starpoints` | double | 66 | starPoints from the profile; null when the field is absent (a bot signal). |
| `p_fav` | string | 62 | Name of the current favourite card; null if none. |
| `p_top8_lvl` | double | 62 | Mean normalised level (16-level scale) of the player's 8 highest-level cards in the collection. |
| `p_avg_lvl` | double | 62 | Mean normalised level (16-level scale) over all cards in the player's collection. |
| `p_curdeck` | string | 62 | Current deck on the profile: card names sorted and joined by '/'. |
| `p_curdeck_lvl` | double | 62 | Mean normalised level (16-level scale) of the profile's current deck; null if no current deck. |
| `o_pol_league_now` | double | 62 | Opponent's current Path of Legend league (profile currentPathOfLegendSeasonResult.leagueNumber); null if none. |
| `o_pol_rating_now` | double | 62 | Opponent's current Path of Legend rating (currentPathOfLegendSeasonResult.trophies; 0 below the rated league in the data). |
| `o_pol_best_league` | double | 62 | Opponent's best Path of Legend league (bestPathOfLegendSeasonResult.leagueNumber); null if none. |

### ranked_focal

One row per focal player of the ranked analysis (ranked crawl, or ladder-crawl players with ranked battles) with profile and Path of Legend features. Written by pipeline/ranked_build.py.

2282 rows, 56 columns, 0.3 MB. Download: [`ranked_focal.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/ranked_focal.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `p_name` | string | 0 | Player name from the profile. |
| `p_exp` | int64 | 0 | Experience (King) level, expLevel, from the profile. |
| `p_kt` | int64 | 0 | King Tower level (kingTowerLevel) from the profile. |
| `p_exppts` | int64 | 0 | expPoints from the profile: XP collected toward the next experience level. |
| `p_totexp` | int64 | 0 | totalExpPoints from the profile (lifetime XP; 0 is a bot signal). |
| `p_trophies` | int64 | 0 | Current Trophy Road trophies from the profile. |
| `p_best` | int64 | 0 | Best (highest ever) trophies, bestTrophies, from the profile. |
| `p_wins` | int64 | 0 | Career wins from the profile. |
| `p_losses` | int64 | 0 | Career losses from the profile. |
| `p_battles` | int64 | 0 | Career battle count (battleCount) from the profile. |
| `p_3c` | int64 | 0 | Career three-crown wins from the profile. |
| `p_ccw` | int64 | 0 | challengeCardsWon from the profile (cards won in challenges). |
| `p_cmw` | int64 | 0 | challengeMaxWins from the profile (best wins in a single challenge run). |
| `p_tbc` | int64 | 0 | tournamentBattleCount from the profile (0 is a bot signal). |
| `p_streak` | int64 | 0 | currentWinLoseStreak from the profile (signed current streak as reported by the API). |
| `p_don` | int64 | 0 | donations from the profile (cards donated in the current clan week). |
| `p_totdon` | int64 | 0 | totalDonations from the profile (lifetime cards donated). |
| `p_wdw` | int64 | 0 | warDayWins from the profile (clan war day wins). |
| `p_ccc` | int64 | 0 | clanCardsCollected from the profile. |
| `p_clan` | string | 10 | Tag of the player's current clan from the profile; null if not in a clan. |
| `p_clan_name` | string | 10 | Name of the player's current clan; null if not in a clan. |
| `p_role` | string | 10 | Role in current clan (member, elder, coLeader, leader); null if not in a clan. |
| `p_years` | double | 2 | Level of the 'YearsPlayed' badge (years); null when the badge is absent (a bot signal). |
| `p_years_progress` | double | 2 | Progress value of the 'YearsPlayed' badge (raw API number, 365-3993 in the data; unit not stated, reads like days played); null without the badge. |
| `p_nbadges` | int64 | 0 | Number of badges on the profile. |
| `p_teamplayer` | int64 | 0 | Value of the 'Team Player' achievement (clan joining); 0 = never joined a clan. |
| `p_practice` | int64 | 0 | Value of the 'Practice with Friends' achievement. |
| `p_tvroyale` | int64 | 0 | Value of the 'TV Royale' achievement. |
| `p_tourn_player` | int64 | 0 | Value of the 'Tournament Player' achievement. |
| `p_ncards` | int64 | 0 | Number of distinct cards in the player's collection. |
| `p_coll` | int64 | 0 | collectionLevel from the profile. |
| `p_legacy` | double | 15 | legacyTrophyRoadHighScore (best score on the old Trophy Road); null when absent (a bot signal). |
| `p_pol_null` | bool | 0 | True when the profile has no currentPathOfLegendSeasonResult. |
| `p_pol_best_league` | int64 | 0 | League number of the best Path of Legend season result; null if none. |
| `p_starpoints` | int64 | 0 | starPoints from the profile; null when the field is absent (a bot signal). |
| `p_fav` | string | 0 | Name of the current favourite card; null if none. |
| `p_top8_lvl` | double | 0 | Mean normalised level (16-level scale) of the player's 8 highest-level cards in the collection. |
| `p_avg_lvl` | double | 0 | Mean normalised level (16-level scale) over all cards in the player's collection. |
| `p_curdeck` | string | 0 | Current deck on the profile: card names sorted and joined by '/'. |
| `p_curdeck_lvl` | double | 0 | Mean normalised level (16-level scale) of the profile's current deck; null if no current deck. |
| `tag` | string | 0 | Focal player's tag. |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `detail` | string | 0 | Crawl detail string for how the focal was found, e.g. 'from=#TAG mode=pol league=1', 'clan=#TAG scoreband=11', 'global rank=480 elo=1801'. |
| `source` | string | 0 | Origin of the row. ranked_focal: 'ranked_crawl' (focal of the ranked crawl) or 'ladder_crawl' (ladder-crawl focal with ranked battles). reference_profiles: reference set the account came from ('clan_elder_donor' or 'pol_top1000'). |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `n_log` | int64 | 0 | Number of entries (all modes) in the focal player's fetched battle log. |
| `n_pol` | int64 | 0 | Number of Path of Legend battles in the focal's log. |
| `n_seasonal` | int64 | 0 | Number of seasonal ladder battles in the focal's log. |
| `n_duel` | int64 | 0 | Number of competitive duel battles in the focal's log. |
| `pol_league_now` | int64 | 0 | Focal's current Path of Legend league number; null if none. |
| `pol_rating_now` | int64 | 0 | Focal's current Path of Legend rating (currentPathOfLegendSeasonResult.trophies); null if none. |
| `pol_rank_now` | double | 95 | Focal's current Path of Legend leaderboard rank; null if unranked. |
| `pol_best_league` | int64 | 0 | League number of the focal's best Path of Legend season; null if none. |
| `pol_best_rating` | int64 | 0 | Rating (trophies) of the focal's best Path of Legend season; null if none. |
| `pol_last_league` | int64 | 0 | League number of the focal's last Path of Legend season; null if none. |
| `pol_last_rating` | int64 | 0 | Rating (trophies) of the focal's last Path of Legend season; null if none. |

### matchup_base

claims-filtered ladder battles without draws, with archetypes, time blocks, streak and expert counter-rule features for the matchup model. Written by prep() in pipeline/matchup_common.py (run from matchup_model.py).

67014 rows, 75 columns, 7.6 MB. Download: [`matchup_base.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/matchup_base.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `focal` | string | 0 | Tag of the focal (sampled) player whose battle log this row comes from (same as f_tag). |
| `entry` | string | 0 | How the focal player entered the sample: ladder tables 'clan_member' (member of a sampled clan) or 'snowball' (opponent of an earlier focal player that did not look like a bot); ranked tables add 'pol_lb' (Path of Legend leaderboard, global or country) and 'ladder_crawl:<entry>' (a ladder-crawl focal player whose log held ranked battles), and their 'clan_member' are ladder-crawl clan members with >= 8000 trophies. |
| `battleTime` | string | 0 | Battle time as the API string (UTC, e.g. 20261208T195238.158Z). |
| `t` | double | 0 | battleTime as Unix seconds (UTC). |
| `log_fetched` | double | 0 | Unix seconds when the focal player's battle log was fetched. |
| `idx` | int64 | 0 | 0-based position of the battle among the focal's battles of the same kind in the fetched log, oldest = 0 (ladder tables: main Trophy Road ladder battles; ranked tables: battles of the same mode). |
| `n_lad_in_log` | int64 | 0 | Number of battles of the same kind in the focal's fetched log (ladder tables: main Trophy Road ladder battles; ranked tables: battles of this row's mode, equal to n_mode_in_log). |
| `arena` | string | 0 | Arena rawName of the battle from the API (e.g. Arena_L13; in ranked modes e.g. Arena_competitive, SeasonalArenas_202612_Arena1). |
| `f_start` | double | 0 | Focal player's startingTrophies in the battle (trophies). Ladder battles/claims_battles/matchup_base: Trophy Road trophies (claims_battles fills null with 0; matchup_base fills null from o_start and drops rows still null). Ranked tables: seasonal trophies, PoL league-7 Elo rating or duel steps; null in PoL leagues 1-6. |
| `f_change` | double | 2 | Focal player's trophyChange from the battle (trophies, or rating/steps in ranked modes); null when the API omits it. |
| `f_crowns` | int64 | 0 | Crowns the focal player took in the battle (0-3). |
| `f_kt_now` | int64 | 0 | Focal player's King Tower level from their profile at fetch time (current, not necessarily the level at battle time). |
| `f_exp_now` | int64 | 0 | Focal player's experience level (expLevel) from their profile at fetch time. |
| `f_clan` | string | 25 | Clan tag the focal player showed in the battle; null if none. |
| `o_tag` | string | 0 | Opponent's player tag (in opps/ranked_opps/labels/reference_profiles: the account's own tag). |
| `o_name` | string | 0 | Opponent's in-game name as shown in the battle. |
| `o_clan` | string | 66 | Clan tag the opponent showed in the battle; null if none (a key bot cue). |
| `o_clan_name` | string | 66 | Name of the clan the opponent showed in the battle; null if none. |
| `o_start` | double | 0 | Opponent's startingTrophies in the battle (same units and null rules as f_start). |
| `o_change` | double | 4 | Opponent's trophyChange from the battle (trophies, or rating/steps in ranked modes). |
| `o_crowns` | int64 | 0 | Crowns the opponent took in the battle (0-3). |
| `o_kthp` | int64 | 0 | Opponent's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `f_kthp` | int64 | 0 | Focal player's King Tower hit points remaining at the end of the battle (0 if destroyed; full HP depends on King Tower level). |
| `o_elixir_leaked` | double | 0 | Elixir the opponent leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `f_elixir_leaked` | double | 0 | Elixir the focal player leaked (wasted at full bar) during the battle, from the API's elixirLeaked. |
| `result` | double | 0 | Battle outcome for the focal player by crowns: 1 = win, 0 = loss, 0.5 = draw. |
| `referrer` | string | 49 | For snowball focal players: tag of the earlier focal player in whose battle they were found; null otherwise. |
| `f_tag` | string | 0 | Focal player's tag (duplicate of focal). |
| `f_avg_lvl` | double | 0 | Mean normalised card level of the focal player's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `f_min_lvl` | int64 | 0 | Lowest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_max_lvl` | int64 | 0 | Highest normalised card level in the focal player's deck (16-level scale; ranked: after card cap). |
| `f_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the focal player's deck (levels). |
| `f_n_evo` | int64 | 0 | Number of cards in the focal player's deck played as an evolution (evolutionLevel 1). |
| `f_n_hero` | int64 | 0 | Number of cards in the focal player's deck played as a hero (evolutionLevel 2). |
| `f_deck` | string | 0 | The focal player's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `f_cards` | list<card> | 0 | The focal player's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `f_elixir` | double | 0 | Average elixir cost of the focal player's deck's cards. |
| `o_avg_lvl` | double | 0 | Mean normalised card level of the opponent's 8-card deck (16-level scale; in ranked tables after the mode's card cap, PoL cap 16 = no-op). |
| `o_min_lvl` | int64 | 0 | Lowest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_max_lvl` | int64 | 0 | Highest normalised card level in the opponent's deck (16-level scale; ranked: after card cap). |
| `o_lvl_spread` | int64 | 0 | Highest minus lowest normalised card level in the opponent's deck (levels). |
| `o_n_evo` | int64 | 0 | Number of cards in the opponent's deck played as an evolution (evolutionLevel 1). |
| `o_n_hero` | int64 | 0 | Number of cards in the opponent's deck played as a hero (evolutionLevel 2). |
| `o_deck` | string | 0 | The opponent's 8 card names, sorted alphabetically and joined by '/' (deck identity, ignores evo/level). |
| `o_cards` | list<card> | 0 | The opponent's deck as a list of (card name, evolution level 0/1/2, normalised card level) tuples, in API order; Parquet list<struct<name, evo, level>>; levels uncapped. |
| `o_elixir` | double | 0 | Average elixir cost of the opponent's deck's cards. |
| `recip` | string | 0 | Reciprocity check of the battle against the opponent's own battle log: present, missing_shortlog (log <25 entries lacks it), missing_emptylog, missing_longlog (log spans the battle time but lacks it), indeterminate (log rolled past it), nolog (opponent log not fetched), unfetched, log_<status>; ranked tables add log_before_battle (log fetched <60 s after the battle). |
| `bkey` | string | 0 | Battle identity: battleTime + '/' + the two player tags sorted and joined by '/' (same battle seen from both sides gets one key). |
| `is_referrer_battle` | bool | 0 | True when the opponent is this focal player's referrer (the battle that led the crawl to them); excluded from analyses. |
| `dup` | bool | 0 | True for the second and later copies of a battle (same bkey) seen from another focal player's perspective; keep ~dup for unique battles (ranked tables keep ranked-crawl focal players' copies first). |
| `label` | string | 0 | Opponent bot label: 'bot' (profile fetched and matches the fingerprint FP), 'human' (profile fetched without the fingerprint, or lookup skipped because a clan was shown in the battle), 'unknown' (no profile, no clan shown). |
| `bot` | double | 0 | 1.0 if the opponent's label is 'bot', else 0.0. |
| `band` | int64 | 0 | Trophy band. focal table: min(profile trophies at crawl time // 1000, 14). claims_battles and matchup_base: focal's starting trophies (f_start) // 1000, capped at 13. |
| `streak_len` | double | 16 | Length of the run of identical results right before this battle in the focal's log. claims_battles/matchup_base: main-ladder sequence, capped at 7, 0 if the previous battle was a draw, null for the first battle or when the run reaches the start of the log at < 7 (censored). ranked_battles: per mode, uncapped, 1 for a draw, null only for the first in-mode battle (censoring in streak_censored). |
| `streak_sign` | string | 5 | Result that forms that run: 'W' wins, 'L' losses, 'D' previous battle was a draw; null for the first battle in the sequence. |
| `prev_bot` | double | 5 | Whether the previous battle's opponent (in the focal's chronological sequence; ladder: full ladder log before dedup; ranked: same mode) was a bot (1/0; ranked uses o_bot, so can be null); null for the first battle. |
| `win` | int64 | 0 | 1 if the focal player won, 0 if lost (draws excluded from this table). |
| `f_names` | list<string> | 0 | List of the focal deck's 8 card names (from f_cards). |
| `o_names` | list<string> | 0 | List of the opponent deck's 8 card names (from o_cards). |
| `fa_raw` | string | 0 | Focal deck archetype from the rule list in matchup_arch.py (first matching rule on card names and average elixir). |
| `oa_raw` | string | 0 | Opponent deck archetype from the same rule list. |
| `fa` | string | 0 | fa_raw, with archetypes seen in fewer than 300 decks (both sides combined) merged into 'Other'. |
| `oa` | string | 0 | oa_raw, with archetypes seen in fewer than 300 decks merged into 'Other'. |
| `tbin` | int64 | 0 | f_start // 100 (100-trophy bin index). |
| `tbin200` | int64 | 0 | f_start // 200 (200-trophy bin index). |
| `hour` | int64 | 0 | UTC hour of day of the battle (0-23). |
| `day` | int64 | 0 | Days since the Unix epoch of the battle (t // 86400, UTC). |
| `blk12` | int64 | 0 | Index of the 12-hour UTC block of the battle (t // 43200). |
| `blk6` | int64 | 0 | Index of the 6-hour UTC block of the battle (t // 21600). |
| `blk24` | int64 | 0 | Index of the 24-hour UTC block of the battle (t // 86400; identical to day). |
| `streak` | double | 16 | Signed streak before the battle: +streak_len for wins, -streak_len for losses, capped at +-5; null when censored, first in log or previous was a draw. |
| `rule` | double | 0 | Expert-rule counter score, opponent's advantage: #opponent cards countering the focal's raw-archetype win condition - #focal cards countering the opponent's + expert archetype prior (opponent vs focal); positive = opponent favoured. |
| `rule_cnt_vs_me` | int64 | 0 | Number of opponent cards that counter the focal raw archetype's win condition (with archetype-specific adjustments, capped at 4). |
| `prior` | double | 0 | Expert archetype prior in logit units for fa vs oa (positive = focal archetype favoured; -1/0/+1 in practice). |
| `pdeck` | string | 0 | Player-deck identifier: focal tag + '##' + f_deck. |

### matchup_scores

One row per matchup_base battle (bkey, focal) with cross-fitted out-of-fold deck and base logits from each matchup model. Written by pipeline/matchup_model.py.

67014 rows, 12 columns, 4.5 MB. Download: [`matchup_scores.parquet`](https://github.com/Macle57/clashroyalemm/releases/download/data-v1/matchup_scores.parquet)

| Column | Type | Null % | Description |
|---|---|---|---|
| `bkey` | string | 0 | Battle identity: battleTime + '/' + the two player tags sorted and joined by '/' (same battle seen from both sides gets one key). |
| `focal` | string | 0 | Tag of the focal (sampled) player whose battle log this row comes from (same as f_tag). |
| `fold` | int64 | 0 | Cross-fitting fold (0-4) of the focal player; the battle is scored only by models trained on the other 4 folds. |
| `dz_arch` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the archetype model (archetype strengths + pair interactions), trained on human-opponent battles. |
| `dz_arch_prior` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the archetype model plus the expert archetype-prior term, trained on human-opponent battles. |
| `dz_card` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the card model (card / evo / hero token strengths), trained on human-opponent battles. |
| `dz_card_pair` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the card model plus card-vs-card pair interactions, trained on human-opponent battles. |
| `dz_rule` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the rule-score model (fitted coefficient x the expert counter score, focal perspective), trained on human-opponent battles. |
| `dz_arch_all` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the archetype model trained on all battles (bots included, bot terms in the base). |
| `dz_card_pair_all` | double | 0 | Out-of-fold deck-only logit for the focal player (positive = focal's deck favoured; excludes intercept and card-level/base terms) from the card + card-pair model trained on all battles (bots included, bot terms in the base). |
| `z_base` | double | 0 | Out-of-fold full logit (intercept + base terms: level/evo/hero/king-tower-HP differences, trophy band) of the base-only model trained on human-opponent battles. |
| `z_base_all` | double | 0 | Out-of-fold full logit of the base-only model with bot terms, trained on all battles. |
