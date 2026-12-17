"""Crawler: clan discovery -> member sampling -> focal players -> ladder opponents.

Resumable: all HTTP responses are cached in data/cache.sqlite (crapi.Client);
crawl state (sample membership, entry method, done flags) lives in data/crawl.sqlite.

Usage:
  python crawl.py discover          # clan search across locations + name words
  python crawl.py members           # fetch member lists of a stratified clan sample
  python crawl.py run [--target N]  # process focal players until band targets reached
  python crawl.py clans             # clan checks for opponents' clans (phase after run)
"""
import argparse, json, os, random, sqlite3, sys, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crapi import Client, enc_tag, DATA_DIR, LOG_DIR

STATE = os.path.join(DATA_DIR, "crawl.sqlite")
LOG = os.path.join(LOG_DIR, "crawl.log")
BANDS = list(range(0, 15000, 1000))  # band = trophies // 1000 (0..14)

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

def sdb():
    con = sqlite3.connect(STATE, timeout=60, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS clans_found(tag TEXT PRIMARY KEY, name TEXT, score INT, members INT,
        location TEXT, query TEXT);
    CREATE TABLE IF NOT EXISTS clans_sampled(tag TEXT PRIMARY KEY, score_band INT, done INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS candidates(tag TEXT PRIMARY KEY, trophies INT, band INT, entry TEXT,
        detail TEXT, last_seen TEXT, added REAL);
    CREATE TABLE IF NOT EXISTS focal(tag TEXT PRIMARY KEY, entry TEXT, detail TEXT, band INT,
        trophies INT, n_ladder INT, n_ladder_opp_fetched INT, done_at REAL);
    CREATE TABLE IF NOT EXISTS opp(tag TEXT PRIMARY KEY, first_focal TEXT, fetched_at REAL,
        prof_status INT, log_status INT);
    CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
    """)
    con.commit()
    return con

def parse_t(s):
    return datetime.strptime(s[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).timestamp()

MIN_EXP_FOR_KT = {1: 1, 2: 2, 3: 3, 4: 5, 5: 7, 6: 10, 7: 14, 8: 18, 9: 22, 10: 26, 11: 30,
                  12: 34, 13: 38, 14: 42, 15: 54, 16: 75}

def looks_bot(p):
    """Profile fingerprint (validated against reciprocity on the first ~4.6k battles)."""
    tp = [a.get("value") for a in p.get("achievements", []) if a.get("name") == "Team Player"]
    years = any(b.get("name") == "YearsPlayed" for b in p.get("badges", []) or [])
    return (tp == [0] and not years and p.get("clan") is None
            and p.get("expLevel") == MIN_EXP_FOR_KT.get(p.get("kingTowerLevel")))

def is_main_ladder(b):
    return b.get("type") == "PvP" and (b.get("gameMode") or {}).get("name") == "Ladder"

# ---------------------------------------------------------------- discover
NAME_WORDS = """the clan royal king kings queen team war family elite legends legend best pro club
army dragon dragons fire ice shadow dark light black white red blue gold golden silver warriors
knights hog giant pekka wizard goblin goblins skeleton barbarian prince princess miner balloon
squad crew gang friends amigos los las del de la le les die der das il lo hermanos brasil mexico
india indonesia turkey france germany italia espana russia china japan korea arab persian iran
usa canada uk australia brazil argentina chile peru colombia philippines vietnam thailand malaysia
casual chill fun noob noobs pros free open active fast storm thunder lightning spartans titans
empire kingdom nation world global united brothers sisters kids boys girls school college city
""".split()

def cmd_discover(c, con):
    s, locs = c.get("/locations?limit=300")
    queries = []
    for L in locs["items"]:
        if L.get("isCountry"):
            queries.append(("loc:%s" % L["name"], "/clans?locationId=%d&minMembers=10&limit=320" % L["id"]))
    for L in locs["items"]:
        if not L.get("isCountry"):
            queries.append(("reg:%s" % L["name"], "/clans?locationId=%d&minMembers=20&limit=320" % L["id"]))
    for w in NAME_WORDS:
        if len(w) >= 3:
            queries.append(("name:%s" % w, "/clans?name=%s&minMembers=10&limit=320" % w))
    log("discover: %d queries" % len(queries))
    def one(q):
        qn, path = q
        s, j = c.get(path)
        return qn, s, (j or {}).get("items", [])
    n = 0
    with ThreadPoolExecutor(8) as ex:
        for qn, s, items in ex.map(one, queries):
            for it in items:
                con.execute("INSERT OR IGNORE INTO clans_found VALUES (?,?,?,?,?,?)",
                            (it["tag"], it.get("name"), it.get("clanScore"), it.get("members"),
                             (it.get("location") or {}).get("name"), qn))
                n += 1
    con.commit()
    tot = con.execute("SELECT count(*) FROM clans_found").fetchone()[0]
    log("discover done: %d hits, %d unique clans" % (n, tot))
    for r in con.execute("SELECT score/10000, count(*) FROM clans_found GROUP BY 1 ORDER BY 1"):
        log("  score band %dk: %d" % (r[0] * 10, r[1]))

# ---------------------------------------------------------------- members
def cmd_members(c, con, per_band=150, seed=1):
    rng = random.Random(seed)
    rows = con.execute("SELECT tag, score FROM clans_found WHERE members>=5").fetchall()
    by = {}
    for t, sc in rows:
        by.setdefault(min((sc or 0) // 10000, 13), []).append(t)
    chosen = []
    for b in sorted(by):
        lst = sorted(by[b]); rng.shuffle(lst)
        chosen += [(t, b) for t in lst[:per_band]]
    for t, b in chosen:
        con.execute("INSERT OR IGNORE INTO clans_sampled(tag, score_band) VALUES (?,?)", (t, b))
    con.commit()
    todo = con.execute("SELECT tag, score_band FROM clans_sampled WHERE done=0").fetchall()
    log("members: %d clans to fetch" % len(todo))
    now = time.time()
    def one(r):
        s, j = c.get("/clans/%s/members" % enc_tag(r[0]))
        return r, s, (j or {}).get("items", [])
    with ThreadPoolExecutor(8) as ex:
        for (ctag, sb), s, items in ex.map(one, todo):
            for m in items:
                ls = m.get("lastSeen")
                if not ls or now - parse_t(ls) > 36 * 3600:
                    continue
                tr = m.get("trophies") or 0
                con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?,?,?)",
                            (m["tag"], tr, min(tr // 1000, 14), "clan_member",
                             "clan=%s scoreband=%d" % (ctag, sb), ls, now))
            con.execute("UPDATE clans_sampled SET done=1 WHERE tag=?", (ctag,))
    con.commit()
    for r in con.execute("SELECT band, count(*) FROM candidates GROUP BY 1 ORDER BY 1"):
        log("  cand band %d: %d" % r)

# ---------------------------------------------------------------- run
class Runner:
    def __init__(self, c, con, target_per_band, snowball_frac, workers, opp_log_frac=1.0):
        self.c, self.con = c, con
        self.target = target_per_band
        self.snow_frac = snowball_frac
        self.workers = workers
        self.max_focal_band = 700
        self.opp_log_frac = opp_log_frac
        self.clan_fetch_frac = 0.25
        self.lock = threading.Lock()
        self.rng = random.Random(7)
        self.inflight = set()
        self.band_battles = {b: 0 for b in range(15)}
        self.band_focal = {b: 0 for b in range(15)}
        self.band_snow = {b: 0 for b in range(15)}
        for b, n, nb, ns in con.execute(
                "SELECT band, count(*), sum(n_ladder), sum(entry='snowball') FROM focal GROUP BY band"):
            self.band_focal[b] = n; self.band_battles[b] = nb or 0; self.band_snow[b] = ns or 0
        self.opp_done = set(r[0] for r in con.execute("SELECT tag FROM opp"))
        self.focal_done = set(r[0] for r in con.execute("SELECT tag FROM focal"))
        self.exhausted = set()

    def pick(self):
        """Choose next focal candidate: band with the largest deficit; snowball share capped."""
        with self.lock:
            order = sorted(range(15), key=lambda b: self.band_battles[b] / max(1, self.target))
            for b in order:
                if self.band_battles[b] >= self.target or b in self.exhausted:
                    continue
                if self.band_focal[b] >= 30 and self.band_battles[b] < 2 * self.band_focal[b]:
                    self.exhausted.add(b)  # band yields almost no main-ladder battles
                    continue
                if self.band_focal[b] >= self.max_focal_band:
                    self.exhausted.add(b)
                    continue
                want_snow = self.band_snow[b] < self.snow_frac * max(1, self.band_focal[b] + 1)
                entries = ["snowball", "clan_member"] if want_snow else ["clan_member", "snowball"]
                for e in entries:
                    rows = self.con.execute(
                        "SELECT tag, entry, detail FROM candidates WHERE band=? AND entry=? "
                        "AND tag NOT IN (SELECT tag FROM focal) ORDER BY random() LIMIT 40",
                        (b, e)).fetchall()
                    rows = [r for r in rows if r[0] not in self.inflight]
                    if rows:
                        r = rows[0]
                        self.inflight.add(r[0])
                        return b, r
                self.exhausted.add(b)
            return None

    def process(self, b, cand):
        tag, entry, detail = cand
        c = self.c
        s1, prof = c.player(tag)
        s2, blog = c.battlelog(tag)
        if s1 != 200 or s2 != 200 or not prof:
            with self.lock:
                self.con.execute("INSERT OR REPLACE INTO focal VALUES (?,?,?,?,?,?,?,?)",
                                 (tag, entry, detail, -1, None, 0, 0, time.time()))
                self.con.commit(); self.inflight.discard(tag)
            return
        tr = prof.get("trophies") or 0
        band = min(tr // 1000, 14)
        lad = [x for x in (blog or []) if is_main_ladder(x)]
        nfetched = 0
        for x in lad:
            for o in x.get("opponent", []):
                ot = o["tag"]
                with self.lock:
                    if ot in self.opp_done:
                        continue
                    self.opp_done.add(ot)
                if o.get("clan") and self.rng.random() >= self.clan_fetch_frac:
                    # validated rule: an opponent showing a clan in the battle was never a bot (0/960 in the
                    # reciprocity-labelled set), so skip most of their lookups; keep a fraction for validation
                    nfetched += 1
                    otr = o.get("startingTrophies") or 0
                    with self.lock:
                        self.con.execute("INSERT OR REPLACE INTO opp VALUES (?,?,?,?,?)",
                                         (ot, tag, time.time(), -2, None))
                        self.con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?,?,?)",
                                         (ot, otr, min(otr // 1000, 14), "snowball",
                                          "from=%s" % tag, x["battleTime"], time.time()))
                    continue
                sp, p = c.player(ot)
                # battle log (reciprocity ground truth) for a random fraction of opponents
                want_log = self.rng.random() < self.opp_log_frac
                if want_log:
                    sl, ol = c.battlelog(ot)
                else:
                    sl, ol = None, None
                nfetched += 1
                with self.lock:
                    self.con.execute("INSERT OR REPLACE INTO opp VALUES (?,?,?,?,?)",
                                     (ot, tag, time.time(), sp, sl))
                # snowball: opponents without the bot profile fingerprint
                if sp == 200 and p and not looks_bot(p):
                    otr = p.get("trophies") or 0
                    with self.lock:
                        self.con.execute("INSERT OR IGNORE INTO candidates VALUES (?,?,?,?,?,?,?)",
                                         (ot, otr, min(otr // 1000, 14), "snowball",
                                          "from=%s" % tag, x["battleTime"], time.time()))
        with self.lock:
            self.con.execute("INSERT OR REPLACE INTO focal VALUES (?,?,?,?,?,?,?,?)",
                             (tag, entry, detail, band, tr, len(lad), nfetched, time.time()))
            self.con.commit()
            self.band_focal[band] += 1
            self.band_battles[band] += len(lad)
            if entry == "snowball":
                self.band_snow[band] += 1
            if band != b:
                # candidate's band moved since member listing; still counted under real band
                pass
            self.inflight.discard(tag)

    def status(self):
        with self.lock:
            nf = sum(self.band_focal.values()); nb = sum(self.band_battles.values())
            bands = " ".join("%d:%d/%d" % (b, self.band_focal[b], self.band_battles[b]) for b in range(15))
        log("STATUS net=%d err=%d focal=%d ladder_battles=%d opp=%d | %s | exhausted=%s" % (
            self.c.n_net, self.c.n_err, nf, nb, len(self.opp_done), bands, sorted(self.exhausted)))

    def run(self, max_focal=None):
        stop = threading.Event()
        def ticker():
            while not stop.wait(60):
                self.status()
        threading.Thread(target=ticker, daemon=True).start()
        started = 0
        with ThreadPoolExecutor(self.workers) as ex:
            futs = set()
            while True:
                while len(futs) < self.workers:
                    if max_focal and started >= max_focal:
                        break
                    p = self.pick()
                    if p is None:
                        break
                    futs.add(ex.submit(self.process, *p)); started += 1
                if not futs:
                    break
                done = next(as_completed(futs))
                futs.discard(done)
                try:
                    done.result()
                except Exception:
                    log("ERROR", traceback.format_exc())
                if os.path.exists(os.path.join(DATA_DIR, "STOP")):
                    log("STOP file found; draining")
                    max_focal = started
        stop.set()
        self.status()
        log("run finished")

# ---------------------------------------------------------------- clan checks
def cmd_clans(c, con, max_clans):
    """For clans shown by ladder opponents: /clans/{tag}, members, and name search."""
    import zlib
    cache = sqlite3.connect(os.path.join(DATA_DIR, "cache.sqlite"))
    opps = [r[0] for r in con.execute("SELECT tag FROM opp WHERE prof_status=200")]
    clans = {}
    for t in opps:
        r = c.cached("/players/" + enc_tag(t)); p = r[1] if r else None
        cl = (p or {}).get("clan")
        if cl:
            clans.setdefault(cl["tag"], cl.get("name", ""))
    log("clans: %d distinct opponent clans" % len(clans))
    items = sorted(clans.items())
    random.Random(3).shuffle(items)
    items = items[:max_clans]
    def one(kv):
        tag, name = kv
        c.get("/clans/%s" % enc_tag(tag))
        c.get("/clans/%s/members" % enc_tag(tag))
        if len(name.strip()) >= 3:
            from urllib.parse import quote
            c.get("/clans?name=%s&limit=100" % quote(name.strip(), safe=""))
        return tag
    n = 0
    with ThreadPoolExecutor(8) as ex:
        for _ in ex.map(one, items):
            n += 1
            if n % 500 == 0:
                log("clans: %d/%d (net=%d)" % (n, len(items), c.n_net))
    log("clans done")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--target", type=int, default=4500, help="ladder battles per 1000-trophy band")
    ap.add_argument("--max-focal", type=int, default=None)
    ap.add_argument("--per-band", type=int, default=150)
    ap.add_argument("--snow", type=float, default=0.4)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rate", type=float, default=9.0)
    ap.add_argument("--opp-log-frac", type=float, default=1.0)
    ap.add_argument("--max-clans", type=int, default=20000)
    a = ap.parse_args()
    c = Client(rate=a.rate)
    con = sdb()
    log("=== start", a.cmd, vars(a))
    if a.cmd == "discover":
        cmd_discover(c, con)
    elif a.cmd == "members":
        cmd_members(c, con, per_band=a.per_band)
    elif a.cmd == "run":
        Runner(c, con, a.target, a.snow, a.workers, a.opp_log_frac).run(a.max_focal)
    elif a.cmd == "clans":
        cmd_clans(c, con, a.max_clans)
    log("=== end", a.cmd, "net requests:", c.n_net)

if __name__ == "__main__":
    main()
