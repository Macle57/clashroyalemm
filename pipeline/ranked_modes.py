"""Inventory of battle modes in the raw cache: every distinct (type, gameMode.name, gameMode.id,
leagueNumber present?, isLadderTournament, deckSelection) combination with counts.

Writes results/ranked_modes.txt. Reads only the cache (no network).
"""
import os, sys, sqlite3, json, zlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crapi import DATA_DIR, RES_DIR, _load

DB = os.path.join(DATA_DIR, "cache.sqlite")
OUT = os.path.join(RES_DIR, "ranked_modes.txt")

def key(b):
    gm = b.get("gameMode") or {}
    t0 = (b.get("team") or [{}])[0]
    return (b.get("type"), gm.get("name"), gm.get("id"), b.get("deckSelection"),
            b.get("isLadderTournament"), "leagueNumber" in b, len(b.get("team") or []),
            "startingTrophies" in t0, "trophyChange" in t0, "globalRank" in t0)

def main():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    cnt = collections.Counter(); logs = collections.Counter(); seen = set()
    examples = {}
    leagues = collections.Counter()
    extra_keys = collections.defaultdict(set)
    nlogs = 0
    for path, body in con.execute("SELECT path, body FROM resp WHERE path LIKE '%/battlelog' AND status=200"):
        j = _load(body)
        if not isinstance(j, list):
            continue
        nlogs += 1
        kinds = set()
        for b in j:
            k = key(b)
            t0 = b["team"][0]; o0 = b["opponent"][0]
            bk = (b["battleTime"], tuple(sorted([t0["tag"], o0["tag"]])))
            if bk in seen:
                continue
            seen.add(bk)
            cnt[k] += 1; kinds.add(k)
            if k not in examples:
                examples[k] = {kk: v for kk, v in b.items() if kk not in ("team", "opponent")}
                examples[k]["team0_keys"] = sorted(t0.keys())
            if "leagueNumber" in b:
                leagues[(k[0], k[1], b.get("leagueNumber"))] += 1
            extra_keys[k] |= set(b.keys())
        for k in kinds:
            logs[k] += 1
    L = ["# Battle-mode inventory of the raw cache", "",
         "%d battle logs (status 200), %d unique battles (same time + same pair of tags counted once)" % (nlogs, len(seen)), "",
         "count | logs containing | type | gameMode.name | gameMode.id | deckSelection | isLadderTournament | has leagueNumber | team size | has startingTrophies | has trophyChange | has globalRank"]
    for k, n in cnt.most_common():
        L.append("%7d | %6d | %s" % (n, logs[k], " | ".join(str(x) for x in k)))
    L += ["", "## leagueNumber distribution"]
    for k, n in sorted(leagues.items(), key=lambda x: (str(x[0][0]), str(x[0][1]), x[0][2] or 0)):
        L.append("%s %s league=%s: %d" % (k[0], k[1], k[2], n))
    L += ["", "## example top-level fields per combination"]
    for k, n in cnt.most_common():
        L.append(str(k[:3]) + " -> " + json.dumps(examples[k], ensure_ascii=False)[:600])
    open(OUT, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L[:80]))

if __name__ == "__main__":
    main()
