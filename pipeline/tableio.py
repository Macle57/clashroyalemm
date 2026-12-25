"""Portable storage for the analysis tables (Parquet) and the matchup-model parameters (npz + json).

Every intermediate table lives at <data>/<name>.parquet. Columns that hold decks as lists of
(card name, evolution level, card level) tuples are stored as list<struct<name, evo, level>> and
come back as lists of tuples; other list columns come back as Python lists, so the analysis code
sees exactly the objects it was written against.
"""
import json, os
import numpy as np, pandas as pd
import pyarrow as pa, pyarrow.parquet as pq
from crapi import DATA_DIR

CARD_COLS = ("f_cards", "o_cards")
CARD_TYPE = pa.list_(pa.struct([("name", pa.string()), ("evo", pa.int8()), ("level", pa.int16())]))


def table_path(name):
    return os.path.join(DATA_DIR, name + ".parquet")


def exists(name):
    return os.path.exists(table_path(name))


def write_table(df, name):
    df = df.copy()
    cards = {}
    for c in CARD_COLS:
        if c in df.columns:
            cards[c] = pa.array([None if v is None or (isinstance(v, float) and np.isnan(v)) else
                                 [{"name": n, "evo": int(e), "level": int(l)} for n, e, l in v]
                                 for v in df[c]], type=CARD_TYPE)
            df[c] = None
    t = pa.Table.from_pandas(df, preserve_index=False)
    # remember plain object columns holding strings, so they come back as object (not the str dtype)
    objcols = [c for c in df.columns if df[c].dtype == object and c not in cards]
    md = dict(t.schema.metadata or {}); md[b"crmm_object_cols"] = json.dumps(objcols).encode()
    t = t.replace_schema_metadata(md)
    for c, arr in cards.items():
        t = t.set_column(t.schema.get_field_index(c), pa.field(c, CARD_TYPE), arr)
    os.makedirs(DATA_DIR, exist_ok=True)
    pq.write_table(t, table_path(name), compression="zstd")


def read_table(name):
    p = table_path(name)
    if not os.path.exists(p):
        raise FileNotFoundError("%s not found. Run tools/download_data.py (or the build step) first." % p)
    t = pq.read_table(p)
    df = t.to_pandas()
    objcols = json.loads((t.schema.metadata or {}).get(b"crmm_object_cols", b"[]"))
    for c in objcols:
        if c in df.columns and df[c].dtype != object:
            s = df[c]
            df[c] = s.astype(object).where(s.notna(), None)
    for c in df.columns:
        s = df[c]
        if s.dtype != object:
            continue
        nn = s.dropna()
        if not len(nn) or not isinstance(nn.iloc[0], np.ndarray):
            continue
        if c in CARD_COLS:
            df[c] = [None if v is None else [(d["name"], int(d["evo"]), int(d["level"])) for d in v] for v in s]
        else:
            df[c] = [None if v is None else v.tolist() for v in s]
    return df


# ---------------------------------------------------------------- matchup model parameters
def write_params(params):
    """params = {"archs": [...], "cards": [...], "tokens": [...], "folds": {k: {name: ndarray}}}"""
    os.makedirs(DATA_DIR, exist_ok=True)
    meta = {k: params[k] for k in ("archs", "cards", "tokens")}
    meta["folds"] = {str(k): sorted(v.keys()) for k, v in params["folds"].items()}
    json.dump(meta, open(os.path.join(DATA_DIR, "matchup_params.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    arrs = {"%s__%s" % (k, n): a for k, f in params["folds"].items() for n, a in f.items()}
    np.savez_compressed(os.path.join(DATA_DIR, "matchup_params.npz"), **arrs)


def read_params():
    meta = json.load(open(os.path.join(DATA_DIR, "matchup_params.json"), encoding="utf-8"))
    z = np.load(os.path.join(DATA_DIR, "matchup_params.npz"), allow_pickle=False)
    folds = {}
    for k, names in meta["folds"].items():
        folds[int(k)] = {n: z["%s__%s" % (k, n)] for n in names}
    return {"archs": meta["archs"], "cards": meta["cards"], "tokens": meta["tokens"], "folds": folds}
