# Results

Everything here is written by `pipeline/run.py` except this file and the two hand-written summaries
(`matchup_report.txt`, `ranked_report.txt`). `REPORT.md` at the repo root is the overall write-up.

| File | Written by | Contents |
|---|---|---|
| `bots.txt` | `analyze_bots.py` | reciprocity ground truth, every bot signal's recall and false-positive rate, the fingerprint, reference accounts |
| `claims.txt` | `analyze_claims.py` | the reel's claims 1–6: bot share by trophies, streak, card strength; gating; card win rates |
| `card_winrates.csv` | `analyze_claims.py` | win rate vs humans and vs bots for every card / evo / hero |
| `supplement.txt` | `supplement.py` | joint streak + card-strength model, gating on fresh battles, time of day |
| `clans.txt`, `clans_human_sample.csv` | `clancheck.py` | the clan lead (needs the raw cache) |
| `ranked_modes.txt` | `ranked_modes.py` | every battle type / game mode combination in the cache (needs the raw cache) |
| `ranked_bots.txt`, `ranked_streaks.txt`, `ranked_rating.txt`, `ranked_columns.txt` | `ranked_analyze.py` | Path of Legends, Seasonal Trophy Road and Royal Duel: bots, streaks, rating mechanics |
| `matchup_model.txt`, `matchup_table.csv`, `matchup_archetype_rules.txt` | `matchup_model.py` | the deck matchup model and the archetype matchup table |
| `matchup_interactions.txt` | `matchup_interactions.py` | pure archetype-pair counter effects |
| `matchup_streak.txt`, `matchup_streak_perm.csv` | `matchup_streak.py` | counter-matchmaking test on the ladder |
| `matchup_ranked.txt` | `matchup_ranked.py` | the same test in Path of Legends and Seasonal |
| `winrates.txt` | `winrate_check.py` | sampled players' win rates by mode (the "~50%" claim) |
| `site_numbers.txt` | `site_numbers.py` | extra numbers quoted on the site: 7+ win streaks, hard counters by streak, opponent card levels by streak, one-sided matchups |
| `matchup_report.txt`, `ranked_report.txt` | hand-written | summaries of the matchup and ranked work |

Brackets are 95% Wilson intervals (exact Clopper–Pearson when a count is 0) unless a file says otherwise.
Runtime lines ("Total runtime …s") vary between runs. On the same machine every other line reproduces exactly from the
release data; on another machine the matchup-model files can differ in the last printed digits. `tools/check_headlines.py`
checks this. `ranked_modes.txt` comes from the `build` stage, which needs the raw cache.

Rebuilding from the raw cache (`run.py build analyze`) gives slightly fuller opponent data than the released tables: the
cache also holds responses from the later ranked crawl, which add 72 opponent profiles and one battle log. A few counts
in `bots.txt` move (for example 48,827 to 48,899 profiles). `claims.txt` and all the headline numbers stay the same.
