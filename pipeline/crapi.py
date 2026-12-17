"""Clash Royale API client with sqlite response cache and rate limiting.

Configuration (see config.example.env at the repo root):
  CR_API_TOKEN    API token. If unset, read from the git-ignored file named by CR_API_TOKEN_FILE
                  (default: <repo>/token.txt). Only needed for network fetches; cached reads work without it.
  CR_API_BASE     API base URL (default https://proxy.royaleapi.dev/v1, the RoyaleAPI proxy, so the token
                  can be whitelisted for the proxy's IP).
  CRMM_DATA_DIR   data directory (default <repo>/data).
  CRMM_RESULTS_DIR results directory (default <repo>/results).
The token is never printed or logged.
Every raw response (status + body) is cached in <data>/cache.sqlite keyed by path.
"""
import json, os, sqlite3, threading, time, urllib.parse, zlib
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
API_DIR = os.path.dirname(HERE)  # repo root


def _load_env_file():
    """Read KEY=VALUE lines from <repo>/.env (git-ignored) into os.environ without overriding real env vars."""
    p = os.path.join(API_DIR, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env_file()
DATA_DIR = os.path.abspath(os.environ.get("CRMM_DATA_DIR") or os.path.join(API_DIR, "data"))
RES_DIR = os.path.abspath(os.environ.get("CRMM_RESULTS_DIR") or os.path.join(API_DIR, "results"))
LOG_DIR = os.path.join(API_DIR, "logs")
DATAMINE_DIR = os.path.join(API_DIR, "datamine")
DB_PATH = os.path.join(DATA_DIR, "cache.sqlite")
BASE = os.environ.get("CR_API_BASE", "https://proxy.royaleapi.dev/v1").rstrip("/")


def _token():
    t = os.environ.get("CR_API_TOKEN")
    if t:
        return t.strip()
    p = os.environ.get("CR_API_TOKEN_FILE") or os.path.join(API_DIR, "token.txt")
    if not os.path.exists(p):
        raise RuntimeError("No API token: set CR_API_TOKEN (or put it in the git-ignored .env / token.txt). "
                           "Only needed for network fetches; cached data works without it.")
    with open(p, encoding="utf-8") as f:
        return f.read().strip()

def enc_tag(tag):
    tag = tag.strip().upper()
    if not tag.startswith("#"):
        tag = "#" + tag
    return urllib.parse.quote(tag, safe="")

class RateLimiter:
    def __init__(self, rate):
        self.interval = 1.0 / rate
        self.lock = threading.Lock()
        self.next_t = time.monotonic()
    def wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t)
            self.next_t = t + self.interval
        d = t - time.monotonic()
        if d > 0:
            time.sleep(d)

_local = threading.local()

def _load(b):
    if not b:
        return None
    if isinstance(b, bytes):
        b = zlib.decompress(b).decode("utf-8")
    try:
        return json.loads(b)
    except ValueError:
        return None

class Client:
    def __init__(self, rate=9.0, db_path=DB_PATH):
        self.rl = RateLimiter(rate)
        self.db_path = db_path
        self.wlock = threading.Lock()
        con = self._con()
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS resp(
            path TEXT PRIMARY KEY, status INTEGER, fetched REAL, body BLOB)""")
        con.commit()
        self._tok = None  # loaded lazily on the first network request
        self.n_net = 0
        self.n_err = 0

    def _con(self):
        c = getattr(_local, "con", None)
        if c is None or getattr(_local, "dbp", None) != self.db_path:
            c = sqlite3.connect(self.db_path, timeout=60, check_same_thread=False)
            _local.con = c; _local.dbp = self.db_path
        return c

    def _sess(self):
        s = getattr(_local, "sess", None)
        if s is None:
            if self._tok is None:
                self._tok = _token()
            s = requests.Session()
            s.headers["Authorization"] = "Bearer " + self._tok
            s.headers["Accept"] = "application/json"
            _local.sess = s
        return s

    def cached(self, path):
        r = self._con().execute("SELECT status, body, fetched FROM resp WHERE path=?", (path,)).fetchone()
        if r is None:
            return None
        return r[0], _load(r[1]), r[2]

    def get(self, path, refresh=False, max_age=None):
        """Return (status, json_or_None). Uses cache unless refresh or older than max_age seconds."""
        if not refresh:
            c = self.cached(path)
            if c is not None and (max_age is None or time.time() - c[2] < max_age):
                return c[0], c[1]
        for attempt in range(8):
            self.rl.wait()
            try:
                r = self._sess().get(BASE + path, timeout=30)
            except requests.RequestException:
                time.sleep(min(60, 2 ** attempt))
                continue
            self.n_net += 1
            if r.status_code == 429 or r.status_code >= 500:
                self.n_err += 1
                time.sleep(min(60, 2 ** attempt))
                continue
            if r.status_code == 403:
                # auth problem: do not cache, abort loudly (without token)
                raise RuntimeError("403 from API for %s: %s" % (path, r.text[:200]))
            body = r.text if r.status_code in (200, 404) else None
            if r.status_code not in (200, 404):
                body = r.text[:2000]
            with self.wlock:
                con = self._con()
                con.execute("INSERT OR REPLACE INTO resp VALUES (?,?,?,?)",
                            (path, r.status_code, time.time(),
                             zlib.compress(body.encode("utf-8"), 6) if body else None))
                con.commit()
            try:
                return r.status_code, (json.loads(body) if body else None)
            except ValueError:
                return r.status_code, None
        return -1, None

    # convenience
    def player(self, tag, **kw): return self.get("/players/" + enc_tag(tag), **kw)
    def battlelog(self, tag, **kw): return self.get("/players/" + enc_tag(tag) + "/battlelog", **kw)
    def clan(self, tag, **kw): return self.get("/clans/" + enc_tag(tag), **kw)
