import sys
from types import SimpleNamespace
import numpy as np, pandas as pd
from microdf import MicroSeries
sys.path.insert(0, sys.argv[1] + "/scripts")
import measure_bundle as mb
w = np.array([1.0, 3.0] * 50)
def show(name, series):
    sim = SimpleNamespace(tax_benefit_system=SimpleNamespace(variables={"x": None}), calculate=lambda v, p: series)
    for kind in ("usd", "count", "rate"): print(name, kind, mb.measured(sim, "x", kind, 2026))
x = np.arange(100) / 100.0
show("weighted", MicroSeries(x, weights=w)); print("expected", (x * w).sum(), w[x > 0].sum(), (x * w).sum() / w.sum())
show("weighted flags", MicroSeries(x > 0.5, weights=w)); print("expected", w[x > 0.5].sum())
show("float32", MicroSeries(x.astype("float32"), weights=w))
show("with a negative", MicroSeries(x - 0.5, weights=w)); print("expected", ((x - 0.5) * w).sum(), w[x > 0.5].sum())
hole = x.copy(); hole[3] = np.nan
show("one missing", MicroSeries(hole, weights=w))
show("plain pandas", pd.Series(x)); show("plain array", x)
