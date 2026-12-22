"""National totals two draft changes could move. One version of the model per run. Totals only.
    python -B effects.py BUILD.h5 OUT.json LABEL RUN"""
import hashlib, json, sys, datetime, numpy as np
from importlib.metadata import version
from policyengine_us import Microsimulation
path, out, label, run = sys.argv[1:5]; h = hashlib.sha256()
with open(path, "rb") as f:
    for b in iter(lambda: f.read(1 << 24), b""): h.update(b)
YEAR = 2026; sim = Microsimulation(dataset=path, dataset_end_year=2026); known = sim.tax_benefit_system.variables; r = {}
for v in ("refundable_american_opportunity_credit", "american_opportunity_credit", "non_refundable_american_opportunity_credit", "income_tax", "dependent_income_tax", "state_income_tax", "ca_income_tax", "savers_credit",
          "pell_grant", "ctc_value", "ca_tanf", "tanf", "ca_child_care_subsidies", "snap", "ssi", "medicaid", "household_benefits", "household_net_income"):
    if v not in known:
        continue
    s = sim.calculate(v, YEAR)
    r[v] = {"bn": round(float(s.sum()) / 1e9, 5), "units_m": round(float((s > 0).sum()) / 1e6, 5), "records": int(np.count_nonzero(np.asarray(s) > 0))}
    print(v, json.dumps(r[v]), flush=True)
w = np.asarray(sim.calculate("person_weight", YEAR).values, float); age = np.asarray(sim.calculate("age", YEAR))
poor = np.asarray(sim.calculate("spm_unit_is_in_spm_poverty", YEAR, map_to="person").values, float) > 0
for name, g in (("all", age >= 0), ("child", age < 18)): r[f"spm_poverty_{name}_pct"] = round(100 * float(w[g & poor].sum() / w[g].sum()), 4)
print({k: v for k, v in r.items() if k.startswith("spm")}, flush=True)
json.dump(dict(label=label, year=YEAR, model=f"policyengine-us {version('policyengine-us')} ({label}), policyengine-core {version('policyengine-core')}", dataset_sha256=h.hexdigest(), run=run, run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), rows=r), open(out, "w"), indent=1)
