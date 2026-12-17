"""Download the study's data from the GitHub release and verify the checksums.

  python tools/download_data.py            # analysis tables + crawl state (~70 MB zip) -> data/
  python tools/download_data.py --cache    # also the raw API response cache (cache.sqlite, ~1.5 GB)
  python tools/download_data.py --csv      # also the gzipped CSV copies of the main tables

Options: --tag (default data-v1), --dest (default $CRMM_DATA_DIR or <repo>/data), --repo owner/name,
--base-url (a mirror of the release files, e.g. file:///path/to/assets/).
Uses only the Python standard library. Re-running skips files whose checksum already matches.
"""
import argparse, hashlib, os, sys, urllib.request, zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES_ZIP = "clashroyalemm-tables-v1.zip"
CSV_FILES = ["claims_battles.csv.gz", "ranked_battles.csv.gz", "labels.csv.gz"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, dest):
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "clashroyalemm-download"})
    with urllib.request.urlopen(req) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total:
                print("\r  %s %5.1f%% of %.0f MB" % (os.path.basename(dest), 100 * done / total, total / 1e6), end="", flush=True)
    print()
    os.replace(tmp, dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="data-v1")
    ap.add_argument("--repo", default="Macle57/clashroyalemm")
    ap.add_argument("--dest", default=os.environ.get("CRMM_DATA_DIR") or os.path.join(REPO_ROOT, "data"))
    ap.add_argument("--base-url", help="download from this mirror instead of the GitHub release")
    ap.add_argument("--cache", action="store_true", help="also download cache.sqlite (~1.5 GB)")
    ap.add_argument("--csv", action="store_true", help="also download the gzipped CSV tables")
    a = ap.parse_args()
    base = a.base_url.rstrip("/") + "/" if a.base_url else "https://github.com/%s/releases/download/%s/" % (a.repo, a.tag)
    os.makedirs(a.dest, exist_ok=True)

    sums_path = os.path.join(a.dest, "SHA256SUMS.txt")
    fetch(base + "SHA256SUMS.txt", sums_path)
    sums = {}
    for line in open(sums_path, encoding="utf-8"):
        if line.strip():
            h, name = line.split(None, 1)
            sums[name.strip().lstrip("*")] = h

    wanted = [TABLES_ZIP] + (["cache.sqlite"] if a.cache else []) + (CSV_FILES if a.csv else [])
    for name in wanted:
        path = os.path.join(a.dest, name)
        if os.path.exists(path) and sha256(path) == sums[name]:
            print("  %s already present, checksum OK" % name)
            continue
        fetch(base + name, path)
        if sha256(path) != sums[name]:
            sys.exit("checksum mismatch for %s; delete it and try again" % name)
        print("  %s checksum OK" % name)

    with zipfile.ZipFile(os.path.join(a.dest, TABLES_ZIP)) as z:
        for info in z.infolist():
            name = os.path.basename(info.filename)
            if not name or info.is_dir():
                continue
            with z.open(info) as src, open(os.path.join(a.dest, name), "wb") as dst:
                dst.write(src.read())
    bad = [n for n in sums if n.endswith((".parquet", ".json", ".npz", ".sqlite")) and n != "cache.sqlite"
           and (not os.path.exists(os.path.join(a.dest, n)) or sha256(os.path.join(a.dest, n)) != sums[n])]
    if bad:
        sys.exit("extracted files failed the checksum: %s" % bad)
    print("Data ready in %s. Next: python pipeline/run.py analyze" % a.dest)


if __name__ == "__main__":
    main()
