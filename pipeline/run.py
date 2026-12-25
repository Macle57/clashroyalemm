"""Run the pipeline stages in order.

  python pipeline/run.py analyze          # from the Parquet tables (no API token, no raw cache needed)
  python pipeline/run.py build analyze    # rebuild the tables from the raw cache first (needs cache.sqlite)
  python pipeline/run.py crawl            # prints the crawl commands (needs an API token; hours of requests)

Stages
  crawl    crawl.py discover/members/run, validate_fetch.py, ranked_crawl.py seed/run  (network; not automated)
  build    build.py -> battles/opps/focal; ranked_build.py -> ranked_battles_raw/opps/focal; ranked_modes.py
  analyze  analyze_bots -> analyze_claims -> supplement -> clancheck (only with the cache) -> ranked_analyze
           -> matchup_model -> matchup_interactions -> matchup_streak -> matchup_ranked -> winrate_check -> site_numbers

`analyze` first deletes the derived tables (labels, claims_battles, matchup_*, ranked_battles) so that every
number is recomputed from the base tables. Pass --keep to reuse them instead.
Environment: N_JOBS (matchup_model workers, default 4), NPERM / NSIM / N_PERM (permutation and simulation counts;
the published results use the defaults), QUICK=1 for a fast smoke run of matchup_model (not the published numbers).
"""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from crapi import DATA_DIR, LOG_DIR

BUILD = ["build.py", "ranked_build.py", "ranked_modes.py"]
ANALYZE = ["analyze_bots.py", "analyze_claims.py", "supplement.py", "clancheck.py", "ranked_analyze.py",
           "matchup_model.py", "matchup_interactions.py", "matchup_streak.py", "matchup_ranked.py", "winrate_check.py", "site_numbers.py"]
NEEDS_CACHE = {"clancheck.py", "build.py", "ranked_build.py", "ranked_modes.py"}
DERIVED = ["labels", "claims_battles", "matchup_base", "matchup_scores", "ranked_battles"]
CRAWL = """Crawl commands (each is resumable; responses are cached in data/cache.sqlite):
  python pipeline/crawl.py discover          # clan discovery across locations and name searches
  python pipeline/crawl.py members           # stratified clan sample -> candidate players
  python pipeline/crawl.py run               # focal players' logs, opponent profiles and logs
  python pipeline/validate_fetch.py          # reference accounts (PoL top 1000, clan elders)
  python pipeline/refetch_errors.py          # retry transient 5xx responses
  python pipeline/ranked_crawl.py seed
  python pipeline/ranked_crawl.py run
Needs CR_API_TOKEN (see config.example.env). A new crawl samples different players and time, so its numbers
will differ from the published ones; use the release data to reproduce those."""


def run(script, log):
    t = time.time()
    print("==> %s" % script, flush=True)
    log.write("\n==> %s\n" % script); log.flush()
    p = subprocess.run([sys.executable, os.path.join(HERE, script)], cwd=HERE, stdout=log, stderr=subprocess.STDOUT)
    print("    %s in %.0fs" % ("ok" if p.returncode == 0 else "FAILED (exit %d)" % p.returncode, time.time() - t), flush=True)
    if p.returncode:
        sys.exit("stopped: %s failed; see %s" % (script, log.name))


def main(argv):
    keep = "--keep" in argv
    stages = [a for a in argv if not a.startswith("--")] or ["analyze"]
    if "crawl" in stages:
        print(CRAWL)
        return
    have_cache = os.path.exists(os.path.join(DATA_DIR, "cache.sqlite"))
    os.makedirs(LOG_DIR, exist_ok=True)
    log = open(os.path.join(LOG_DIR, "run_%s.log" % time.strftime("%Y%m%d_%H%M%S")), "w", encoding="utf-8")
    print("data: %s (raw cache %s)\nlog:  %s" % (DATA_DIR, "present" if have_cache else "absent", log.name))
    env_note = {k: os.environ[k] for k in ("N_JOBS", "NPERM", "NSIM", "N_PERM", "QUICK") if k in os.environ}
    if env_note:
        print("env:", env_note)
    for st in stages:
        if st == "build":
            if not have_cache:
                sys.exit("build needs %s (download it with tools/download_data.py --cache)" % os.path.join(DATA_DIR, "cache.sqlite"))
            for s in BUILD:
                run(s, log)
        elif st == "analyze":
            if not keep:
                for t in DERIVED:
                    p = os.path.join(DATA_DIR, t + ".parquet")
                    if os.path.exists(p):
                        os.remove(p)
                for f in ("matchup_params.json", "matchup_params.npz"):
                    if os.path.exists(os.path.join(DATA_DIR, f)):
                        os.remove(os.path.join(DATA_DIR, f))
            for s in ANALYZE:
                if s in NEEDS_CACHE and not have_cache:
                    print("--- %s skipped (needs the raw cache)" % s)
                    continue
                run(s, log)
        else:
            sys.exit("unknown stage %r" % st)


if __name__ == "__main__":
    main(sys.argv[1:])
