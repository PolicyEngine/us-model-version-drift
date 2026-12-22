"""routes.py on a table-format build, reading 10,000 rows at a time so it fits a small memory cap. Usage: routes_sliced.py BUILD.h5 OUT.csv"""
import os, sys
import h5py, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes


class Sliced:
    def __init__(self, path, mode): self.f = h5py.File(path, "r")
    def __enter__(self): return self
    def __exit__(self, *a): self.f.close()
    def select(self, table, columns=None, start=0, stop=None):
        t = self.f[table]["table"]; stop = t.shape[0] if stop is None else stop; keep = list(columns or [c for c in t.dtype.names if c != "index"])
        parts = [{c: x[c].copy() for c in keep} for a in range(start, stop, 10_000) for x in (t[a:min(a + 10_000, stop)],)]
        return pd.DataFrame({c: np.concatenate([p[c] for p in parts]) for c in keep})


pd.HDFStore = Sliced
if __name__ == "__main__":
    q, columns = routes.load(sys.argv[1]); t = routes.table(q, columns); pd.set_option("display.width", 220); pd.set_option("display.max_rows", 500)
    print(t.groupby(["clone", "who", "route"])[["records", "positive_b", "negative_b", "same_people_in_survey_b"]].sum().round(2).to_string()); print(t.round(3).to_string(index=False)); t.to_csv(sys.argv[2], index=False)
