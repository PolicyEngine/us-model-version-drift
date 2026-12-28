"""nm_calc.py <core folder> <tree> <out.json> <together|alone:K/N> <here>: the model's amounts for the made-up homes.

together: homes of one state and year that enter the same calculated variables share a calculation, without and with another household before each home. alone: each home in a calculation of its own (part K of N)."""
import collections, json, sys, time

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402
import nm_homes as K  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

READ = {"NY": ("ny_eitc", "ny_supplemental_eitc", "nyc_eitc", "ny_income_tax"), "ME": ("me_529_plan_subtraction", "me_income_tax")}


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, names = h["year"], []
        for i, p in enumerate(h["people"]):
            name = f"h{n}_{i}"
            names.append(name)
            v = {"age": {year: p["age"]}, **{f"is_tax_unit_{role}": {year: p["role"] == role} for role in ("head", "spouse", "dependent")}}
            v |= {k: x for k, x in p.items() if k not in ("age", "role")}
            v.setdefault("employment_income", {year: 0})
            s["people"][name] = {k: {str(y): a for y, a in x.items()} for k, x in v.items()}
        couple = [names[i] for i, p in enumerate(h["people"]) if p["role"] != "dependent"]
        for m in [couple] + [[x] for x in names if x not in couple]:
            s["marital_units"][m[0]] = {"members": m}
        unit = {"filing_status": {year: h["status"]}, **h["unit"], **h["entry"]}
        s["tax_units"][f"t{n}"] = {"members": names, **{k: {str(y): a for y, a in x.items()} for k, x in unit.items()}}
        s["families"][f"f{n}"] = s["spm_units"][f"s{n}"] = {"members": names}
        s["households"][f"h{n}"] = {"members": names, "state_code": {str(year): h["state"]}, **({"in_nyc": {str(year): True}} if h["state"] == "NY" else {})}
    return s


def run(homes):
    try:
        sim = Simulation(situation=situation(homes))
        got = [np.asarray(sim.calculate(v, homes[0]["year"]), dtype=float) for v in READ[homes[0]["state"]]]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:200]}"] * len(homes)
    assert all(len(g) == len(homes) for g in got)
    return [[round(float(g[i]), 4) for g in got] for i in range(len(homes))]


found, count, began = {}, 0, time.time()
if mode.startswith("alone"):
    part, parts = map(int, mode.split(":")[1].split("/"))
    for h in K.alone()[part::parts]:
        found[f"alone|{h['id']}"] = run([h])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in K.homes():
        groups[(h["state"], h["year"], tuple(sorted((k, *sorted(x)) for k, x in h["entry"].items())))].append(h)
    for (state, year, _), group in groups.items():
        for h, v in zip(group, run(group), strict=True):
            found[f"together|{h['id']}"] = v
        count += 1
        for name, other in K.neighbours(state, year).items():
            for h, v in zip(group, run([x for h in group for x in (other, h)])[1::2], strict=True):
                found[f"beside {name}|{h['id']}"] = v
            count += 1
json.dump(found, open(out, "w"))
print(mode, len(found), "results in", count, "calculations,", round(time.time() - began), "s", flush=True)
