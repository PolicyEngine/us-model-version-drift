"""homes_run.py <tree> <core> <out>: made-up homes with an internet bill, 2015 to 2025, one simulation for each year. Only plain entries; no calculated variable is entered."""
import json, os, random, sys

tree, core, out = sys.argv[1:4]
sys.path[:0] = [core, tree]
os.chdir(tree)
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
FPG = {2018: (12_140, 4_320), 2021: (12_880, 4_540), 2022: (13_590, 4_720), 2023: (14_580, 5_140), 2024: (15_060, 5_380), 2025: (15_650, 5_500)}
rows, result = [], []
for year, (first, more) in FPG.items():
    draw = random.Random(11065 + year)
    homes = []
    # limits first: the bill at each cap, a cent a month either side; income at 200% of the guideline, a dollar either side
    for tribal in (False, True):
        for month in (0, 14, 29.99, 30, 30.01, 35, 49.99, 50, 50.01, 74.99, 75, 75.01, 200):
            for enrolled in (False, True):
                homes.append(["bill limit", 1, 0, round(first * 1.6), round(month * 12, 2), tribal, enrolled, True, "OH", 0, 0])
    for off in (-1, 0, 1):
        homes.append(["income limit", 1, 0, first * 2 + off, 1_200, False, False, False, "OH", 0, 0])
    for snap in (1, 2, 3, 5, 6, 10):
        homes.append(["one month of SNAP", 1, 0, first * 4, 1_200, False, True, False, "OH", snap, 0])
        homes.append(["one month of WIC", 1, 1, first * 6, 1_200, False, True, False, "OH", 0, snap])
    for _ in range(300):
        adults, kids = draw.choice((1, 1, 2)), draw.choice((0, 0, 1, 2, 3))
        guide = first + more * (adults + kids - 1)
        homes.append(["drawn", adults, kids, round(guide * draw.uniform(0, 4)), round(draw.choice((0, draw.uniform(5, 60), draw.uniform(20, 130))) * 12, 2), draw.random() < 0.15, draw.random() < 0.5, draw.random() < 0.25,
                      draw.choice(("OH", "TX", "NY", "CA", "AZ", "PA", "MT", "OR", "KS")), draw.choice((0, 0, 0, 0, 0, draw.randint(1, 12))), 0])
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    for i, (kind, adults, kids, wages, bill, tribal, enrolled, loss, state, snap, wic) in enumerate(homes):
        who = [f"a{i}_{k}" for k in range(adults)]
        for k, p in enumerate(who):
            s["people"][p] = {"age": {year: 39}, "employment_income": {year: wages if not k else 0}}
        s["marital_units"][f"m{i}"] = {"members": list(who)}
        for k in range(kids):
            c = f"k{i}_{k}"
            s["people"][c] = {"age": {year: 2 if wic else 9 + k}}
            if wic:
                s["people"][c]["receives_wic"] = {f"{year}-{m:02d}": m == wic for m in range(1, 13)}
            s["marital_units"][f"m{i}_{k}"] = {"members": [c]}
            who.append(c)
        unit = {"members": list(who), "broadband_cost": {year: bill}, "enrolled_in_ebb": {year: enrolled}, "experienced_covid_income_loss": {year: loss}}
        if snap:
            unit["receives_snap"] = {f"{year}-{m:02d}": m == snap for m in range(1, 13)}
        s["spm_units"][f"s{i}"] = unit
        s["tax_units"][f"t{i}"] = {"members": list(who)}
        s["families"][f"f{i}"] = {"members": list(who)}
        s["households"][f"h{i}"] = {"members": list(who), "state_code": {year: state}, "is_on_tribal_land": {year: tribal}}
    sim = Simulation(situation=s)
    got = {v: [float(x) for x in sim.calculate(v, year)] for v in ("acp", "ebb", "is_acp_eligible", "is_ebb_eligible", "broadband_cost_after_lifeline", "lifeline", "household_net_income")}
    rows += [[year, *h] for h in homes]
    result += [dict(zip(got, x)) for x in zip(*got.values())]
    print(year, len(homes), "homes", flush=True)
json.dump({"homes": rows, "result": result}, open(out, "w"))
