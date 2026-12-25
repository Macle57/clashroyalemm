"""Maintainer tool: assemble the GitHub release assets from a data directory.

  python tools/package_release.py <data_dir> <out_dir>

Writes into <out_dir>: every table as its own file, clashroyalemm-tables-v1.zip (all of them), gzipped CSV copies of
the main tables, cache.sqlite (hard link or copy) and SHA256SUMS.txt. Upload with
  gh release create data-v1 <out_dir>/* --title ... --notes-file ...
"""
import gzip, hashlib, json, os, shutil, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))

TABLES = ["battles", "opps", "focal", "labels", "claims_battles", "matchup_base", "matchup_scores",
          "ranked_battles_raw", "ranked_opps", "ranked_focal", "ranked_battles", "reference_profiles"]
EXTRA = ["matchup_params.json", "matchup_params.npz", "matchup_streak_null.npz",
         "crawl.sqlite", "ranked_crawl.sqlite", "reference.sqlite"]
CSV = ["claims_battles", "ranked_battles", "labels"]
ZIP = "clashroyalemm-tables-v1.zip"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(src, out):
    os.environ["CRMM_DATA_DIR"] = os.path.abspath(src)
    from tableio import read_table
    os.makedirs(out, exist_ok=True)
    files = [t + ".parquet" for t in TABLES] + EXTRA
    for f in files:
        shutil.copy2(os.path.join(src, f), os.path.join(out, f))
    with zipfile.ZipFile(os.path.join(out, ZIP), "w", zipfile.ZIP_STORED) as z:  # parquet/npz already compressed
        for f in files:
            z.write(os.path.join(out, f), "clashroyalemm-data/" + f,
                    compress_type=zipfile.ZIP_DEFLATED if f.endswith((".sqlite", ".json")) else zipfile.ZIP_STORED)
    for t in CSV:
        df = read_table(t)
        for c in df.columns:  # list columns -> JSON text
            if df[c].dtype == object and df[c].map(lambda v: isinstance(v, (list, tuple))).any():
                df[c] = df[c].map(lambda v: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, tuple)) else v)
        with gzip.open(os.path.join(out, t + ".csv.gz"), "wt", encoding="utf-8", newline="", compresslevel=9) as f:
            df.to_csv(f, index=False)
    cache = os.path.join(src, "cache.sqlite")
    if os.path.exists(cache):
        dst = os.path.join(out, "cache.sqlite")
        if not os.path.exists(dst):
            try:
                os.link(cache, dst)
            except OSError:
                shutil.copy2(cache, dst)
    names = sorted(n for n in os.listdir(out) if n != "SHA256SUMS.txt")
    with open(os.path.join(out, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as f:
        for n in names:
            f.write("%s  %s\n" % (sha256(os.path.join(out, n)), n))
    for n in names:
        print("%-34s %10.1f MB" % (n, os.path.getsize(os.path.join(out, n)) / 1e6))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
