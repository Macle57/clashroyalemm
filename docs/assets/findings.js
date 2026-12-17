const study = {
  "_note": "Chart and headline numbers for the site. Every number is copied from the results files in sources/. Percentages are shares of battles unless noted. ci = 95% Wilson interval.",
  "meta": {
    "title": "Is Clash Royale matchmaking rigged?",
    "subtitle": "An audit of 67,045 Trophy Road battles, 35.6k Path of Legends battles and the game's own files",
    "data_window": "Battles mostly 2026-12-04 to 2026-12-11 (oldest 2026-10-01); data pulled 2026-12-11 from the official Clash Royale API via the RoyaleAPI proxy",
    "repo": "https://github.com/Macle57/clashroyalemm",
    "release": "https://github.com/Macle57/clashroyalemm/releases/tag/data-v1",
    "pages_url": "https://macle57.github.io/clashroyalemm/",
    "origin": "Started from an Instagram reel by @ayoships (2026-12-10) claiming ~50% of ladder opponents are bots, that losing streaks serve more bots, and other matchmaking claims; plus a Reddit post and a Jynxzi Short quoting a support agent saying matchmaking targets ~50% win rates."
  },
  "headline": [
    {"value": "46.2%", "label": "of Trophy Road battles were against bots", "detail": "31,005 of 67,045, ci 45.9-46.6"},
    {"value": "0", "label": "bots in 34,152 Path of Legends battles", "detail": "upper 95% bound 0.011%"},
    {"value": "100% / 0.1%", "label": "bots caught / humans wrongly flagged by a 4-signal profile fingerprint", "detail": "9,547 bots, 5 of 4,717 humans"},
    {"value": "p = 0.36", "label": "no counter-deck matchmaking on win streaks", "detail": "W5+ minus L5+ expected matchup -0.79 pp [-2.35, +0.77] vs human opponents"}
  ],
  "bot_share_by_trophies": {
    "title": "Bot share by the player's trophies (main Trophy Road ladder)",
    "unit": "% of battles",
    "rows": [
      {"band": "0-999", "n": 5746, "pct": 88.6, "lo": 87.8, "hi": 89.4},
      {"band": "1000-1999", "n": 5530, "pct": 59.2, "lo": 57.9, "hi": 60.5},
      {"band": "2000-2999", "n": 4661, "pct": 48.6, "lo": 47.1, "hi": 50.0},
      {"band": "3000-3999", "n": 4274, "pct": 63.1, "lo": 61.7, "hi": 64.6},
      {"band": "4000-4999", "n": 4100, "pct": 60.1, "lo": 58.6, "hi": 61.6},
      {"band": "5000-5999", "n": 4646, "pct": 58.6, "lo": 57.2, "hi": 60.0},
      {"band": "6000-6999", "n": 5124, "pct": 51.5, "lo": 50.1, "hi": 52.9},
      {"band": "7000-7999", "n": 5083, "pct": 28.3, "lo": 27.1, "hi": 29.5},
      {"band": "8000-8999", "n": 4457, "pct": 31.6, "lo": 30.2, "hi": 32.9},
      {"band": "9000-9999", "n": 4691, "pct": 30.9, "lo": 29.6, "hi": 32.2},
      {"band": "10000-10999", "n": 4446, "pct": 33.3, "lo": 32.0, "hi": 34.7},
      {"band": "11000-11999", "n": 4777, "pct": 33.6, "lo": 32.3, "hi": 35.0},
      {"band": "12000-12999", "n": 4716, "pct": 28.8, "lo": 27.5, "hi": 30.1},
      {"band": "13000-13999", "n": 4794, "pct": 23.2, "lo": 22.0, "hi": 24.4}
    ],
    "overall": {"pct": 46.2, "equal_weight_bands": 45.7, "mean_per_player": 45.3}
  },
  "bot_share_by_streak": {
    "title": "Bot share vs the player's streak before the battle",
    "note": "raw share; band_adjusted = standardised to the overall trophy-band mix; reel = the number claimed in the reel (null = not claimed)",
    "rows": [
      {"streak": "W7+", "n": 4160, "raw": 41.5, "lo": 40.0, "hi": 43.0, "band_adjusted": 19.8, "reel": 35},
      {"streak": "W6", "n": 1002, "raw": 30.4, "lo": 27.7, "hi": 33.4, "band_adjusted": 23.3, "reel": null},
      {"streak": "W5", "n": 1615, "raw": 30.3, "lo": 28.1, "hi": 32.6, "band_adjusted": 25.5, "reel": null},
      {"streak": "W4", "n": 2708, "raw": 33.8, "lo": 32.0, "hi": 35.6, "band_adjusted": 30.8, "reel": null},
      {"streak": "W3", "n": 4524, "raw": 37.2, "lo": 35.8, "hi": 38.6, "band_adjusted": 35.9, "reel": 39},
      {"streak": "W2", "n": 7606, "raw": 42.4, "lo": 41.3, "hi": 43.5, "band_adjusted": 42.8, "reel": null},
      {"streak": "W1", "n": 13312, "raw": 46.9, "lo": 46.1, "hi": 47.7, "band_adjusted": 48.9, "reel": 47},
      {"streak": "L1", "n": 13413, "raw": 48.2, "lo": 47.4, "hi": 49.1, "band_adjusted": 50.2, "reel": 49},
      {"streak": "L2", "n": 4945, "raw": 57.1, "lo": 55.7, "hi": 58.5, "band_adjusted": 62.6, "reel": 58},
      {"streak": "L3", "n": 1677, "raw": 62.3, "lo": 59.9, "hi": 64.5, "band_adjusted": 69.1, "reel": 66},
      {"streak": "L4", "n": 675, "raw": 68.4, "lo": 64.8, "hi": 71.8, "band_adjusted": 73.9, "reel": 68},
      {"streak": "L5", "n": 272, "raw": 69.9, "lo": 64.2, "hi": 75.0, "band_adjusted": 74.6, "reel": 75},
      {"streak": "L6", "n": 122, "raw": 75.4, "lo": 67.1, "hi": 82.2, "band_adjusted": 79.0, "reel": null},
      {"streak": "L7+", "n": 167, "raw": 83.2, "lo": 76.8, "hi": 88.1, "band_adjusted": 85.4, "reel": null}
    ],
    "within_player": "Same player: bot share 51.2% after a loss vs 40.9% after a win (2,764 players); paired difference 10.3 pp [9.5, 11.1]",
    "odds_ratios_vs_L1": "Controlling for trophy band: L5+ 4.28, W5+ 0.23. Adding 'previous opponent was a bot' (OR 6.3): L5+ 2.30, W1 0.43, W5+ 0.17."
  },
  "bot_share_by_card_strength": {
    "title": "Bot share vs the player's card levels relative to human players at the same trophies",
    "rows": [
      {"bucket": "2+ levels behind", "n": 433, "raw": 49.2, "band_adjusted": 37.4, "reel": 38},
      {"bucket": "1.5 behind", "n": 1031, "raw": 42.8, "band_adjusted": 38.6, "reel": 38},
      {"bucket": "1 behind", "n": 5680, "raw": 41.3, "band_adjusted": 39.6, "reel": 42},
      {"bucket": "typical", "n": 52221, "raw": 45.4, "band_adjusted": 46.1, "reel": 45},
      {"bucket": "1 ahead", "n": 4748, "raw": 49.8, "band_adjusted": 48.8, "reel": 51},
      {"bucket": "1.5 ahead", "n": 1333, "raw": 51.9, "band_adjusted": 52.2, "reel": 58},
      {"bucket": "2+ ahead", "n": 1599, "raw": 78.0, "band_adjusted": 72.6, "reel": 77}
    ],
    "note": "Reel's 38% is for '1.5+ behind' (covers the first two rows)."
  },
  "gating": {
    "title": "+5 trophy wins happen when the King Tower is below the arena's RequiredKingLevel",
    "gated_share_by_kt_gap": [
      {"kt_gap": -2, "gated": 50, "n": 50, "pct": 100.0},
      {"kt_gap": -1, "gated": 180, "n": 180, "pct": 100.0},
      {"kt_gap": 0, "gated": 52, "n": 1930, "pct": 2.7},
      {"kt_gap": 1, "gated": 1, "n": 11609, "pct": 0.0},
      {"kt_gap": 2, "gated": 0, "n": 15400, "pct": 0.0},
      {"kt_gap": 3, "gated": 1, "n": 13712, "pct": 0.0}
    ],
    "fresh": "Wins within 24 h of the profile fetch: 142/142 gated when King Tower < required vs 6/12,441 otherwise. Under-levelled cards with a high-enough tower: 0/254.",
    "losses": "Gated players lose only 4-5 trophies; their opponents win or lose the normal ~30.",
    "datamine": "globals.csv K_FACTOR = 60, K_FACTOR_GATED = 10 (so +/-5), identical in builds 9.198.22, 14.593.15 and 17.456.261206. String TID_INFO_BLOCKED_BY_KINGLEVEL: 'Your King Tower Level is too low. You will get fewer Trophies until you level up!'"
  },
  "fingerprint_signals": {
    "title": "How well each profile signal separates bots from humans (ground truth from battle-log reciprocity)",
    "rows": [
      {"signal": "profile returns 404", "recall": 0, "fpr": 0},
      {"signal": "no clan", "recall": 100, "fpr": 54.5},
      {"signal": "no Years Played badge", "recall": 100, "fpr": 31.8},
      {"signal": "Team Player achievement = 0 (never in a clan)", "recall": 100, "fpr": 25.9},
      {"signal": "donations > 0 but never in a clan", "recall": 97.4, "fpr": 0.1},
      {"signal": "XP level at the minimum for its King Tower level", "recall": 100, "fpr": 3.1},
      {"signal": "win rate < 40%", "recall": 72.5, "fpr": 0.2},
      {"signal": ">2000 battles but 0 clan cards and 0 war wins", "recall": 88.6, "fpr": 28.4},
      {"signal": "legacyTrophyRoadHighScore missing", "recall": 100, "fpr": 62.4},
      {"signal": "tournamentBattleCount = 0", "recall": 99.0, "fpr": 62.1},
      {"signal": "starPoints absent (API only)", "recall": 100, "fpr": 0.1},
      {"signal": "totalExpPoints = 0", "recall": 100, "fpr": 25.1},
      {"signal": "tag id >= 20.3e9 (recent account)", "recall": 99.1, "fpr": 36.6},
      {"signal": "generated name (prefix + Word)", "recall": 16.0, "fpr": 0.4},
      {"signal": "decoration glyph at end of name", "recall": 8.1, "fpr": 0.4},
      {"signal": "own log < 25 entries, all within 24 h", "recall": 73.2, "fpr": 0.0},
      {"signal": "FINGERPRINT: never in a clan + no Years Played badge + XP at KT minimum + no clan", "recall": 100, "fpr": 0.1, "highlight": true}
    ],
    "reference_accounts": "0 of 400 Path of Legends top-1000 players and 0 of 600 clan elders with donations were flagged.",
    "agreement": "Final classifier agrees with ground truth on 99.97% of 15,845 battles. Logistic regression on all profile signals: CV AUC 0.9997, no better than the rule.",
    "bot_log_decay": "A bot's own battle log keeps the battle 44% of the time under 1 h, 10% at 1-2 h, 3% at 4-8 h, 0.9% at 8-24 h, ~0% after a day. Humans: 100% at every age."
  },
  "hand_recipe": [
    "Opponent shows a clan -> human.",
    "No clan but has a Years Played badge -> human.",
    "Otherwise, XP level exactly the minimum for its King Tower level (26/30/34/38/42/54 for tower 10-15) -> bot (99.9% precision, 100% recall, 0.1% false positives). Without this step (no clan + no badge only): 90% precision, 22.5% of clanless humans flagged.",
    "RoyaleAPI confirmations: donations > 0 without the Team Player achievement (97% recall, 0.1% FPR), or a win rate under 45% over thousands of battles (85% recall, 0.1% FPR).",
    "Don't use the battle-log check on battles less than ~4 h old."
  ],
  "verdicts": [
    {"id": "1a", "claim": "~50% of opponents are bots", "data": "46.2% (equal-weight bands 45.7%, mean per player 45.3%); strongly trophy-dependent", "verdict": "CONFIRMED"},
    {"id": "1b", "claim": "Bots are indistinguishable from players", "data": "A profile fingerprint finds them all", "verdict": "REFUTED for profiles; UNTESTABLE for play style"},
    {"id": "2", "claim": "Streaks change the bot share (7+W 35, 3W 39, 1W 47, 1L 49, 2L 58, 3L 66, 4L 68, 5L 75)", "data": "41.5 (19.8 band-adjusted), 37.2, 46.9, 48.2, 57.1, 62.3, 68.4, 69.9; 7+L 83.2", "verdict": "CONFIRMED"},
    {"id": "3", "claim": "Card strength changes the bot share (38/42/45/51/58/77)", "data": "raw/band-adjusted: 2+ behind 49/37, 1.5 behind 43/39, 1 behind 41/40, typical 45/46, 1 ahead 50/49, 1.5 ahead 52/52, 2+ ahead 78/73", "verdict": "CONFIRMED in direction and roughly in size"},
    {"id": "4", "claim": "Under-upgraded players: 93% of real opponents stronger, ~0 trophies per battle", "data": "38 players / 742 battles: 95.3% stronger, +3.1 per battle (-3.1 vs humans, +9.3 vs bots; typical players +9.3)", "verdict": "PARTLY (close to true by definition; small sample)"},
    {"id": "5", "claim": "+5 per win, opponent -30", "data": "283/42,881 wins at +4/+5; opponent median -30. Fresh: 142/142 gated when KT < required vs 6/12,441 otherwise; low cards + high-enough tower 0/254. Gated losses -4/-5", "verdict": "PARTLY: tower level, not card level"},
    {"id": "6a", "claim": "Barbarians win 80% vs bots / 40% vs humans", "data": "79.0% / 48.5% (all-card baseline 75.7 / 53.9)", "verdict": "PARTLY"},
    {"id": "6b", "claim": "Worst cards: Elixir Golem, Royal Hogs, Goblin Drill", "data": "42.0% (2nd lowest), 45.4%, 46.6%", "verdict": "MOSTLY CONFIRMED"},
    {"id": "6c", "claim": "Best cards: Evo E-Dragon, Evo Zap, Rascals", "data": "54.1%, 61.2%, 50.5%; actual top: Fisherman 71%, E-Dragon 65.5%", "verdict": "MOSTLY REFUTED"},
    {"id": "6d", "claim": "Evo beats normal version in 38 of 41 cards", "data": "24 of 46", "verdict": "REFUTED"},
    {"id": "6e", "claim": "Hero loses to normal version in 12 of 15", "data": "14 of 18", "verdict": "CONFIRMED"},
    {"id": "7", "claim": "Bots show a clan (clan lead)", "data": "0/31,005 bot battles show a clan; 0/27,194 bot profiles have one; an opponent showing a clan was never a bot (0/7,967)", "verdict": "NOT SEEN in API data (a clan drawn only by the game client can't be tested)"}
  ],
  "ranked_modes": {
    "rows": [
      {"mode": "Trophy Road (main ladder)", "battles": 67045, "bot_pct": 46.2, "note": "ci 45.9-46.6"},
      {"mode": "Seasonal Trophy Road (14k+)", "battles": 14140, "bot_pct": 14.4, "lo": 13.8, "hi": 15.0, "note": "29% at 14,000-14,099, ~5-9% higher up; bots here keep long logs, but the ladder fingerprint still catches 1,824/1,824 with 0/1,716 false positives"},
      {"mode": "Path of Legends", "battles": 34152, "bot_pct": 0, "note": "0 in every league; upper CI 0.011%; matches BotsEnabled=false in trails.toml"},
      {"mode": "Royal Duel", "battles": 869, "bot_pct": 0, "note": "upper CI 0.42%"}
    ],
    "pol_by_league": [
      {"league": 1, "bots": 0, "n": 4476}, {"league": 2, "bots": 0, "n": 4756}, {"league": 3, "bots": 0, "n": 6661},
      {"league": 4, "bots": 0, "n": 6697}, {"league": 5, "bots": 0, "n": 4141}, {"league": 6, "bots": 0, "n": 3788}, {"league": 7, "bots": 0, "n": 3633}
    ],
    "seasonal_bot_share_by_streak": [
      {"streak": "L5+", "n": 95, "pct": 53.7}, {"streak": "L3-4", "n": 632, "pct": 35.8}, {"streak": "L2", "n": 1256, "pct": 26.2},
      {"streak": "L1", "n": 3178, "pct": 16.6}, {"streak": "W1", "n": 3141, "pct": 13.7}, {"streak": "W2", "n": 1680, "pct": 8.3},
      {"streak": "W3-4", "n": 1374, "pct": 3.1}, {"streak": "W5+", "n": 516, "pct": 1.0}
    ],
    "seasonal_odds_ratios": "Conditional logit within player, vs 'after 1 win': 5+ losses 7.6 [4.4-13.2]; 1 loss 1.32; 5+ wins 0.12.",
    "opponent_strength": "Flat in every mode within the same player and rating band: card levels < 0.03 levels; King Tower +/-0.01; league-7 rating L5+ -1.9 [-9.5, +5.7]; seasonal rating +/-1.2 trophies.",
    "mechanics": [
      "Path of Legends card levels are effectively uncapped (behaves as cap 16). When two decks would be equal if capped at 15, the side stronger uncapped wins 60.8%.",
      "League 7: rating change = trunc(60 x (result - expected)) for 3,747/3,747 battles.",
      "Seasonal: the same formula fits 99.1%; misfits are losses cut short at the 14,000/14,500 floors.",
      "Leagues 1-6: step ladder with a season-reset win multiplier (x4/x5/x6), reproducing 98.1% of league placements.",
      "No King-Tower-style +5 gating in any ranked mode.",
      "PoL leagues 1-6: win rate -6.6 pp after 5+ losses and -4.7 pp after 3-4 losses beyond the shuffle baseline; opponents are not stronger and matchups are not worse, so this most likely comes from the player (tilt, fatigue, deck experiments)."
    ]
  },
  "matchup_model": {
    "title": "How well deck matchups predict the winner (held-out, 36,039 human-vs-human ladder battles, 25 archetypes)",
    "rows": [
      {"model": "card levels only", "log_loss": 0.4395, "auc": 0.870},
      {"model": "+ expert counter rules", "log_loss": 0.4389, "auc": 0.871},
      {"model": "+ archetypes", "log_loss": 0.4356, "auc": 0.874},
      {"model": "+ cards and card-vs-card pairs", "log_loss": 0.4226, "auc": 0.883}
    ],
    "facts": [
      "Matchup-driven expected win has an SD of 12 pp: ~22% of games are hard counters (<40%), ~23% hard favourable (>60%).",
      "Mostly overall card/deck strength; pure counter interactions are small (largest: Log vs Goblin Barrel, about +2.4 pp).",
      "Most lopsided archetype matchups: Hog Cycle vs Elixir Golem 66.4% [62.2-69.5]; Royal Giant vs E-Golem 64.5%; Hog vs Royal Hogs 62.3%. E-Golem is the weakest archetype overall at 41.5%.",
      "Expert priors agree with the data on 10/20 pairs. 'Siege beats bridge spam' holds; 'beatdown beats siege' fails at ladder level (E-Golem vs Mortar 35.6%)."
    ]
  },
  "counter_test": {
    "title": "Do win streaks get you counter decks? (expected matchup vs the actual opponent minus the same deck vs other opponents met at the same trophies and time)",
    "rows": [
      {"data": "Ladder", "opponents": "humans", "n": 27360, "effect": "W5+ minus L5+: -0.79 pp", "lo": -2.35, "hi": 0.77, "est": -0.79, "p": 0.36, "mde_pp": 2.4},
      {"data": "Ladder", "opponents": "bots", "n": 22840, "effect": "W5+ minus L5+: -0.54 pp", "lo": -1.59, "hi": 0.51, "est": -0.54, "p": 0.29, "mde_pp": 1.5},
      {"data": "Path of Legends", "opponents": "humans", "n": 29341, "effect": "slope +0.005 pp per streak step", "p": 0.77, "mde_pp": 0.50},
      {"data": "Seasonal", "opponents": "humans", "n": 9890, "effect": "slope +0.010 pp per step", "p": 0.79, "mde_pp": 1.05},
      {"data": "Seasonal", "opponents": "bots", "n": 1718, "effect": "slope -0.077 pp per step", "p": 0.49, "mde_pp": 3.0}
    ],
    "facts": [
      "Negative values would mean worse matchups after wins. Permutation null with 2,000 within-cell shuffles.",
      "Hard-counter and hard-favourable rates: no streak dependence in any mode.",
      "Stray hits: 3/40 ladder and 1/21 ranked statistics have p < 0.05, about what chance gives; the one ranked hit points the opposite way; none survives a multiple-testing correction.",
      "A trap avoided: the naive within-player regression shows a fake 'counter' effect (z = -2.8), because a win streak exists partly because recent matchups were good. Simulating outcomes with the real opponent decks reproduces it (p = 0.17).",
      "Bot decks are generally weaker than human decks at the same trophies and time (+1.94 pp for the player; hard counters 4.7 pp rarer; hard favourable 5.0 pp more common), but they are not picked against your deck (-0.02 pp, p = 0.63) and the gap doesn't grow after losses."
    ],
    "verdict": "No evidence that matchmaking chooses decks that counter yours on win streaks, or easy decks on losing streaks, in ladder or ranked. The easier games on ladder and seasonal losing streaks come from more bots, not from deck picking."
  },
  "fifty_percent_claim": {
    "reddit": {
      "post": "r/ClashRoyale 'Did Supercell just confirm matchmaking to be rigged??' (2026-08-07)",
      "url": "https://www.reddit.com/r/ClashRoyale/comments/1vi8n6n/did_supercell_just_confirm_matchmaking_to_be/",
      "support_reply": "In Trophy Road, matchmaking is based on your Trophy count. You'll be matched against opponents with a similar Trophy count. If you face someone with more Trophies than you and win, you'll earn more Trophies for that victory. The Clash Royale team is always keeping a close eye on the matchmaking system and will make adjustments if needed.",
      "assessment": "A stock reply that dodges the deck question and never mentions 50%."
    },
    "short": {
      "url": "https://www.youtube.com/shorts/hVjLuSHZ0AM",
      "quote": "Clash Royale matchmaking is not \"rigged\" to make you lose, but it is engineered to maintain ~50% win rates by pairing players based on trophy count, recent win streaks, and sometimes, specific card combinations. While many players report encountering sudden \"hard counters\" after winning, the system is designed to slow progression rather than a malicious, hidden cheat.",
      "assessment": "Unverifiable support message signed 'Mario'; reads like a template; nobody on the dev team has confirmed it."
    },
    "checks": [
      {"part": "Pairs by trophy count", "verdict": "TRUE", "detail": "API data and game files"},
      {"part": "Uses recent win streaks", "verdict": "PARTLY TRUE, through bots", "detail": "After 5+ losses most Trophy Road opponents are bots (players win ~76% vs bots); fewer bots after win streaks. Human opponents barely change (about 1 point higher career win rate after wins). Path of Legends has no bots and no streak effect."},
      {"part": "Uses specific card combinations / hard counters after winning", "verdict": "NOT SEEN", "detail": "Ladder, Path of Legends and Seasonal; minimum detectable shift 0.5-2.4 pp of matchup odds."},
      {"part": "Maintains ~50% win rate", "verdict": "NOT as a hard target", "detail": "Sampled players won 64% on Trophy Road (54% vs humans, 76% vs bots), 53.9% in Path of Legends, 58.9% in Seasonal, 55.2% in Royal Duel."}
    ],
    "win_rates": [
      {"mode": "Trophy Road, all", "pct": 64}, {"mode": "Trophy Road vs humans", "pct": 54}, {"mode": "Trophy Road vs bots", "pct": 76},
      {"mode": "Path of Legends", "pct": 53.9}, {"mode": "Seasonal", "pct": 58.9}, {"mode": "Royal Duel", "pct": 55.2}
    ],
    "likely_explanation": "Bots served after losing streaks cushion losing runs: a retention mechanic, not deck targeting.",
    "limits": "Can't rule out effects smaller than about 1 pp; changes after the data window; behaviour specific to very casual or brand-new accounts."
  },
  "caveats": [
    "Engaged-player sample (clan members and their opponents); clan-sampled players saw more bots (49.5%) than snowball players (43.1%). Sampling is equal per trophy band, so the headline is not a population average.",
    "Reciprocity can't see a hypothetical bot class with persistent logs and realistic profiles.",
    "Battle logs hold only ~25-40 battles; censored streaks are excluded; streaks count ladder battles only.",
    "King Tower level comes from the current profile (an upper bound for older battles).",
    "Card win rates are descriptive and confounded by trophy range and skill.",
    "Seasonal 14k+ ladder: bot share and streaks analysed; the clan check used a 325-opponent sample.",
    "A duplicate crawler ran briefly; the analysis deduplicates battles."
  ],
  "sample": {
    "clans_discovered": 74287, "clans_sampled": 1980, "focal_players": 3631, "focal_with_ladder": 3190,
    "ladder_battles": 67045, "distinct_opponents": 63045, "profiles_fetched": 48827, "opponent_logs_fetched": 19665,
    "pol_battles": "35.6k from 1,618 players across all 7 leagues", "seasonal_battles": "14.1k", "duel_battles": 942,
    "method": "Clan discovery across 262 locations + ~150 common name words; stratified sample of 1,980 clans (<=150 per 10k clan-score band); members active in the last 36 h became candidates in 1,000-trophy bands; snowball sampling from non-bot opponents (capped ~40% per band, referring battle dropped). Battles deduplicated (same time + same pair counted once). Ground truth for bots: reciprocity — a real player's own battle log contains the battle, a bot's doesn't."
  }
};
