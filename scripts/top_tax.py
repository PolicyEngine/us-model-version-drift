"""How much of the federal tax on dependents comes from the few largest records? (microcosm#2105)   python -B top_tax.py BUILD.h5

Runs only the households of the 25 dependents with the most weighted income, for 2026 under current law. Each household's tax depends only on its own members.
"""
import sys
from importlib.metadata import version
import numpy as np, pandas as pd
import misplaced_tax as m
from policyengine_us import Microsimulation
from policyengine_us.data.dataset_schema import USSingleYearDataset

t = m.tables(sys.argv[1]); t.pop("_time_period", None); p = t["person"]
role = p.tax_unit_role_input.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper(); w = p.person_household_id.map(t["household"].set_index("household_id").household_weight)
cols = [c for c in m.COLUMNS if c in p]; held = p[cols].apply(pd.to_numeric).fillna(0).sum(axis=1) * w; held = held[role.eq("DEPENDENT") & (p.person_support_clone_index > 0)].sort_values(ascending=False)
top = p.loc[held.index[:25]]; small = m.cut(t, top.person_household_id.unique())
sim = Microsimulation(dataset=USSingleYearDataset(**small, time_period=2024))
get = lambda v: np.asarray(sim.calculate(v, m.YEAR, map_to="person").values, float)
ids = np.asarray(sim.populations["person"].ids); d = pd.DataFrame(dict(tax=get("dependent_income_tax"), w=get("person_weight"), agi=get("adjusted_gross_income_person")), index=ids); d["b"] = d.tax * d.w / 1e9
o = d.loc[top.person_id].reset_index(drop=True); o["income_2024_b"] = (held.iloc[:25] / 1e9).to_numpy(); o["age"] = top.age.to_numpy(); o["running_b"] = o.b.cumsum()
print("policyengine-us", version("policyengine-us"), "| year", m.YEAR, "| dependent_income_tax, weighted, $bn"); print(o.round(3).to_string()); print(f"largest record {o.b[0]:.3f}bn, ten {o.b[:10].sum():.3f}bn, all 25 {o.b.sum():.3f}bn")
