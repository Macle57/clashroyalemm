// Every number is copied from the results/ files named beside it. Percentages are shares of battles unless noted.
const study = {
  // claims.txt
  trophies: [
    {band: "0-999", n: 5746, pct: 88.6, lo: 87.8, hi: 89.4},
    {band: "1000-1999", n: 5530, pct: 59.2, lo: 57.9, hi: 60.5},
    {band: "2000-2999", n: 4661, pct: 48.6, lo: 47.1, hi: 50.0},
    {band: "3000-3999", n: 4274, pct: 63.1, lo: 61.7, hi: 64.6},
    {band: "4000-4999", n: 4100, pct: 60.1, lo: 58.6, hi: 61.6},
    {band: "5000-5999", n: 4646, pct: 58.6, lo: 57.2, hi: 60.0},
    {band: "6000-6999", n: 5124, pct: 51.5, lo: 50.1, hi: 52.9},
    {band: "7000-7999", n: 5083, pct: 28.3, lo: 27.1, hi: 29.5},
    {band: "8000-8999", n: 4457, pct: 31.6, lo: 30.2, hi: 32.9},
    {band: "9000-9999", n: 4691, pct: 30.9, lo: 29.6, hi: 32.2},
    {band: "10000-10999", n: 4446, pct: 33.3, lo: 32.0, hi: 34.7},
    {band: "11000-11999", n: 4777, pct: 33.6, lo: 32.3, hi: 35.0},
    {band: "12000-12999", n: 4716, pct: 28.8, lo: 27.5, hi: 30.1},
    {band: "13000-13999", n: 4794, pct: 23.2, lo: 22.0, hi: 24.4}
  ],
  // claims.txt. adjusted = every streak given the same trophy-band mix
  streak: [
    {streak: "W7+", n: 4160, raw: 41.5, lo: 40.0, hi: 43.0, adjusted: 19.8},
    {streak: "W6", n: 1002, raw: 30.4, lo: 27.7, hi: 33.4, adjusted: 23.3},
    {streak: "W5", n: 1615, raw: 30.3, lo: 28.1, hi: 32.6, adjusted: 25.5},
    {streak: "W4", n: 2708, raw: 33.8, lo: 32.0, hi: 35.6, adjusted: 30.8},
    {streak: "W3", n: 4524, raw: 37.2, lo: 35.8, hi: 38.6, adjusted: 35.9},
    {streak: "W2", n: 7606, raw: 42.4, lo: 41.3, hi: 43.5, adjusted: 42.8},
    {streak: "W1", n: 13312, raw: 46.9, lo: 46.1, hi: 47.7, adjusted: 48.9},
    {streak: "L1", n: 13413, raw: 48.2, lo: 47.4, hi: 49.1, adjusted: 50.2},
    {streak: "L2", n: 4945, raw: 57.1, lo: 55.7, hi: 58.5, adjusted: 62.6},
    {streak: "L3", n: 1677, raw: 62.3, lo: 59.9, hi: 64.5, adjusted: 69.1},
    {streak: "L4", n: 675, raw: 68.4, lo: 64.8, hi: 71.8, adjusted: 73.9},
    {streak: "L5", n: 272, raw: 69.9, lo: 64.2, hi: 75.0, adjusted: 74.6},
    {streak: "L6", n: 122, raw: 75.4, lo: 67.1, hi: 82.2, adjusted: 79.0},
    {streak: "L7+", n: 167, raw: 83.2, lo: 76.8, hi: 88.1, adjusted: 85.4}
  ],
  withinPlayer: "Same player: bot share 51.2% after a loss vs 40.9% after a win (2,764 players). Paired difference 10.3 points [9.5, 11.1].",
  // claims.txt
  strength: [
    {bucket: "2+ levels behind", n: 433, raw: 49.2, adjusted: 37.4},
    {bucket: "1.5 behind", n: 1031, raw: 42.8, adjusted: 38.6},
    {bucket: "1 behind", n: 5680, raw: 41.3, adjusted: 39.6},
    {bucket: "Typical", n: 52221, raw: 45.4, adjusted: 46.1},
    {bucket: "1 ahead", n: 4748, raw: 49.8, adjusted: 48.8},
    {bucket: "1.5 ahead", n: 1333, raw: 51.9, adjusted: 52.2},
    {bucket: "2+ levels ahead", n: 1599, raw: 78.0, adjusted: 72.6}
  ],
  // bots.txt
  signals: {
    rows: [
      {signal: "profile returns 404", recall: 0, fpr: 0},
      {signal: "no clan", recall: 100, fpr: 54.5},
      {signal: "no Years Played badge", recall: 100, fpr: 31.8},
      {signal: "Team Player achievement = 0 (never in a clan)", recall: 100, fpr: 25.9},
      {signal: "donations > 0 but never in a clan", recall: 97.4, fpr: 0.1},
      {signal: "XP level at the minimum for its King Tower level", recall: 100, fpr: 3.1},
      {signal: "win rate < 40%", recall: 72.5, fpr: 0.2},
      {signal: ">2000 battles but 0 clan cards and 0 war wins", recall: 88.6, fpr: 28.4},
      {signal: "legacyTrophyRoadHighScore missing", recall: 100, fpr: 62.4},
      {signal: "tournamentBattleCount = 0", recall: 99.0, fpr: 62.1},
      {signal: "starPoints absent (API only)", recall: 100, fpr: 0.1},
      {signal: "totalExpPoints = 0", recall: 100, fpr: 25.1},
      {signal: "tag id >= 20.3e9 (recent account)", recall: 99.1, fpr: 36.6},
      {signal: "generated name (prefix + Word)", recall: 16.0, fpr: 0.4},
      {signal: "decoration glyph at end of name", recall: 8.1, fpr: 0.4},
      {signal: "own log < 25 entries, all within 24 h", recall: 73.2, fpr: 0.0},
      {signal: "FINGERPRINT: never in a clan + no Years Played badge + XP at KT minimum + no clan", recall: 100, fpr: 0.1}
    ],
    reference: "0 of 400 Path of Legends top-1000 players and 0 of 600 clan elders with donations were flagged.",
    agreement: "Final classifier agrees with ground truth on 99.97% of 15,845 battles. Logistic regression on all profile signals: CV AUC 0.9997, no better than the rule.",
    decay: "A bot's own battle log keeps the battle 44% of the time under 1 h, 10% at 1-2 h, 3% at 4-8 h, 0.9% at 8-24 h, ~0% after a day. Humans: 100% at every age."
  },
  // REPORT.md section 2.6, from bots.txt
  recipe: [
    "Opponent shows a clan → human.",
    "No clan but has a Years Played badge → human.",
    "Otherwise, XP level exactly the minimum for its King Tower level → bot (99.9% precision, 100% recall, 0.1% false positives). Without this step (no clan + no badge only): 90% precision, 22.5% of clanless humans flagged.",
    "RoyaleAPI confirmations: donations > 0 without the Team Player achievement (97% recall, 0.1% FPR), or a win rate under 45% over thousands of battles (85% recall, 0.1% FPR).",
    "Don't use the battle-log check on battles less than ~4 h old."
  ],
  // ranked_bots.txt; Trophy Road from claims.txt
  modes: [
    {mode: "Trophy Road", n: 67045, pct: 46.2, ci: "45.9–46.6%"},
    {mode: "Seasonal Trophy Road (14k+)", n: 14140, pct: 14.4, ci: "13.8–15.0%"},
    {mode: "Path of Legends", n: 34152, pct: 0, ci: "0–0.011%"},
    {mode: "Royal Duel", n: 869, pct: 0, ci: "0–0.42%"}
  ],
  leagues: [4476, 4756, 6661, 6697, 4141, 3788, 3633],
  // site_numbers.txt section 5: card levels within 0.5
  pairs: [
    {winner: "Electro Giant", loser: "Elixir Golem", pct: 69.0, n: 116, lo: 60.1, hi: 76.7},
    {winner: "Royal Recruits", loser: "X-Bow", pct: 65.9, n: 88, lo: 55.5, hi: 75.0},
    {winner: "Bridge Spam", loser: "Goblin Drill", pct: 63.2, n: 155, lo: 55.4, hi: 70.4},
    {winner: "Goblin Drill", loser: "Hog Cycle", pct: 63.1, n: 168, lo: 55.6, hi: 70.0},
    {winner: "Golem", loser: "Mega Knight", pct: 59.3, n: 359, lo: 54.2, hi: 64.3}
  ],
  // matchup_model.txt
  model: [
    {model: "Card levels only", loss: 0.4395, auc: 0.870},
    {model: "+ known counter rules", loss: 0.4389, auc: 0.871},
    {model: "+ deck types", loss: 0.4356, auc: 0.874},
    {model: "+ cards and card-vs-card pairs", loss: 0.4226, auc: 0.883}
  ],
  // site_numbers.txt section 3: hard counters met, and expected if pairing ignores the streak
  counters: {
    "Path of Legends": [
      {streak: "W5+", n: 1336, met: 13.2, expected: 13.1}, {streak: "W4", n: 1074, met: 13.1, expected: 13.3},
      {streak: "W3", n: 2018, met: 12.9, expected: 13.8}, {streak: "W2", n: 3897, met: 14.8, expected: 14.0},
      {streak: "W1", n: 7385, met: 14.0, expected: 14.0}, {streak: "L1", n: 7355, met: 14.2, expected: 14.2},
      {streak: "L2", n: 3238, met: 15.0, expected: 14.6}, {streak: "L3", n: 1475, met: 14.8, expected: 15.3},
      {streak: "L4", n: 725, met: 13.8, expected: 16.4}, {streak: "L5+", n: 838, met: 16.8, expected: 16.7}
    ],
    "Trophy Road": [
      {streak: "W5+", n: 3772, met: 18.8, expected: 18.2}, {streak: "W4", n: 1608, met: 21.2, expected: 22.1},
      {streak: "W3", n: 2554, met: 22.6, expected: 23.1}, {streak: "W2", n: 3941, met: 22.9, expected: 23.8},
      {streak: "W1", n: 6375, met: 23.3, expected: 23.5}, {streak: "L1", n: 6246, met: 23.4, expected: 23.2},
      {streak: "L2", n: 1945, met: 21.7, expected: 24.6}, {streak: "L3", n: 589, met: 23.1, expected: 25.0},
      {streak: "L4", n: 197, met: 24.9, expected: 23.4}, {streak: "L5+", n: 133, met: 24.8, expected: 24.6}
    ]
  },
  // matchup_streak.txt, matchup_ranked.txt
  tests: [
    {mode: "Trophy Road", opponents: "humans", n: 27360, effect: "W5+ minus L5+: −0.79 pp [−2.35, +0.77]", p: 0.36, mde: "2.4"},
    {mode: "Trophy Road", opponents: "bots", n: 22840, effect: "W5+ minus L5+: −0.54 pp [−1.59, +0.51]", p: 0.29, mde: "1.5"},
    {mode: "Path of Legends", opponents: "humans", n: 29341, effect: "+0.005 pp per streak step", p: 0.77, mde: "0.50"},
    {mode: "Seasonal", opponents: "humans", n: 9890, effect: "+0.010 pp per streak step", p: 0.79, mde: "1.05"},
    {mode: "Seasonal", opponents: "bots", n: 1718, effect: "−0.077 pp per streak step", p: 0.49, mde: "3.0"}
  ],
  // site_numbers.txt section 4: opponent level minus own, compared with the same player's battles after 1 win
  levels: [
    {streak: "W5+", pol: 0.018, road: 0.036}, {streak: "W3-4", pol: 0.002, road: 0.006}, {streak: "W2", pol: 0.004, road: 0.019},
    {streak: "W1", pol: 0, road: 0}, {streak: "L1", pol: 0.003, road: 0.015}, {streak: "L2", pol: 0.004, road: -0.172},
    {streak: "L3-4", pol: 0.006, road: -0.156}, {streak: "L5+", pol: 0.023, road: -0.125}
  ],
  // REPORT.md section 5; the test limits from matchup_streak.txt and matchup_ranked.txt
  caveats: [
    "This is a sample of engaged players (clan members and their opponents). Clan-sampled players saw more bots (49.5%) than players found through their opponents (43.1%). I sampled each trophy range equally, so 46% is not the average for the whole playerbase.",
    "If there's some other type of bot that keeps a real battle log and a realistic profile, this method can't see it.",
    "Battle logs only hold about 25 to 40 battles, so streaks that started before the log are left out. Trophy Road streaks only count Trophy Road battles.",
    "A very small effect could still hide. The smallest shift I could reliably catch from a losing streak to a winning one is 0.5 points of win chance in Path of Legends and 2.4 on Trophy Road.",
    "It can't cover changes made after December 11, 2026, or anything specific to very casual or brand-new accounts."
  ]
}
