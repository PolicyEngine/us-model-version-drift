"""National totals that the child tax credit's relationship test could move. One version of the model per run.
    python -B ctc_size.py BUILD.h5 OUT.json LABEL"""
import hashlib, json, sys, datetime, resource, numpy as np
from importlib.metadata import version
from policyengine_us import Microsimulation
path, out, label = sys.argv[1:4]; h = hashlib.sha256()
with open(path, "rb") as f:
    for b in iter(lambda: f.read(1 << 24), b""): h.update(b)
YEARS = (2024, 2026); sim = Microsimulation(dataset=path, dataset_end_year=2026); known = sim.tax_benefit_system.variables; rows = {}
USD = ["ctc_value", "ctc", "refundable_ctc", "income_tax", "dependent_income_tax", "state_income_tax", "household_net_income", "or_ctc", "id_ctc", "ny_ctc", "ut_ctc", "ok_child_care_child_tax_credit", "nc_ctc_deduction", "nc_child_deduction", "snap"]
for y in YEARS:
    r = rows[y] = {}
    for v in USD:
        if v in known:
            s = sim.calculate(v, y); r[v + "_bn"] = round(float(s.sum()) / 1e9, 4); r[v + "_records"] = int(np.count_nonzero(np.asarray(s)))
    for v in ("ctc_qualifying_child", "is_tax_unit_dependent"): r[v + "_m"] = round(float(sim.calculate(v, y).sum()) / 1e6, 4)
    r["units_with_ctc_value_m"] = round(float((sim.calculate("ctc_value", y) > 0).sum()) / 1e6, 4)
    age = np.asarray(sim.calculate("age", y)); w = np.asarray(sim.calculate("person_weight", y).values, float); dep = np.asarray(sim.calculate("is_tax_unit_dependent", y), bool)
    rel = np.asarray(sim.calculate("is_related_to_head_or_spouse", y), bool); m = dep & (age < 17) & ~rel; r["unrelated_dependents_under_17_m"], r["unrelated_dependents_under_17_records"] = round(float(w[m].sum()) / 1e6, 4), int(m.sum())
    poor = np.asarray(sim.calculate("spm_unit_is_in_spm_poverty", y, map_to="person").values, float) > 0
    for name, g in (("all", age >= 0), ("child", age < 18)): r[f"spm_poverty_{name}_pct"] = round(100 * float(w[g & poor].sum() / w[g].sum()), 4)
    print(y, json.dumps(r), flush=True)
json.dump(dict(label=label, model=f"policyengine-us {version('policyengine-us')} ({label}), policyengine-core {version('policyengine-core')}", dataset_sha256=h.hexdigest(), run=sys.argv[4], run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), rows=rows, peak_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss), open(out, "w"), indent=1)
