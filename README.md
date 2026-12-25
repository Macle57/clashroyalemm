# clashRoyaleMM

Fetches clash royale battle logs, runs some analysis scripts on them, to see if matchmaking is rigged and how many bots are there

checkout: https://macle57.github.io/clashroyalemm/

## About the study

An audit of Clash Royale matchmaking with the official API: 67,045 Trophy Road battles, 35.6k Path of Legends
battles, 14.1k Seasonal Trophy Road battles, and the game's own data files. It started as a check of an Instagram
reel claiming that half of all ladder opponents are bots, and of a viral "Supercell support confirmed matchmaking
targets 50% win rates" screenshot.

**Full write-up:** [REPORT.md](REPORT.md) ·
**Data:** [release `data-v1`](https://github.com/Macle57/clashroyalemm/releases/tag/data-v1)

## Findings

- **46.2% of Trophy Road battles are against bots** [45.9–46.6], 31,005 of 67,045. It depends heavily on trophies:
  89% under 1,000, 49–63% from 1,000 to 7,000, 23–34% from 7,000 to 14,000.
- **Bots are easy to spot from their profile.** A 4-signal fingerprint (never in a clan, no Years Played badge, XP
  level at the minimum for its King Tower level, no clan) catches 100% of 9,547 bots and flags 0.1% (5 of 4,717) of
  humans; 0 of 1,000 clearly real accounts. Ground truth comes from battle-log reciprocity: a real opponent's own
  log contains the battle, a bot's doesn't.
- **Losing streaks bring more bots.** 46.9% after one win, 57.1% after two losses, 69.9% after five, 83.2% after
  seven or more. Within the same player the bot share is 10.3 points higher after a loss than after a win [9.5–11.1].
- **The "+5 trophies" penalty is real but tied to King Tower level**, not card level: 142/142 fresh wins were gated
  when the tower was below the arena's `RequiredKingLevel`, 6/12,441 otherwise. `K_FACTOR_GATED = 10` in the game files.
- **Path of Legends has no bots**: 0 of 34,152 battles (Royal Duel 0 of 869). Seasonal Trophy Road (14k+) has 14.4%,
  rising from 1% after five wins to 54% after five losses.
- **No counter-deck matchmaking.** A matchup model (AUC 0.883) finds no shift toward counter decks on win streaks:
  −0.79 pp [−2.35, +0.77], permutation p = 0.36 on the ladder vs humans; nothing in Path of Legends or Seasonal
  either. Bots' decks are weaker in general but not picked against yours.
- **No hard 50% target.** Sampled players won 64% on Trophy Road (54% vs humans, 76% vs bots), 53.9% in Path of
  Legends, 58.9% in Seasonal. Supercell's community manager said the
  quoted support message [was incorrect](https://x.com/emilia_royale/status/2031283329094258790), and the Reddit
  reply never mentions 50%.

Caveats: the sample is engaged players (clan members and their opponents), sampled equally per 1,000-trophy band,
mostly from Dec 4–11 2026. See [REPORT.md](REPORT.md) section 5.

## Method in brief

1. **Sample.** 74,287 clans discovered by location and name search; a stratified sample of 1,980; members active in
   the last 36 h became candidates in 1,000-trophy bands, topped up by snowball sampling from human opponents.
2. **Collect.** Each sampled player's battle log, their opponents' profiles, and a share of opponents' own logs
   (78k responses for the ladder, more for ranked), all cached.
3. **Label bots.** Reciprocity gives ground truth on 15.8k battles; profile signals are tested against it; the
   fingerprint labels every opponent with a profile.
4. **Test the claims.** Bot share by trophies, streak and card strength with band-adjusted and within-player models;
   gating from trophy changes and the client's `RequiredKingLevel`; card win rates; a cross-fitted matchup model and
   a permutation test for counter-matchmaking; the same in ranked modes.

## Repository

```
pipeline/   crawl, build and analysis scripts; run.py runs them in order
results/    every output the report quotes (see results/README.md)
data/       README.md documents each table and column; the data itself is on the GitHub release
datamine/   the game-file rows the report cites, with the build they came from, and how they were extracted
reddit/     the "Supercell confirmed 50%" post, screenshots, and the Short's transcript
reel/       the reel's transcript
tools/      download_data.py, check_headlines.py, package_release.py, export_tables.py
docs/       the GitHub Pages site; tools/export_site_battles.py writes its battle table
REPORT.md   the full write-up
```

## Reproduce the numbers

Needs Python 3.12 and a few GB of RAM; the analysis takes about an hour with 4 workers.

```sh
git clone https://github.com/Macle57/clashroyalemm.git
cd clashroyalemm
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip install -r requirements.txt
.venv/bin/python tools/download_data.py          # ~60 MB of tables into data/, checksums verified
.venv/bin/python pipeline/run.py analyze         # recomputes every derived table and rewrites results/
.venv/bin/python tools/check_headlines.py        # headline numbers + a diff of results/ against this repo
```

On another machine the matchup-model fits can differ in the last printed digit (we saw at most 0.006 in a
permutation p-value and 0.1 in one rounded percentage); `check_headlines.py` reports those files as equal up to
floating-point noise. Everything else, including every headline number, reproduces exactly.

`run.py analyze` deletes the derived tables (labels, claims table, matchup scores, ranked hand-off table) and
recomputes them from the base tables, so nothing is taken on trust from the download. It skips `clancheck.py`,
which needs the raw responses. `N_JOBS` sets the model-fitting workers (default 4).

**From the raw API responses:** `python tools/download_data.py --cache` (adds the 1.5 GB `cache.sqlite`), then
`python pipeline/run.py build analyze`. This rebuilds the base tables too and runs every script.

**A new crawl:** copy `config.example.env` to `.env` and add your API token from developer.clashroyale.com, then
see `python pipeline/run.py crawl` for the commands. A new crawl samples other players at another time, so its
numbers will differ.

### Pipeline order

| Stage | Script | Reads | Writes |
|---|---|---|---|
| crawl | `crawl.py discover / members / run` | API | `cache.sqlite`, `crawl.sqlite` |
| crawl | `validate_fetch.py` | API | `reference.sqlite` (1,000 clearly real accounts) |
| crawl | `ranked_crawl.py seed / run` | API | `cache.sqlite`, `ranked_crawl.sqlite` |
| build | `build.py` | cache, crawl state | `battles`, `opps`, `focal` |
| build | `ranked_build.py`, `ranked_modes.py` | cache, crawl state | `ranked_battles_raw`, `ranked_opps`, `ranked_focal`; `ranked_modes.txt` |
| analyze | `analyze_bots.py` | `battles`, `opps`, reference accounts | `labels`, `bots.txt` |
| analyze | `analyze_claims.py` → `supplement.py` | `battles`, `labels`, `focal` | `claims_battles`, `claims.txt`, `supplement.txt` |
| analyze | `clancheck.py` | cache | `clans.txt` |
| analyze | `ranked_analyze.py` | ranked tables | `ranked_battles`, `ranked_*.txt` |
| analyze | `matchup_model.py` → `matchup_interactions.py` → `matchup_streak.py` → `matchup_ranked.py` | ladder + ranked tables | `matchup_*` |
| analyze | `winrate_check.py` | `claims_battles`, `ranked_battles` | `winrates.txt` |
| analyze | `site_numbers.py` | ladder, ranked and matchup tables | `site_numbers.txt` |

Shared modules: `crapi.py` (API client, cache, configuration), `tableio.py` (Parquet I/O), `botfeat.py` (bot
signals), `matchup_common.py` and `matchup_arch.py` (matchup features and archetype rules).

## Data

All tables are on the [`data-v1` release](https://github.com/Macle57/clashroyalemm/releases/tag/data-v1) as Parquet
(the main ones also as gzipped CSV), with `SHA256SUMS.txt`. [`data/README.md`](data/README.md) describes every table
and column. Player tags and names are public Clash Royale API data.

## Configuration

`CR_API_TOKEN` (or a git-ignored `.env` / `token.txt`) is only needed for crawling. `CR_API_BASE` defaults to the
RoyaleAPI proxy. `CRMM_DATA_DIR` and `CRMM_RESULTS_DIR` move the data and results directories.

This project is not affiliated with or endorsed by Supercell. Game data comes from the official Clash Royale API.
