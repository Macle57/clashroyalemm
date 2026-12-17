"""Crawler for the ranked / competitive modes (Path of Legends, Seasonal Trophy Road 14k+, Royal Duel).

Reuses crapi.Client and the shared cache (data/cache.sqlite). Crawl state, including how each focal
player entered the sample, lives in data/ranked_crawl.sqlite.

Seeds
  pol_lb       PoL leaderboards (global + country), all league 7 (Elo league)
  clan_member  members of the clan sample from the ladder crawl (data/crawl.sqlite candidates, >= 8k trophies)
  snowball     opponents met in PoL / seasonal / Royal Duel battles who do not match the bot fingerprint

Focal choice: the PoL league (1..7) with the largest battle deficit is served first, from snowball candidates
met in that league (or leaderboard players for league 7), else a random clan member. Seasonal ladder
battles are collected from the same players; when the seasonal count lags, seasonal-snowball candidates are used.

Opponents (one per battle in a ranked mode):
  no clan shown -> profile always, battle log with prob P_LOG_NOCLAN
  clan shown    -> profile with prob P_PROF_CLAN, battle log with prob P_LOG_CLAN
Cached opponent logs fetched before the battle (+1 h) are refetched under an alias cache key ("#r2"), so the
ladder analysis' cached responses are never overwritten.

Usage: python ranked_crawl.py seed | run [--rate 4.5] [--workers 6] [--max-net 60000]
Stop: create data/STOP_RANKED.
"""
import argparse, os, random, sqlite3, sys, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crapi import Client, enc_tag, DATA_DIR, LOG_DIR
from crawl import looks_bot

STATE = os.path.join(DATA_DIR, "ranked_crawl.sqlite")
OLD_STATE = os.path.join(DATA_DIR, "crawl.sqlite")
LOG = os.path.join(LOG_DIR, "ranked_crawl.log")
STOP = os.path.join(DATA_DIR, "STOP_RANKED")

P_LOG_NOCLAN = {"pol": 0.15, "seasonal": 1.0, "duel": 0.3}  # PoL lowered from 0.6 at 17:30 to save requests
P_PROF_CLAN = {"pol": 0.15, "seasonal": 0.35, "duel": 0.25}  # PoL lowered from 0.35 at 17:30
P_LOG_CLAN = {"pol": 0.05, "seasonal": 0.25, "duel": 0.08}  # PoL lowered from 0.15 at 17:30
P_PROF_NOCLAN = {"pol": 0.5, "seasonal": 1.0, "duel": 0.5}  # added 18:26: PoL clanless profiles sampled at 50% (0 bots in 7.3k labelled PoL battles so far); was 1.0
# 18:26: PoL rates lowered again (log no-clan 0.3->0.15, profile clan 0.25->0.15, log clan 0.08->0.05) to reach more focal players

_loglock = threading.Lock()
def log(*a):
    msg = datetime.now().strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    with _loglock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
        try:
            print(msg, flush=True)
        except Exception:
            pass

def parse_t(s):
    return datetime.strptime(s[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp()

def mode_of(b):
    t = b.get("type"); gm = (b.get("gameMode") or {}).get("name")
    if t == "pathOfLegend":
        return "pol"
    if t == "trail" and gm == "Ladder":
        return "seasonal"
    if t == "competitiveDuel":
        return "duel"
    return None

def sdb():
    con = sqlite3.connect(STATE, timeout=60, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS candidates(tag TEXT PRIMARY KEY, entry TEXT, detail TEXT, stratum TEXT, added REAL);
    CREATE TABLE IF NOT EXISTS focal(tag TEXT PRIMARY KEY, entry TEXT, detail TEXT, stratum TEXT,
        status INT, pol_league_now INT, pol_rating_now INT, trophies INT, seasonal_trophies INT,
        n_pol INT, n_seasonal INT, n_duel INT, log_key TEXT, prof_key TEXT, done_at REAL);
    CREATE TABLE IF NOT EXISTS opp(tag TEXT PRIMARY KEY, first_focal TEXT, first_mode TEXT, clan_shown INT,
        prof_key TEXT, prof_status INT, log_key TEXT, log_status INT, fetched_at REAL);
    CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
    """)
    con.commit()
    return con

# ---------------------------------------------------------------- seed
def cmd_seed(c, con, n_countries=40):
    now = time.time()
    s, lb = c.get("/locations/global/pathoflegend/players?limit=1000")
    n = 0
    for it in (lb or {}).get("items", []):
        con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?)",
                    (it["tag"], "pol_lb", "global rank=%s elo=%s" % (it.get("rank"), it.get("eloRating")), "pol7", now)); n += 1
    s, locs = c.get("/locations?limit=300")
    countries = [L for L in locs["items"] if L.get("isCountry")]
    # countries with the most clans in the ladder crawl's clan discovery are a proxy for player population
    old = sqlite3.connect(OLD_STATE)
    pop = dict(old.execute("SELECT location, count(*) FROM clans_found GROUP BY location").fetchall())
    countries.sort(key=lambda L: -pop.get(L["name"], 0))
    for L in countries[:n_countries]:
        s, j = c.get("/locations/%d/pathoflegend/players?limit=100" % L["id"])
        for it in (j or {}).get("items", []):
            con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?)",
                        (it["tag"], "pol_lb", "loc=%s rank=%s elo=%s" % (L["name"], it.get("rank"), it.get("eloRating")), "pol7", now)); n += 1
    # clan members from the ladder crawl's stratified clan sample (seen within 36 h of that crawl)
    m = 0
    for tag, tr, detail in old.execute("SELECT tag, trophies, detail FROM candidates WHERE entry='clan_member' AND trophies >= 8000"):
        con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?)",
                    (tag, "clan_member", "%s trophies=%d" % (detail, tr), "clan", now)); m += 1
    con.commit()
    log("seed: %d leaderboard rows, %d clan members" % (n, m))
    for r in con.execute("SELECT entry, stratum, count(*) FROM candidates GROUP BY 1, 2"):
        log("  ", r)

# ---------------------------------------------------------------- run
class Runner:
    def __init__(self, c, con, workers, target_league, target_seasonal, max_net, lb_cap):
        self.c, self.con = c, con
        self.workers = workers
        self.target_league = target_league
        self.target_seasonal = target_seasonal
        self.max_net = max_net
        self.lb_cap = lb_cap
        self.lock = threading.Lock()
        self.rng = random.Random(11)
        self.inflight = set()
        self.pol = {L: 0 for L in range(1, 8)}
        self.seasonal = 0
        self.n_focal = 0
        self.entry_n = {}
        self.opp_done = set(r[0] for r in con.execute("SELECT tag FROM opp"))
        for tag, entry, npol, nsea in con.execute("SELECT tag, entry, n_pol, n_seasonal FROM focal"):
            self.n_focal += 1; self.entry_n[entry] = self.entry_n.get(entry, 0) + 1
            self.seasonal += nsea or 0
        for L, n in con.execute("SELECT k, v FROM kv WHERE k LIKE 'pol_league_%'"):
            self.pol[int(L.split("_")[-1])] = int(n)
        self.empty = {}

    def save_counts(self):
        for L, n in self.pol.items():
            self.con.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", ("pol_league_%d" % L, str(n)))

    def _take(self, where, args=()):
        rows = self.con.execute("SELECT tag, entry, detail, stratum FROM candidates WHERE %s "
                                "AND tag NOT IN (SELECT tag FROM focal) ORDER BY random() LIMIT 30" % where, args).fetchall()
        rows = [r for r in rows if r[0] not in self.inflight]
        return rows[0] if rows else None

    def pick(self):
        with self.lock:
            if self.c.n_net >= self.max_net:
                return None
            # PoL league deficits
            order = sorted(range(1, 8), key=lambda L: self.pol[L] / self.target_league)
            need_pol = [L for L in order if self.pol[L] < self.target_league]
            need_sea = self.seasonal < self.target_seasonal
            if not need_pol and not need_sea:
                return None
            # round robin: every 3rd pick serves the seasonal ladder; otherwise the most under-filled PoL league
            # gets a snowball candidate met in that league, then (leagues 5-7) a leaderboard player, then a clan member
            self.k = getattr(self, "k", 0) + 1
            choices = []
            if need_sea and self.k % 3 == 0:
                choices.append(("stratum='seasonal' AND entry='snowball'", ()))
            for L in need_pol:
                choices.append(("stratum=? AND entry='snowball'", ("pol%d" % L,)))
                if L >= 5 and self.entry_n.get("pol_lb", 0) < self.lb_cap:
                    choices.append(("entry='pol_lb'", ()))
                if self.k % 4 == 0:
                    choices.append(("entry='clan_member'", ()))
            choices.append(("entry='clan_member'", ()))
            if need_sea:
                choices.append(("stratum='seasonal' AND entry='snowball'", ()))
            for w, a in choices:
                key = w + str(a)
                if time.time() - self.empty.get(key, 0) < 60:
                    continue
                r = self._take(w, a)
                if r:
                    self.inflight.add(r[0])
                    return r
                self.empty[key] = time.time()
            return None

    def opp_fetch(self, ot, battle_t, kind):
        """kind: 'prof' or 'log'. Returns (status, json, cache_key). Refetch under alias if the cached log predates the battle."""
        c = self.c
        path = "/players/" + enc_tag(ot) + ("/battlelog" if kind == "log" else "")
        if kind == "log":
            cc = c.cached(path)
            if cc is not None and cc[2] < battle_t + 3600:
                alias = path + "#r2"
                ca = c.cached(alias)
                if ca is not None and ca[2] >= battle_t + 3600:
                    return ca[0], ca[1], alias
                s, j = c.get(alias, refresh=True)
                return s, j, alias
        s, j = c.get(path)
        return s, j, path

    def process(self, cand):
        tag, entry, detail, stratum = cand
        c = self.c
        s1, prof = c.player(tag)
        s2, blog = c.battlelog(tag)
        pkey = "/players/" + enc_tag(tag); lkey = pkey + "/battlelog"
        if s1 != 200 or s2 != 200 or not prof or not isinstance(blog, list):
            with self.lock:
                self.con.execute("INSERT OR REPLACE INTO focal VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                 (tag, entry, detail, stratum, -1, None, None, None, None, 0, 0, 0, lkey, pkey, time.time()))
                self.con.commit(); self.inflight.discard(tag)
            return
        cur = prof.get("currentPathOfLegendSeasonResult") or {}
        sea = None
        for k, v in (prof.get("progress") or {}).items():
            if k.startswith("seasonal-trophy-road"):
                sea = v.get("trophies")
        ranked = [(x, mode_of(x)) for x in blog if mode_of(x)]
        npol = {L: 0 for L in range(1, 8)}; nsea = 0; nduel = 0
        for x, m in ranked:
            if m == "pol":
                L = x.get("leagueNumber") or 0
                if L in npol: npol[L] += 1
            elif m == "seasonal":
                nsea += 1
            else:
                nduel += 1
        for x, m in ranked:
            bt = parse_t(x["battleTime"])
            for o in x.get("opponent", []):
                ot = o["tag"]
                with self.lock:
                    if ot in self.opp_done:
                        continue
                    self.opp_done.add(ot)
                clan = 1 if o.get("clan") else 0
                if clan:
                    want_prof = self.rng.random() < P_PROF_CLAN[m]
                    want_log = self.rng.random() < P_LOG_CLAN[m]
                else:
                    want_prof = self.rng.random() < P_PROF_NOCLAN[m]
                    want_log = self.rng.random() < P_LOG_NOCLAN[m]
                sp = sl = None; p = None; pk = lk = None
                if want_prof:
                    sp, p, pk = self.opp_fetch(ot, bt, "prof")
                if want_log:
                    sl, _, lk = self.opp_fetch(ot, bt, "log")
                strat = ("pol%d" % x.get("leagueNumber", 0)) if m == "pol" else m
                with self.lock:
                    self.con.execute("INSERT OR REPLACE INTO opp VALUES (?,?,?,?,?,?,?,?,?)",
                                     (ot, tag, m, clan, pk, sp, lk, sl, time.time()))
                    if (p is not None and sp == 200 and not looks_bot(p)) or (p is None and clan):
                        self.con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?)",
                                         (ot, "snowball", "from=%s mode=%s league=%s" % (tag, m, x.get("leagueNumber")),
                                          strat, time.time()))
        with self.lock:
            self.con.execute("INSERT OR REPLACE INTO focal VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (tag, entry, detail, stratum, 200, cur.get("leagueNumber"), cur.get("trophies"),
                              prof.get("trophies"), sea, sum(npol.values()), nsea, nduel, lkey, pkey, time.time()))
            for L, n in npol.items():
                self.pol[L] += n
            self.seasonal += nsea
            self.n_focal += 1; self.entry_n[entry] = self.entry_n.get(entry, 0) + 1
            self.save_counts()
            self.con.commit()
            self.inflight.discard(tag)

    def status(self):
        with self.lock:
            log("STATUS net=%d err=%d focal=%d entries=%s pol=%s (tot %d) seasonal=%d opp=%d" % (
                self.c.n_net, self.c.n_err, self.n_focal, self.entry_n, self.pol, sum(self.pol.values()),
                self.seasonal, len(self.opp_done)))

    def run(self):
        stop = threading.Event()
        def ticker():
            while not stop.wait(60):
                self.status()
        threading.Thread(target=ticker, daemon=True).start()
        with ThreadPoolExecutor(self.workers) as ex:
            futs = set(); halt = False
            while True:
                while not halt and len(futs) < self.workers:
                    p = self.pick()
                    if p is None:
                        if not futs:
                            halt = True   # nothing in flight can add new candidates
                        break
                    futs.add(ex.submit(self.process, p))
                if not futs:
                    break
                done = next(as_completed(futs))
                futs.discard(done)
                try:
                    done.result()
                except Exception:
                    log("ERROR", traceback.format_exc())
                if os.path.exists(STOP):
                    if not halt:
                        log("STOP file found; draining")
                    halt = True
        stop.set()
        self.status()
        log("run finished")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--rate", type=float, default=4.5)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--target-league", type=int, default=3500)
    ap.add_argument("--target-seasonal", type=int, default=12000)
    ap.add_argument("--max-net", type=int, default=70000)
    ap.add_argument("--lb-cap", type=int, default=450)
    a = ap.parse_args()
    assert a.rate <= 5.0, "shared API key: keep to <= 5 requests/s"
    c = Client(rate=a.rate)
    con = sdb()
    log("=== start", a.cmd, vars(a))
    if a.cmd == "seed":
        cmd_seed(c, con)
    elif a.cmd == "run":
        Runner(c, con, a.workers, a.target_league, a.target_seasonal, a.max_net, a.lb_cap).run()
    log("=== end", a.cmd, "net requests:", c.n_net)

if __name__ == "__main__":
    main()
