"""Check the reproduced results against the published ones.

  python tools/check_headlines.py            # headline numbers + every file in results/ vs the committed version
  python tools/check_headlines.py --headlines-only

The headline checks read the text outputs in results/ (or $CRMM_RESULTS_DIR). The full comparison diffs each
results file against the version committed in git (git show HEAD:results/<file>), ignoring lines that only
report runtimes. Files whose text matches and whose numbers all agree within 0.01 count as equal up to
floating-point noise (the matchup-model fits differ in the last digits between machines). Exit code 0 means
the headlines matched exactly and no file differed beyond that.
"""
import glob, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.environ.get("CRMM_RESULTS_DIR") or os.path.join(ROOT, "results")
TIMING = re.compile(r"(Total runtime \d+s|built in \d+s|done in \d+s|simulations in \d+s|permutations .* in \d+s|"
                    r"fitted in \d+s|in \d+\.\d+s$)")

# (description, file, regex, expected string)
HEADLINES = [
    ("Trophy Road bot share", "claims.txt", r"Overall \(raw, per battle\): ([\d.]+%) \[[^\]]+\] \((\d+/\d+)\)", ("46.2%", "31005/67045")),
    ("Path of Legends bots", "ranked_bots.txt", r"^\s+pol\s+[\d.]+% \[[^\]]+\] \((\d+/\d+)\)", ("0/34152",)),
    ("Fingerprint recall on bots", "bots.txt", r"^\| FINGERPRINT:[^|]+\| [\d.]+% \[[^\]]+\] \((\d+/\d+)\)", ("9547/9547",)),
    ("Fingerprint false positives on humans", "bots.txt", r"^\| FINGERPRINT:[^|]+\|[^|]+\| ([\d.]+%) \[[^\]]+\] \((\d+/\d+)\)", ("0.1%", "5/4717")),
    ("Counter-matchmaking test, ladder humans (W5+ minus L5+, permutation p)", "matchup_streak.txt",
     r"^\| human \| card \|[^|]+\|[^|]+\|[^|]+\| ([+-][\d.]+) \|[^|]+\| ([\d.]+) \|", ("-0.789", "0.355")),
    ("Within-player bot share after loss vs win", "claims.txt", r"paired diff ([\d.]+) pp", ("10.3",)),
]


def headlines():
    ok = True
    for desc, fname, rx, want in HEADLINES:
        path = os.path.join(RES, fname)
        txt = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        m = re.search(rx, txt, re.M)
        got = m.groups() if m else None
        good = got == tuple(want)
        ok &= good
        print("%-4s %-70s got %-22s expected %s" % ("OK" if good else "FAIL", desc, " ".join(got) if got else "(not found)", " ".join(want)))
    return ok


NUM = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
TOL = 0.01  # numeric differences up to this (or one unit in the last printed digit) count as noise
HAND_WRITTEN = {"README.md", "matchup_report.txt", "ranked_report.txt"}


def strip(lines):
    return [l.rstrip() for l in lines if not TIMING.search(l)]


def compare(a, b):
    """'identical', 'noise' (same text, every number within TOL) or 'different'."""
    if a == b:
        return "identical", 0.0
    if len(a) != len(b):
        return "different", None
    worst = 0.0
    for x, y in zip(a, b):
        if x == y:
            continue
        if NUM.sub("#", x) != NUM.sub("#", y):
            return "different", None
        for u, v in zip(NUM.findall(x), NUM.findall(y)):
            fu, fv = float(u), float(v)
            if abs(fu) < 1e-5 and abs(fv) < 1e-5:  # numerical-precision residuals
                continue
            d = abs(fu - fv)
            if d > TOL and d > _last_digit(u) * 1.0001:
                return "different", None
            worst = max(worst, d)
    return "noise", worst


def _last_digit(num):
    """One unit in the last printed decimal place of a number string (1 for integers)."""
    if "e" in num.lower():
        return 0.0
    return 10 ** -len(num.split(".")[1]) if "." in num else 1.0


def full_compare():
    try:
        files = subprocess.run(["git", "ls-files", "results"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        print("git not available; skipping the full comparison")
        return True
    logs = sorted(glob.glob(os.path.join(ROOT, "logs", "run_*.log")))
    run_start = time.mktime(time.strptime(os.path.basename(logs[-1])[4:19], "%Y%m%d_%H%M%S")) if logs else 0
    res = {"identical": [], "noise": [], "different": []}
    skipped = []
    for f in files:
        name = os.path.basename(f)
        if name in HAND_WRITTEN:
            continue
        local = os.path.join(RES, name)
        if not os.path.exists(local) or os.path.getmtime(local) < run_start:
            skipped.append(name)
            continue
        ref = subprocess.run(["git", "show", "HEAD:" + f], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
        a = strip(ref.replace("\r\n", "\n").split("\n"))
        b = strip(open(local, encoding="utf-8").read().replace("\r\n", "\n").split("\n"))
        kind, worst = compare(a, b)
        res[kind].append(name if worst is None or kind == "identical" else "%s (max diff %.4g)" % (name, worst))
        if kind == "different":
            diff = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:3]
            print("DIFF %s (%d vs %d lines); first differences:" % (name, len(a), len(b)))
            for i, x, y in diff:
                print("   line %d\n     published:  %s\n     reproduced: %s" % (i + 1, x[:150], y[:150]))
    n = sum(len(v) for v in res.values())
    print("%d regenerated results files: %d identical, %d equal up to floating-point noise (every number within %g or one unit in its last digit), %d different"
          % (n, len(res["identical"]), len(res["noise"]), TOL, len(res["different"])))
    if res["noise"]:
        print("   within noise: " + ", ".join(res["noise"]))
        print("   (the matchup-model fits can differ in the last digits between CPUs / BLAS builds)")
    if skipped:
        print("   not regenerated by the last pipeline/run.py run (they need the raw cache): " + ", ".join(skipped))
    ok = not res["different"]
    print("OK" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    ok = headlines()
    if "--headlines-only" not in sys.argv:
        ok &= full_compare()
    sys.exit(0 if ok else 1)
