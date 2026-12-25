"""Fetch 'clearly real' reference accounts for false-positive estimates.

  - Path of Legends global leaderboard players (top 1000, sample 400)
  - long-standing clan members: elders/co-leaders/leaders with donations > 0 in the sampled clans (sample 600)
Writes data/reference.sqlite table ref(tag, source).
"""
import os, random, sqlite3, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crapi import Client, enc_tag, DATA_DIR

def main():
    c = Client(rate=float(os.environ.get("CR_RATE", "9.0")))
    rng = random.Random(11)
    st = sqlite3.connect(os.path.join(DATA_DIR, "crawl.sqlite"))
    ref = sqlite3.connect(os.path.join(DATA_DIR, "reference.sqlite"))
    ref.execute("CREATE TABLE IF NOT EXISTS ref(tag TEXT PRIMARY KEY, source TEXT)")
    s, j = c.get("/locations/global/pathoflegend/players?limit=1000")
    pol = [x["tag"] for x in (j or {}).get("items", [])]
    rng.shuffle(pol)
    for t in pol[:400]:
        ref.execute("INSERT OR IGNORE INTO ref VALUES (?, 'pol_top1000')", (t,))
    clan_tags = [r[0] for r in st.execute("SELECT tag FROM clans_sampled WHERE done=1")]
    cands = []
    for ct in clan_tags:
        r = c.cached("/clans/%s/members" % enc_tag(ct))
        for m in ((r[1] or {}).get("items", []) if r else []):
            if m.get("role") in ("elder", "coLeader", "leader") and (m.get("donations") or 0) > 0:
                cands.append(m["tag"])
    rng.shuffle(cands)
    for t in cands[:600]:
        ref.execute("INSERT OR IGNORE INTO ref VALUES (?, 'clan_elder_donor')", (t,))
    ref.commit()
    tags = [r[0] for r in ref.execute("SELECT tag FROM ref")]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda t: c.player(t), tags))
    print("reference profiles:", len(tags), "net", c.n_net)

if __name__ == "__main__":
    main()
