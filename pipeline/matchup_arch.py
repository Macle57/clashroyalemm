"""Deck -> archetype rules, and the expert (rule-based) counter knowledge.

Everything here is hand-written Clash Royale matchup logic; nothing is fitted to the data.
`archetype(cards)` takes a list of card names (8) and returns one label.
The rules are applied in order; the first that matches wins (so a Golem deck that also
runs Balloon is "Golem", a Giant deck with Balloon is "Giant Beatdown").
"""

# ---------------------------------------------------------------- card groups
BAIT = {"Princess", "Goblin Gang", "Dart Goblin", "Skeleton Barrel", "Rascals", "Spear Goblins",
        "Goblin Hut", "Skeleton Army", "Minion Horde", "Bats", "Goblins", "Fire Spirit", "Wall Breakers"}
BRIDGE = {"Battle Ram", "Bandit", "Royal Ghost", "Dark Prince", "Prince", "Magic Archer",
          "Electro Wizard", "Lumberjack", "Ram Rider", "Boss Bandit"}
SPLASH_TROOP = {"Bowler", "Baby Dragon", "Ice Wizard", "Executioner", "Valkyrie", "Dark Prince", "Wizard"}
SPLASH_SPELL = {"Poison", "Tornado"}

# Order matters. Each rule: (label, predicate(set_of_cards, avg_elixir)).
def _rules():
    R = []
    add = lambda name, f: R.append((name, f))
    add("Lava/Balloon", lambda s, e: "Lava Hound" in s)
    add("Golem", lambda s, e: "Golem" in s)
    add("Elixir Golem", lambda s, e: "Elixir Golem" in s)
    add("X-Bow", lambda s, e: "X-Bow" in s)
    add("Mortar", lambda s, e: "Mortar" in s)
    add("Splashyard", lambda s, e: "Graveyard" in s and bool(s & SPLASH_SPELL) and bool(s & SPLASH_TROOP))
    add("Graveyard", lambda s, e: "Graveyard" in s)
    add("Royal Giant", lambda s, e: "Royal Giant" in s)
    add("Electro Giant", lambda s, e: "Electro Giant" in s)
    add("Giant Beatdown", lambda s, e: bool(s & {"Giant", "Goblin Giant", "Rune Giant"}))
    add("Lava/Balloon", lambda s, e: "Balloon" in s)
    add("Royal Hogs", lambda s, e: "Royal Hogs" in s)
    add("Goblin Drill", lambda s, e: "Goblin Drill" in s)
    add("Ram Rider", lambda s, e: "Ram Rider" in s)
    add("Hybrid", lambda s, e: "Hog Rider" in s and bool(s & {"Goblin Barrel", "Miner", "Mega Knight", "Battle Ram", "P.E.K.K.A"}))
    add("Hog Cycle", lambda s, e: "Hog Rider" in s and e <= 3.4)
    add("Hog Midrange", lambda s, e: "Hog Rider" in s)
    add("Pekka Bridge Spam", lambda s, e: "P.E.K.K.A" in s and len(s & BRIDGE) >= 1)
    add("Mega Knight", lambda s, e: "Mega Knight" in s)
    add("Log Bait", lambda s, e: "Goblin Barrel" in s and len(s & BAIT) >= 1)
    add("Miner Control", lambda s, e: "Miner" in s)
    add("Bridge Spam", lambda s, e: "Battle Ram" in s or len(s & BRIDGE) >= 2)
    add("Pekka", lambda s, e: "P.E.K.K.A" in s)
    add("Sparky", lambda s, e: "Sparky" in s)
    add("Three Musketeers", lambda s, e: "Three Musketeers" in s)
    add("Hybrid", lambda s, e: bool(s & {"Goblin Barrel", "Wall Breakers", "Skeleton Barrel", "Goblinstein",
                                         "Goblin Machine", "Electro Giant", "Elixir Collector"}))
    add("Undefined (no win condition)", lambda s, e: True)
    return R

RULES = _rules()

# Card elixir costs are taken from the battle (avg elixir is passed in); default when unknown.
def archetype(cards, avg_elixir=3.8):
    s = set(cards)
    for name, f in RULES:
        if f(s, avg_elixir):
            return name
    return "Undefined (no win condition)"

RULES_TEXT = """Archetype rules (first match wins; s = set of the 8 card names, e = average elixir):
 1. Lava/Balloon      : Lava Hound in deck
 2. Golem             : Golem
 3. Elixir Golem      : Elixir Golem
 4. X-Bow             : X-Bow
 5. Mortar            : Mortar
 6. Splashyard        : Graveyard + (Poison or Tornado) + a splash troop (Bowler, Baby Dragon, Ice Wizard, Executioner, Valkyrie, Dark Prince, Wizard)
 7. Graveyard         : Graveyard (otherwise)
 8. Royal Giant       : Royal Giant
 9. Electro Giant     : Electro Giant
10. Giant Beatdown    : Giant, Goblin Giant or Rune Giant (Giant+Balloon lands here)
11. Lava/Balloon      : Balloon (no tank above)
12. Royal Hogs        : Royal Hogs
13. Goblin Drill      : Goblin Drill
14. Ram Rider         : Ram Rider
15. Hybrid            : Hog Rider + any of (Goblin Barrel, Miner, Mega Knight, Battle Ram, P.E.K.K.A)
16. Hog Cycle         : Hog Rider and e <= 3.4
17. Hog Midrange      : Hog Rider and e > 3.4
18. Pekka Bridge Spam : P.E.K.K.A + >=1 bridge card (Battle Ram, Bandit, Royal Ghost, Dark Prince, Prince, Magic Archer, Electro Wizard, Lumberjack, Ram Rider, Boss Bandit)
19. Mega Knight       : Mega Knight (no win condition above; MK+Goblin Barrel lands here)
20. Log Bait          : Goblin Barrel + >=1 bait card (Princess, Goblin Gang, Dart Goblin, Skeleton Barrel, Rascals, Spear Goblins, Goblin Hut, Skeleton Army, Minion Horde, Bats, Goblins, Fire Spirit, Wall Breakers)
21. Miner Control     : Miner
22. Bridge Spam       : Battle Ram, or >=2 bridge cards
23. Pekka             : P.E.K.K.A (no bridge support)
24. Sparky            : Sparky
25. Three Musketeers  : Three Musketeers
26. Hybrid            : any of Goblin Barrel, Wall Breakers, Skeleton Barrel, Goblinstein, Goblin Machine, Elixir Collector
27. Undefined         : nothing above (troop piles with no building-targeting / chip win condition)
Rare archetypes (<300 decks in the data) are merged into "Other" before fitting."""

# ---------------------------------------------------------------- expert counter knowledge
BUILDINGS = {"Cannon", "Tesla", "Inferno Tower", "Bomb Tower", "Goblin Cage", "Tombstone", "Goblin Hut",
             "Furnace", "Barbarian Hut", "Elixir Collector"}
DEF_BUILDINGS = {"Cannon", "Tesla", "Inferno Tower", "Bomb Tower", "Goblin Cage", "Tombstone"}
TANK_KILLERS = {"Inferno Tower", "Inferno Dragon", "P.E.K.K.A", "Mini P.E.K.K.A", "Hunter", "Mighty Miner"}
HEAVY_AA = {"Musketeer", "Executioner", "Inferno Dragon", "Inferno Tower", "Wizard", "Electro Dragon", "Tesla",
            "Minion Horde", "Hunter", "Archer Queen", "Mega Minion", "Phoenix", "Firecracker", "Magic Archer",
            "Baby Dragon", "Electro Wizard", "Witch", "Archers", "Dart Goblin", "Minions", "Bats"}
SMALL_SPELLS = {"The Log", "Arrows", "Zap", "Barbarian Barrel", "Giant Snowball", "Royal Delivery", "Tornado",
                "Poison", "Goblin Curse", "Vines", "Void", "Earthquake"}
GY_COUNTERS = {"Poison", "Arrows", "Valkyrie", "Baby Dragon", "Wizard", "Executioner", "Bowler", "Dark Prince",
               "Ice Wizard", "Mega Knight", "Bomber", "Tornado"}
SPLASH_GROUND = {"Valkyrie", "Bowler", "Executioner", "Mega Knight", "Dark Prince", "Baby Dragon", "Wizard",
                 "Bomber", "Bomb Tower", "Earthquake", "Arrows", "The Log", "Barbarian Barrel", "Fireball"}
SWARMS = {"Skeleton Army", "Guards", "Goblin Gang", "Minion Horde", "Barbarians", "Goblins", "Skeletons"}
SIEGE_KILLERS = {"Earthquake", "Rocket", "Lightning", "Golem", "Giant", "Royal Giant", "Electro Giant",
                 "Goblin Giant", "Lava Hound", "Elixir Golem", "Miner", "Rune Giant"}
SPARKY_COUNTERS = {"Zap", "Electro Wizard", "Electro Spirit", "Lightning", "Rocket", "Electro Dragon", "Freeze",
                   "Zappies", "Giant Snowball", "Royal Delivery"}
MUSK_COUNTERS = {"Fireball", "Lightning", "Poison", "Rocket", "Valkyrie", "Executioner", "Bowler", "Mega Knight"}

# For each archetype: the set of opponent cards that counter it (expert list).
ARCH_COUNTERS = {
    "Lava/Balloon": HEAVY_AA,
    "Golem": TANK_KILLERS | DEF_BUILDINGS,
    "Elixir Golem": TANK_KILLERS | DEF_BUILDINGS,
    "Giant Beatdown": TANK_KILLERS | DEF_BUILDINGS,
    "Electro Giant": TANK_KILLERS | DEF_BUILDINGS,
    "Royal Giant": TANK_KILLERS | DEF_BUILDINGS,
    "X-Bow": SIEGE_KILLERS,
    "Mortar": SIEGE_KILLERS,
    "Graveyard": GY_COUNTERS,
    "Splashyard": GY_COUNTERS,
    "Log Bait": SMALL_SPELLS,
    "Hybrid": DEF_BUILDINGS | SMALL_SPELLS,
    "Hog Cycle": DEF_BUILDINGS | {"Mini P.E.K.K.A", "P.E.K.K.A", "Mighty Miner", "Tornado", "Fisherman", "Hunter"},
    "Hog Midrange": DEF_BUILDINGS | {"Mini P.E.K.K.A", "P.E.K.K.A", "Mighty Miner", "Tornado", "Fisherman", "Hunter"},
    "Ram Rider": DEF_BUILDINGS | {"Mini P.E.K.K.A", "P.E.K.K.A", "Inferno Dragon"} | SWARMS,
    "Royal Hogs": SPLASH_GROUND | DEF_BUILDINGS,
    "Goblin Drill": SPLASH_GROUND | {"Bomb Tower"},
    "Pekka Bridge Spam": SWARMS | DEF_BUILDINGS | {"Inferno Tower", "Inferno Dragon"},
    "Bridge Spam": SWARMS | DEF_BUILDINGS,
    "Pekka": SWARMS | {"Inferno Tower", "Inferno Dragon"} | {"Minions", "Bats", "Mega Minion"},
    "Mega Knight": TANK_KILLERS | SWARMS - {"Skeleton Army", "Goblins", "Skeletons", "Goblin Gang", "Barbarians"},
    "Miner Control": {"Knight", "Valkyrie", "Guards", "Skeletons", "Bats", "Mini P.E.K.K.A", "Royal Ghost"},
    "Sparky": SPARKY_COUNTERS,
    "Three Musketeers": MUSK_COUNTERS,
}

HEAVY_BEATDOWN = {"Golem", "Giant Beatdown", "Lava/Balloon", "Elixir Golem", "Electro Giant"}
SIEGE = {"X-Bow", "Mortar"}
BRIDGE_SPAM = {"Pekka Bridge Spam", "Bridge Spam", "Royal Hogs", "Ram Rider"}

def archetype_prior(a, b):
    """Expert prior, in logit units, for archetype a vs archetype b (positive = a favoured)."""
    def one(x, y):
        v = 0.0
        if x in SIEGE and y in HEAVY_BEATDOWN: v -= 1.0      # siege weak to heavy beatdown
        if x in SIEGE and y in BRIDGE_SPAM: v += 1.0         # siege good vs bridge spam
        if x == "Golem" and y in {"Pekka Bridge Spam", "Pekka"}: v -= 1.0  # Golem weak to Pekka / pressure
        if x in {"Graveyard", "Splashyard"} and y in {"Splashyard"}: v -= 0.0
        if x == "Log Bait" and y in {"Log Bait", "Miner Control"}: v -= 0.0
        return v
    return one(a, b) - one(b, a)

def n_counters(arch, opp_cards):
    """Count of opponent cards that hard-counter this archetype's win condition (capped at 4)."""
    cs = ARCH_COUNTERS.get(arch)
    if not cs:
        return 0
    n = len(set(opp_cards) & cs)
    if arch == "Lava/Balloon":
        # heavy air defence: count only beyond 2 anti-air cards (most decks have 1-2)
        n = max(0, n - 2)
    if arch == "Log Bait":
        n = max(0, n - 1)  # one small spell is normal; "multiple" small spells counter bait
    if arch in {"Graveyard", "Splashyard"} and "Poison" in opp_cards:
        n += 1  # Poison is the hard counter
    return min(n, 4)

def rule_score(f_arch, f_cards, o_arch, o_cards):
    """Opponent's expected advantage under expert rules (positive = opponent favoured).
    = (#opp cards countering my win condition) - (#my cards countering theirs) + archetype prior (opp vs me)."""
    return (n_counters(f_arch, o_cards) - n_counters(o_arch, f_cards)) + archetype_prior(o_arch, f_arch)
