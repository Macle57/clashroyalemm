"""Refetch cached responses whose status was a transient server error (>=500)."""
import os, sqlite3, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crapi import Client, DB_PATH
c = Client(rate=9.0)
paths = [r[0] for r in sqlite3.connect(DB_PATH).execute("SELECT path FROM resp WHERE status >= 500 OR status = -1")]
print("to refetch:", len(paths))
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(lambda p: c.get(p, refresh=True)[0], paths))
from collections import Counter; print(Counter(res))
