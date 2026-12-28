"""c_calc.py <core folder> <tree> <out.json> <plain|pairs|blanks|limits> <here>: sc_ccap of every made-up home.
Homes that enter the same calculated variables share a run. pairs: another household before each home, which enters weekly hours and a bill for each child. blanks: the website's zeros for every blank schedule entry."""
import collections, json, sys
core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402
import c_homes as K  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

CALCULATED = ("childcare_hours_per_week", "pre_subsidy_childcare_expenses")
ZEROS = ("childcare_hours_per_day", "childcare_days_per_week", "childcare_attending_days_per_month")


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, t = str(h["year"]), f"h{n}_"
        adults, names = [], []
        for i, (wage, hours) in enumerate(h["parents"]):
            name = f"{t}a{i}"; adults.append(name); names.append(name)
            s["people"][name] = {"age": 34 - i, "employment_income": wage, "weekly_hours_worked": hours}
        for i, k in enumerate(h["kids"]):
            name = f"{t}k{i}"; names.append(name)
            e = {"age": k["age"], "is_tax_unit_dependent": True, **k["e"]}
            if k["own"]:
                e["pre_subsidy_childcare_expenses"] = k["price"] * 52
            if k["protective"]:
                e["receives_or_needs_protective_services"] = True
            s["people"][name] = e
            s["marital_units"][name] = {"members": [name]}
        s["marital_units"][t] = {"members": adults}
        for name in names:
            if mode == "blanks":
                for z in ZEROS:
                    s["people"][name].setdefault(z, 0)
            s["people"][name] = {v: {y: x} for v, x in s["people"][name].items()}
        unit = {"members": names, "tanf": {y: 0}}
        if h["bill"] != "each child":
            total = h["total"] if "total" in h else sum(k["price"] for k in h["kids"]) * 52
            unit["spm_unit_pre_subsidy_childcare_expenses"] = {y: total}
        if h["tanf"]:
            unit["is_tanf_enrolled"] = {f"{y}-{m:02d}": True for m in range(1, 13)}
        s["families"][t], s["tax_units"][t], s["spm_units"][t] = {"members": names}, {"members": names}, unit
        s["households"][t] = {"members": names, "state_code": {y: "SC"}, "sc_ccap_geography": {y: h["geo"]}}
    return s


def run(homes):
    sim, y = Simulation(situation=situation(homes)), homes[0]["year"]
    months = range(1, 13)
    if y == 2022:
        months = (9, 10)
        return [[round(float(sim.calculate("sc_ccap", f"2022-{m:02d}")[i]), 2) for m in months] for i in range(len(homes))]
    total = sum(np.asarray(sim.calculate("sc_ccap", f"{y}-{m:02d}"), dtype=float) for m in months)
    return [round(float(x), 2) for x in total]


def neighbour(y, tanf):
    a, b = K.kid(3, 8, 5, 200), K.kid(9, 2, 5, 60)
    for k in (a, b):
        k["e"], k["own"] = {"childcare_hours_per_week": k["hours"]}, True
    return dict(year=y, geo="URBAN", parents=[(38007, 40)], kids=[a, b], tanf=tanf, bill="both")


homes = K.limits() if mode == "limits" else K.all_homes()
if mode == "limits":
    early = K.one({"childcare_hours_per_week": 10}, year=2022, name="10 hours in September and October 2022"); homes.append(early)
    for i, h in enumerate(homes):
        h["id"] = i
groups = collections.defaultdict(list)
for h in homes:
    typed = {v for k in h["kids"] for v in k["e"]} | ({"pre_subsidy_childcare_expenses"} if any(k["own"] for k in h["kids"]) else set())
    groups[h["year"], h["tanf"], tuple(v in typed for v in CALCULATED)].append(h)
result = {}
for key, members in sorted(groups.items()):
    if mode == "pairs":
        amounts = run([x for h in members for x in (neighbour(key[0], key[1]), h)])[1::2]
    else:
        amounts = run(members)
    result.update({str(h["id"]): x for h, x in zip(members, amounts)})
    print(mode, key, len(members), flush=True)
json.dump(result, open(out, "w"))
