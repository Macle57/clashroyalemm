"""One-off: convert the original pickled tables of the study to the portable formats used by this repo.

Usage: python tools/export_tables.py <dir with the original .pkl files>

Writes <data>/<name>.parquet for every table, matchup_params.json/.npz, and checks that every table reads
back identical to the pickle. Only ever run this on pickles you produced yourself: unpickling runs code.
Kept for transparency; you don't need it to reproduce the results (download the Parquet release instead).
"""
import os, pickle, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
from tableio import write_table, read_table, write_params, read_params, table_path

TABLES = ["battles", "opps", "focal", "labels", "claims_battles", "matchup_base", "matchup_scores",
          "ranked_battles_raw", "ranked_opps", "ranked_focal", "ranked_battles"]


def _kind(dt):
    return "str" if isinstance(dt, pd.StringDtype) else str(dt)


def same(a, b):
    """Identical values and dtypes; string columns may differ only in storage backend (python vs pyarrow)."""
    if list(a.columns) != list(b.columns):
        return False, "column names differ"
    bad = [c for c in a.columns if _kind(a[c].dtype) != _kind(b[c].dtype)]
    if bad:
        return False, "dtype differs: %s" % ["%s %s/%s" % (c, a[c].dtype, b[c].dtype) for c in bad]
    a, b = a.copy(), b.copy()
    for c in a.columns:  # categoricals: same codes and same category values (string storage may differ)
        if isinstance(a[c].dtype, pd.CategoricalDtype):
            if list(a[c].cat.categories) != list(b[c].cat.categories) or not np.array_equal(a[c].cat.codes, b[c].cat.codes):
                return False, "categorical %s differs" % c
            a[c] = a[c].cat.codes; b[c] = b[c].cat.codes
    try:
        pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True), check_exact=True,
                                      check_dtype=False, check_column_type=False)
        return True, ""
    except AssertionError as e:
        return False, str(e)[:500]


def main(src):
    ok = True
    for t in TABLES:
        df = pd.read_pickle(os.path.join(src, t + ".pkl"))
        write_table(df, t)
        good, msg = same(df, read_table(t))
        ok &= good
        print("%-20s %8d rows %4d cols %7.1f MB  roundtrip %s %s" % (
            t, len(df), df.shape[1], os.path.getsize(table_path(t)) / 1e6, "OK" if good else "DIFF", msg))
    p = pickle.load(open(os.path.join(src, "matchup_params.pkl"), "rb"))
    write_params(p)
    q = read_params()
    good = p["archs"] == q["archs"] and p["cards"] == q["cards"] and p["tokens"] == q["tokens"] and all(
        np.array_equal(p["folds"][k][n], q["folds"][k][n]) for k in p["folds"] for n in p["folds"][k])
    ok &= good
    print("matchup_params roundtrip", "OK" if good else "DIFF")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv[1])
