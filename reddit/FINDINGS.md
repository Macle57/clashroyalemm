# The "Supercell confirmed 50%" check

Source: Reddit "Did Supercell just confirm matchmaking to be rigged??" (r/ClashRoyale, u/ZapeRizz, 2026-08-07, score 0, 13 comments)
URL: https://www.reddit.com/r/ClashRoyale/comments/1vi8n6n/did_supercell_just_confirm_matchmaking_to_be/

The question the poster asked support: "besides the fact that players match against other players with similar medals/trophies/skill, are the opponents we face 100% random regarding their decks?"

Support reply ("Robert from Supercell", 28 Jul 2026): "In Trophy Road, matchmaking is based on your Trophy count. You'll be matched against opponents with a similar Trophy count. If you face someone with more Trophies than you and win, you'll earn more Trophies for that victory. The Clash Royale team is always keeping a close eye on the matchmaking system and will make adjustments if needed."
- This is a stock reply that dodges the deck question and says nothing about 50%.
- Top comments: support agents are third-party contractors with no access to the algorithm; "adjustments" means changes to the system, not to individual matches.

The "50%" claim comes from a Jynxzi YouTube Short linked in the comments (https://www.youtube.com/shorts/hVjLuSHZ0AM). It shows a support message signed "Mario":
"Clash Royale matchmaking is not "rigged" to make you lose, but it is engineered to maintain ~50% win rates by pairing players based on trophy count, recent win streaks, and sometimes, specific card combinations. While many players report encountering sudden "hard counters" after winning, the system is designed to slow progression rather than a malicious, hidden cheat."
- Source: the screenshot was posted on X by @Dcmat on 2026-03-09 (https://x.com/Dcmat/status/2031116000590971123), with the same red underlines as in the Short.
- Emilia (@emilia_royale, Clash Royale Community Manager) replied on 2026-03-10: "I can confirm that the answer provided in this case by support was incorrect, and we're taking the proper actions on our side to prevent it from happening again!" (https://x.com/emilia_royale/status/2031283329094258790)
- So the message appears to be a real support answer, but Supercell says its content is wrong.

Checked against our data:
- Pairs by trophy count: TRUE (also in the game files).
- Uses recent win streaks: PARTLY TRUE, but through bots. After 5+ losses most Trophy Road opponents are bots (players win ~76% vs bots); after win streaks there are fewer bots. Human opponents barely change after wins; after 2 or more losses their cards average about 0.16 levels lower (`results/site_numbers.txt`). Path of Legends has no bots and no streak effect.
- Uses specific card combinations / hard counters after winning: NOT SEEN in ladder, Path of Legends or Seasonal. The minimum detectable shift was 0.5–2.4 pp of matchup odds.
- Maintains ~50% win rate: NOT as a hard target. Sampled players won 64% on Trophy Road (54% vs humans, 76% vs bots), 53.9% in Path of Legends, 58.9% in Seasonal and 55.2% in Royal Duel. The sample leans toward active, climbing players and the period right after the Dec 7 season reset.
- What probably feels like "50% engineering": bots served after losing streaks cushion losing runs. That is a retention mechanic, not deck targeting.

Limits of our study:
- It can't rule out effects smaller than about 1 pp.
- Changes after our data window (mostly Dec 4–11, 2026).
- Behaviour specific to very casual or brand-new accounts.
