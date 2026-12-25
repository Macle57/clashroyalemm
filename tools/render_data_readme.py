"""Maintainer tool: write data/README.md (one schema per table) from the Parquet tables and tools/column_docs.json.

  python tools/render_data_readme.py [data_dir]
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) > 1:
    os.environ["CRMM_DATA_DIR"] = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import pyarrow.parquet as pq
from tableio import read_table, table_path

TABLES = ["claims_battles", "battles", "opps", "labels", "focal", "reference_profiles", "ranked_battles",
          "ranked_battles_raw", "ranked_opps", "ranked_focal", "matchup_base", "matchup_scores"]
REL = "https://github.com/Macle57/clashroyalemm/releases/download/data-v1/"

HEAD = """# Data

The tables are too big for git; they are on the GitHub release
[`data-v1`](https://github.com/Macle57/clashroyalemm/releases/tag/data-v1). `python tools/download_data.py` fetches
them into this folder and checks them against `SHA256SUMS.txt`.

## Downloads

| Asset | Size | Contents |
|---|---|---|
| [`clashroyalemm-tables-v1.zip`](%(rel)sclashroyalemm-tables-v1.zip) | %(zip)s | every table below plus the matchup-model parameters and the crawl state, in one file |
| `<table>.parquet` | see below | each table on its own |
| [`claims_battles.csv.gz`](%(rel)sclaims_battles.csv.gz), [`ranked_battles.csv.gz`](%(rel)sranked_battles.csv.gz), [`labels.csv.gz`](%(rel)slabels.csv.gz) | %(csv)s | the main tables as gzipped CSV; list columns are JSON text |
| [`matchup_params.json`](%(rel)smatchup_params.json) + [`.npz`](%(rel)smatchup_params.npz) | 0.6 MB | per-fold matchup-model parameters (archetype, card and card-pair strengths); load with `pipeline/tableio.read_params` |
| [`matchup_streak_null.npz`](%(rel)smatchup_streak_null.npz) | 1 MB | permutation null distributions from `matchup_streak.py` |
| [`crawl.sqlite`](%(rel)scrawl.sqlite) | 16 MB | ladder crawl state: clans found and sampled, candidates, focal players with how they entered the sample (`entry`, `detail`), opponents fetched |
| [`ranked_crawl.sqlite`](%(rel)sranked_crawl.sqlite) | 10 MB | the same for the ranked crawl (`stratum` = mode/league) |
| [`reference.sqlite`](%(rel)sreference.sqlite) | 0.1 MB | the 1,000 reference accounts (`pol_top1000`, `clan_elder_donor`) |
| [`cache.sqlite`](%(rel)scache.sqlite) | 1.5 GB | every raw API response: table `resp(path, status, fetched, body)`, body = zlib-compressed JSON; `path` is the API path, e.g. `/players/%%23TAG/battlelog` |
| [`SHA256SUMS.txt`](%(rel)sSHA256SUMS.txt) | | checksums of every asset |

Player tags and names are public Clash Royale API data. Times are UTC. `battleTime` is the API's
`YYYYMMDDTHHMMSS.sssZ` string; columns named `t`, `*_fetched`, `ol_oldest`/`ol_newest` are Unix seconds.

## Reading the tables

```python
import pandas as pd
b = pd.read_parquet("data/claims_battles.parquet")           # any Parquet reader works (pandas, polars, R arrow, DuckDB)
# or, to get decks back as lists of (card, evo, level) tuples exactly as the pipeline uses them:
import sys; sys.path.insert(0, "pipeline")
from tableio import read_table
b = read_table("battles")
```

Conventions: `f_` = the sampled ("focal") player, `o_` = the opponent, `p_` = from the opponent's `/players`
profile, `ol_` = from the opponent's own battle log. Card levels are normalised to the 16-level scale:
level + (16 − maxLevel). Decks (`f_cards`, `o_cards`) are lists of (card name, evolution level 0/1/2, level); in
Parquet they are `list<struct<name, evo, level>>`.
"""


def main():
    docs = json.load(open(os.path.join(ROOT, "tools", "column_docs.json"), encoding="utf-8"))
    rel = REL
    size = lambda p: "%.1f MB" % (os.path.getsize(p) / 1e6)
    out = [HEAD % {"rel": rel, "zip": "58 MB", "csv": "16 MB together"}]
    out.append("## Tables\n")
    for t in TABLES:
        out.append("- [`%s`](#%s)" % (t, t.replace("_", "_")))
    missing = []
    for t in TABLES:
        p = table_path(t)
        df = read_table(t)
        schema = pq.read_schema(p)
        out.append("\n### %s\n" % t)
        out.append("%s\n" % docs.get("__table__" + t, ""))
        out.append("%d rows, %d columns, %s. Download: [`%s.parquet`](%s%s.parquet)\n" % (
            len(df), df.shape[1], size(p), t, rel, t))
        out.append("| Column | Type | Null % | Description |")
        out.append("|---|---|---|---|")
        for c in df.columns:
            typ = str(schema.field(c).type).replace("large_string", "string").replace("|", "/")
            typ = typ.replace("list<element: struct<name: string, evo: int8, level: int16>>", "list<card>")
            typ = typ.replace("list<element: ", "list<")
            d = docs.get(c)
            if d is None:
                missing.append(c); d = ""
            out.append("| `%s` | %s | %.0f | %s |" % (c, typ, 100 * df[c].isna().mean(), d.replace("|", "/")))
    open(os.path.join(ROOT, "data", "README.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print("wrote data/README.md; columns without a description:", sorted(set(missing)) or "none")


if __name__ == "__main__":
    main()
