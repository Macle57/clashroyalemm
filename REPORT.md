# Clash Royale ladder bots: checking the @ayoships reel

Data pulled 2026-12-11 through the official API via proxy.royaleapi.dev. All numbers are for main Trophy Road ladder battles only: type == "PvP" and gameMode.name == "Ladder" (gameMode id 72000006). Seasonal Trophy Road above 14,000 trophies (type "trail" + gameMode "Ladder") and every other mode are excluded. Brackets are 95% Wilson confidence intervals.

## TL;DR
- Bots are easy to spot from their profile. Ground truth came from battle-log reciprocity: a real player's own log contains the battle, a bot's doesn't. Against that, a 4-signal profile fingerprint caught 100% of 9,547 bots and wrongly flagged 0.1% of 4,717 humans [0.0–0.2]. It flagged 0 of 1,000 clearly real accounts (Path of Legends top 1000 and clan elders who donate).
- 46.2% [45.9–46.6] of 67,045 ladder battles were against bots: 89% under 1,000 trophies, 49–63% from 1,000 to 7,000, 23–34% from 7,000 to 14,000.
- The losing-streak effect is real and close to the reel's numbers (1W 47%, 2L 57%, 3L 62%, 5L 70%). It holds after controlling for trophy band and the previous opponent. Within the same player, the bot share is 10.3 points higher after a loss than after a win [9.5–11.1].
- "+5 trophies" gating is real, but it is triggered by King Tower level below the arena's RequiredKingLevel, not card level. In fresh battles: 142/142 vs 0/254 for under-levelled cards with a high enough tower. Gated players also lose only 4–5; their opponents win or lose the normal ~30.
- Clan lead not confirmed: in API data bots never show a clan (0/31,005 battles, 0/27,194 profiles). An opponent showing a clan was never a bot (0/7,967).

## 0. Client datamine (APK)
- Checked Android builds 17.456.261206 (2026-12-01), 14.593.15 (~May 2026) and 9.198.22 (~Jan 2025), from APKPure XAPKs with the LZMA CSVs decoded.
- `globals.csv`: `K_FACTOR,,,,,60,,` (IntArray, single tier at threshold 0) and `K_FACTOR_GATED,10,,,,,,` (NumberValue). Identical in all three builds, so present since at least Jan 2025.
- In-game strings: `TID_INFO_BLOCKED_BY_KINGLEVEL` "Your King Tower Level is too low. You will get fewer Trophies until you level up!"; `arenas.csv` has a `RequiredKingLevel` column per arena. In 17.456, `REQUIRED_CARDS_KING_TOWER_LEVEL` ties King Tower Level to card levels.
- `trails.toml`: `BotsEnabled=true` only for `[Default]` (Trophy Road, Ladder) and `[SeasonalDualTrophyRoad]`. `game_modes_base.csv` has a `BotBattle` mode (`PvBot`, `ValidLadderMode=true`).
- The cited rows, with the build each came from, are in `datamine/cited/`; the method is in `datamine/README.md`. The full decoded files are not republished.

## 1. Data and sampling
- Clan discovery: 74,287 clans (search across 262 locations + ~150 common name words). Stratified sample of 1,980 clans (≤150 per 10k clan-score band). Their members seen in the last 36 h became candidates, bucketed into 1,000-trophy bands.
- 3,631 focal players (2,163 clan_member, 1,468 snowball); 3,190 had ladder battles. Snowball: opponents who did not match the bot fingerprint, or who showed a clan, were added as candidates, capped at ~40% per band; the battle against the referring player is dropped.
- 67,045 deduplicated ladder battles (same battleTime and same pair of players counted once), median 25 per player, ~4.1–5.7k per band, so roughly equal per band rather than population-weighted.
- 63,045 distinct opponents: 48,827 profiles fetched; 15,155 showed a clan in the battle and were labelled human by the validated clan rule (25% of clan-showing opponents were still fetched as a check). 19,665 opponent battle logs fetched for reciprocity.
- 79% of battles are from Dec 4–11 (oldest Oct 1). 78,136 cached API responses. Entry method per player is in `crawl.sqlite` (release download).

## 2. Bot detection
### 2.1 Ground truth (reciprocity)
- bot = battle missing from the opponent's own log while that log has fewer than 25 entries (or none).
- human = battle present and the log reaches back more than 24 h.
- Excluded as undecidable: full logs that rolled past the battle (4,104) and long logs that skip it (226).
- Result: 11,114 bot and 4,731 human battles (14,264 opponents).
- Bot logs are transient: for fingerprinted accounts the battle is present 44% of the time under 1 h, 10% at 1–2 h, 3% at 4–8 h, 0.9% at 8–24 h, ~0% after a day. Non-fingerprinted accounts: 100% present at every age. Bot log: median 2 entries spanning 0.6 h. Human log spans a median 85 h.

### 2.2 Signals (recall on bots / false-positive rate on humans)
| Signal | Recall on bots | False positives on humans |
|---|---|---|
| profile 404 | 0% | 0% (useless; bots' profiles resolve) |
| no clan | 100% | 54.5% |
| no YearsPlayed badge | 100% | 31.8% |
| Team Player = 0 (never in a clan) | 100% | 25.9% |
| donations > 0 but never in a clan | 97.4% | 0.1% |
| expLevel at the minimum for its King Tower level (KT 10/11/12/13/14/15 → 26/30/34/38/42/54) | 100% | 3.1% |
| win rate < 40% | 72.5% | 0.2% |
| >2000 battles but 0 clan cards and 0 war wins | 88.6% | 28.4% |
| legacyTrophyRoadHighScore missing | 100% | 62.4% |
| tournamentBattleCount = 0 | 99.0% | 62.1% |
| starPoints absent (API only) | 100% | 0.1% |
| totalExpPoints = 0 | 100% | 25.1% |
| tag id ≥ 20.3e9 (recent account) | 99.1% | 36.6% |
| generated name (prefix + Word) | 16.0% | 0.4% |
| decoration glyph at end of name | 8.1% | 0.4% |
| own log < 25 entries, all within 24 h | 73.2% | 0.0% |
| **FINGERPRINT** (never in a clan, no YearsPlayed badge, expLevel at KT minimum, no clan) | **100%** | **0.1% (5/4,717)** |

- Bots: median 11,482 battles at a 34% win rate; humans 1,521 battles at 58%.
- Bot profiles are synthetic (donations without ever joining a clan). 27,194 distinct bot tags across 31,005 battles; none met more than 6 times.
- The 5 "humans" matching the fingerprint have bot-style names and 15–29% win rates, so they are likely ground-truth noise.
- Logistic regression on all profile signals: CV AUC 0.9997, no better than the rule.

### 2.3 False positives on real accounts
- PoL top-1000 sample (400): 0 flagged [0–1.0%]
- Clan elders with donations (600): 0 flagged [0–0.6%]

### 2.4 Battle-only signals
- Clan shown in the battle → human (0/2,114 in ground truth; 0/7,967 overall).
- No clan shown → 81% bot in ground truth; by trophies 90% at 0–999, 60–78% at 1–7k, 53–69% at 7–14k.
- Identical starting trophies: 52% of bot battles vs 2.7% of human battles. Bot trophyChange mirrors the player's (−30 / +29.4).
- Bot decks average 0.24 levels below the player's; human opponents −0.09.

### 2.5 Final classifier
Bot if the fingerprint matches; human if it doesn't or if the opponent showed a clan. Agreement with ground truth: 99.97% of 15,845 battles.

### 2.6 Hand recipe
1. Opponent shows a clan → human.
2. No clan but has a Years Played badge → human.
3. Otherwise, XP level exactly the minimum for its tower level (26/30/34/38/42/54 for tower 10–15) → bot (99.9% precision, 100% recall, 0.1% FPR). Without this step (no clan + no badge only): 90% precision, 22.5% of clanless humans flagged.
4. RoyaleAPI confirmations: donations > 0 without the Team Player achievement (97% recall, 0.1% FPR), or a win rate under 45% over thousands of battles (85% recall, 0.1% FPR).
5. Don't use the battle-log check on battles less than ~4 h old.

## 3. Clan lead
- Bots with a clan in the battle: 0/31,005. Bot profiles with a clan: 0/27,194.
- Seasonal Trophy Road (14k+): 325 opponents sampled, 61 bots (18.8%), 0 of them with a clan.
- Random 250 human-shown clans: all resolve via /clans/{tag}; 96.3% found by name search; 0% bot-like members.
- Verdict: not seen in API data. A clan drawn by the game client for a bot could not be tested.

## 4. Verdicts
| # | Reel claim | Our data | Verdict |
|---|---|---|---|
| 1a | ~50% bots | 46.2% (equal-weight bands 45.7%, mean per player 45.3%); strongly trophy-dependent | CONFIRMED |
| 1b | Bots indistinguishable | Profile fingerprint finds them all | REFUTED for profiles; UNTESTABLE for play style |
| 2 | Streak → bots (7+W 35, 3W 39, 1W 47, 1L 49, 2L 58, 3L 66, 4L 68, 5L 75) | 41.5 (19.8 band-adjusted), 37.2, 46.9, 48.2, 57.1, 62.3, 68.4, 69.9; 7+L 83.2 | CONFIRMED |
| 3 | Card strength (38/42/45/51/58/77) | raw/band-adjusted: 2+ behind 49/37, 1.5 behind 43/39, 1 behind 41/40, typical 45/46, 1 ahead 50/49, 1.5 ahead 52/52, 2+ ahead 78/73 | CONFIRMED in direction and roughly in size |
| 4 | Under-upgraded: 93% of real opponents stronger, ~0 trophies/battle | 38 players / 742 battles: 95.3% stronger, +3.1/battle (−3.1 vs humans, +9.3 vs bots; typical players +9.3) | PARTLY (close to true by definition; small sample) |
| 5 | +5 per win, opponent −30 | 283/42,881 wins at +4/+5; opponent median −30. Fresh: 142/142 gated when KT < required vs 6/12,441 otherwise; low cards + high-enough tower 0/254. Gated losses −4/−5 | PARTLY: tower level, not card level |
| 6a | Barbarians 80% bots / 40% humans | 79.0% / 48.5% (all-card baseline 75.7 / 53.9) | PARTLY |
| 6b | Worst: Elixir Golem, Royal Hogs, Goblin Drill | 42.0% (2nd lowest), 45.4%, 46.6% | MOSTLY CONFIRMED |
| 6c | Best: Evo E-Dragon, Evo Zap, Rascals | 54.1%, 61.2%, 50.5%; actual top: Fisherman 71%, E-Dragon 65.5% | MOSTLY REFUTED |
| 6d | Evo beats normal 38/41 | 24/46 | REFUTED |
| 6e | Hero loses to normal 12/15 | 14/18 | CONFIRMED |

Claim 2 statistical detail:
- Odds ratios vs L1, controlling for trophy band: L5+ 4.28, W5+ 0.23.
- Adding "previous opponent was a bot" (OR 6.3): L5+ 2.30, W1 0.43, W5+ 0.17.
- Holds in every band; flat across UTC hours (44–50%).

Claim 3 method:
- Joint model: ≥1.75 levels ahead OR 3.48, ≤−1.25 behind OR 0.53.
- Card strength = mean of level + (16 − maxLevel) over the 8 cards, compared with the median human deck in the same 200-trophy bin.

Claim 5 detail: of 54 older exceptions, 52 are at a tower gap of exactly 0 (the tower has been levelled since). K_FACTOR_GATED = 10 gives ±5.

## 5. Caveats
- Engaged-player sample (clan members and their opponents); clan-sampled players saw more bots (49.5%) than snowball players (43.1%). Equal per-band sampling, so the headline is not a population average.
- Reciprocity can't see a hypothetical bot class with persistent logs and realistic profiles.
- Battle logs hold only ~25–40 battles; censored streaks are excluded; streaks count ladder battles only.
- King Tower level comes from the current profile (an upper bound for older battles).
- Card win rates are descriptive and confounded by trophy range and skill.
- Seasonal 14k+ ladder: the clan check (section 3) used a 325-opponent sample; bot share and streaks are in section 6.
- A duplicate crawler ran briefly; the analysis deduplicates battles.

## 6. Ranked modes (full text: `results/ranked_report.txt`)
Data: 35.6k Path of Legends (PoL) battles from 1,618 players across all 7 leagues; 14.1k Seasonal Trophy Road (14k+) battles; 942 Royal Duel battles.

| Mode | Bots | Notes |
|---|---|---|
| Path of Legends (`pathOfLegend`, Ranked1v1_NewArena/2) | **0 / 34,152** (upper CI 0.011%), 0 in every league | Matches `BotsEnabled=false` in `trails.toml` |
| Royal Duel (`competitiveDuel`) | 0 / 869 (upper CI 0.42%) | |
| Seasonal Trophy Road (`trail` + Ladder) | **14.4%** [13.8–15.0]; 29% at 14,000–14,099, ~5–9% higher up | Bots here keep long logs (up to 500 entries), so reciprocity alone misses them; the ladder profile fingerprint still catches 1,824/1,824 with 0/1,716 false positives |

- **Seasonal bot share vs streak** (conditional logit within player, odds ratios vs "after 1 win"):
  - 5+ losses: 7.6 [4.4–13.2]
  - 1 loss: 1.32
  - 5+ wins: 0.12
  - Raw share: 1.0% after W5+ vs 53.7% after L5+.
- **Opponent strength vs streak:** flat in every mode, within the same player and rating band.
  - Card levels: < 0.03 levels difference.
  - King Tower: ±0.01.
  - League-7 rating: L5+ −1.9 [−9.5, +5.7].
  - Seasonal rating: ±1.2 trophies.
- **PoL card levels are effectively uncapped** (behaves as cap 16). When two decks would be equal if capped at 15, the side that is stronger uncapped wins 60.8%.
- **Rating mechanics:**
  - League 7: Δ = trunc(60 × (result − E)) for 3,747/3,747 battles.
  - Seasonal: the same formula fits 99.1%; the misfits are losses cut short at the 14,000/14,500 floors.
  - Leagues 1–6: step ladder with a season-reset win multiplier (×4/×5/×6), which reproduces 98.1% of league placements.
  - No King-Tower-style +5 gating in any ranked mode.
- **PoL leagues 1–6 win rates after losing streaks:** −6.6 pp after L5+ and −4.7 pp after L3–4, beyond the shuffle baseline. The measured opponent is not stronger and the matchup is not worse (section 7), so this most likely comes from the player (tilt, fatigue, deck experiments).

## 7. Counter-matchmaking on streaks (full text: `results/matchup_report.txt`)
### Matchup model
Fitted on 36,039 human-vs-human ladder battles across 25 archetypes, cross-fitted so a battle never scores itself.

| Model (held-out) | Log loss | AUC |
|---|---|---|
| card levels only | 0.4395 | 0.870 |
| + expert counter rules | 0.4389 | 0.871 |
| + archetypes | 0.4356 | 0.874 |
| + cards and card-vs-card pairs | 0.4226 | 0.883 |

- **Size:** the matchup-driven expected win has an SD of 12 pp. About 22% of games are hard counters (<40%) and 23% are hard favourable (>60%).
- **Source:** mostly overall card/deck strength. Pure counter interactions are small (largest: Log vs Goblin Barrel, about +2.4 pp).
- **Most lopsided archetype matchups:** Hog Cycle vs Elixir Golem 66.4% [62.2–69.5]; Royal Giant vs E-Golem 64.5%; Hog vs Royal Hogs 62.3%. E-Golem is the weakest archetype overall at 41.5%.
- **Expert priors** agree with the data on 10/20 pairs. "Siege beats bridge spam" holds; "beatdown beats siege" fails at ladder level (E-Golem vs Mortar 35.6%).

### Streak test
Design: the expected matchup vs the actual opponent minus the same deck vs opponents other sampled players met in the same trophy bin and time window (and opponent type). Permutation null with 2,000 within-cell shuffles. Negative values mean worse matchups after wins.

| Data | Opponents | W5+ minus L5+ (pp of expected win) | p | Min. detectable effect |
|---|---|---|---|---|
| Ladder | humans (27,360) | −0.79 [−2.35, +0.77] | 0.36 | 2.4 pp |
| Ladder | bots (22,840) | −0.54 [−1.59, +0.51] | 0.29 | 1.5 pp |
| PoL | humans (29,341) | slope +0.005/step | 0.77 | 0.50 pp |
| Seasonal | humans (9,890) | slope +0.010/step | 0.79 | 1.05 pp |
| Seasonal | bots (1,718) | slope −0.077/step | 0.49 | 3.0 pp |

- **Hard-counter and hard-favourable rates:** no streak dependence in any mode.
- **Stray hits:** 3/40 ladder statistics and 1/21 ranked statistics have p < 0.05, about what chance gives. The one ranked hit (seasonal bots, rule score) points the *opposite* way to the claim. None survives a multiple-testing correction.
- **A trap avoided:** the naive within-player regression shows a fake "counter" effect (z = −2.8), because a win streak exists partly because recent matchups were good. Simulating outcomes with the real opponent decks reproduces it (p = 0.17).
- **Bots' decks:** generally weaker than the human decks at the same trophies and time.
  - Overall: +1.94 pp for the player.
  - Hard counters: 4.7 pp rarer.
  - Hard favourable matchups: 5.0 pp more common.
  - They are *not* picked against your deck (−0.02 pp, p = 0.63), and the gap doesn't grow after losses.

### Opponent card levels on the ladder
Within the same player and 500-trophy band, compared with battles after one win (human opponents, `results/site_numbers.txt`):
- After 5+ wins, opponents' cards average +0.04 levels [+0.01, +0.07]; Path of Legends +0.02 [+0.01, +0.03].
- After 2 losses they average −0.17 levels [−0.21, −0.14], after 3–4 losses −0.16 [−0.21, −0.11]. Path of Legends shows no such drop.
- So losing on Trophy Road brings slightly weaker humans as well as more bots; winning doesn't bring stronger ones.

**Verdict:** no evidence that matchmaking chooses decks that counter yours on win streaks, or easy decks on losing streaks, in ladder or ranked. The easier games on ladder and seasonal losing streaks come mostly from **more bots**, not from deck picking.

## 8. Files
See the README for the layout, the data downloads and how to reproduce every number.
- `pipeline/`: crawl, build and analysis scripts; `pipeline/run.py` runs them in order.
- `results/`: every output quoted above.
- `data/README.md`: the tables and their columns; the tables themselves are on the `data-v1` GitHub release.
- `datamine/`: the game-file rows cited in section 0.
- `reddit/`, `reel/`: the claims that started this.
