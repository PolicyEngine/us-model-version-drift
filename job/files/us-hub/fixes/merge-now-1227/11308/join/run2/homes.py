"""Pennsylvania homes at one commit: python homes.py TREE CORE OUT. Prints nothing but errors; writes amounts by home."""
import json, os, random, sys
tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree]
os.chdir(tree)
from policyengine_us import Simulation

BY_MONTH = ["pa_tanf", "pa_tanf_eligible", "snap_unearned_income", "meets_snap_categorical_eligibility", "snap_gross_test_income", "snap"]
BY_YEAR = ["tanf", "wic", "head_start", "spm_unit_net_income"]


def home(adults, kids, state="PA", **unit):
    return {"adults": adults, "kids": kids, "state": state, "unit": unit}


def note(year):
    """The homes of the household note. `on` marks a family on aid."""
    w = lambda m, n=1: [{"employment_income_before_lsr": round(m * 12, 2)}] * n
    if year == 2019:
        return {"9 wages 400": home(w(400), 1), "10 on aid, wages 620": home(w(620), 1, on=True), "two workers 394, on aid": home(w(394, 2), 1, on=True), "two workers 390, on aid": home(w(390, 2), 1, on=True)}
    d = {"1 no income": home([{}], 1)}
    for m, k, on in ((500, 1, 0), (501, 1, 0), (600, 2, 0), (601, 2, 0), (800, 1, 1), (801, 1, 1), (1013, 1, 1), (1012, 1, 1), (1012.01, 1, 1), (1012.02, 1, 1), (1011.98, 1, 1), (1031.98, 1, 1), (1032, 1, 1), (1187, 2, 1)):
        d[f"wages {m}, {k} child, on aid {on}"] = home(w(m), k, on=bool(on))
    d["5 couple 700 each, on aid"] = home(w(700, 2), 1, on=True)
    for u in (305.99, 306, 306.01, 307, 315.99, 316):
        d[f"unemployment {u}"] = home([{"unemployment_compensation": round(u * 12, 2)}], 1)
    for a in (1000, 1000.01):
        d[f"assets {a}"] = home([{}], 1, spm_unit_cash_assets=a)
    return d


def draw(year, number, seed):
    r, d = random.Random(seed), {}
    for i in range(number):
        adults, kids = r.choice((1, 1, 2)), r.randint(1, 3)
        on = r.random() < 0.5
        top = 1300 if on else 650
        people = [{"employment_income_before_lsr": 12 * r.randint(0, top) if r.random() < 0.7 else 0} for _ in range(adults)]
        if r.random() < 0.15:
            people[0] = {"unemployment_compensation": 12 * r.randint(0, 600)}
        d[f"drawn {i}"] = home(people, kids, state="PA" if r.random() < 0.85 else r.choice(("AR", "CA", "NE", "OH")), on=on)
    return d


def situation(homes, year, entry):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    y = str(year)
    for n, h in enumerate(homes.values()):
        names, couple = [], []
        for i, a in enumerate(h["adults"]):
            names.append(f"a{n}_{i}")
            couple.append(names[-1])
            s["people"][names[-1]] = {"age": {y: 33}, **{k: {y: v} for k, v in a.items()}}
        s["marital_units"][f"m{n}"] = {"members": couple}
        for i in range(h["kids"]):
            names.append(f"k{n}_{i}")
            s["people"][names[-1]] = {"age": {y: 4 + 3 * i}}
            s["marital_units"][f"m{n}_{i}"] = {"members": [names[-1]]}
        unit = {k: {y: v} for k, v in h["unit"].items() if k != "on"}
        on = bool(h["unit"].get("on"))
        unit[entry] = {f"{y}-{m:02d}": on for m in range(1, 13)}
        s["spm_units"][f"s{n}"] = {"members": names, **unit}
        s["tax_units"][f"t{n}"] = {"members": names}
        s["families"][f"f{n}"] = {"members": names}
        s["households"][f"h{n}"] = {"members": names, "state_code": {y: h["state"]}}
        if h["state"] == "PA":
            s["households"][f"h{n}"]["county"] = {y: "PHILADELPHIA_COUNTY_PA"}
    return s


result = {}
# Homes that enter a calculated variable (is_tanf_enrolled) stand in a run of their own.
for entry in ("receives_tanf", "is_tanf_enrolled"):
    for year in (2019, 2026):
        homes = {**note(year), **draw(year, 120, 11308 + year)}
        sim = Simulation(situation=situation(homes, year, entry))
        rows = {}
        for v in BY_MONTH:
            for m in (1, 11):
                rows[f"{v} {m}"] = sim.calculate(v, f"{year}-{m:02d}", map_to="spm_unit").tolist()
        for v in BY_YEAR:
            rows[v] = sim.calculate(v, year, map_to="spm_unit").tolist()
        for n, name in enumerate(homes):
            result[f"{entry} {year} {homes[name]['state']} {name}"] = {k: round(float(x[n]), 2) for k, x in rows.items()}
json.dump(result, open(out, "w"))
