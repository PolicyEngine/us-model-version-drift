"""Compute the CalEITC of drawn and listed homes with the tree on the path; print nothing but one JSON file."""
import json, sys, random
import numpy as np
from policyengine_us import Simulation, CountryTaxBenefitSystem
OUT, TABLES = sys.argv[1], json.load(open(sys.argv[2]))
def amounts(year, homes, names=("ca_eitc", "ca_yctc", "ca_foster_youth_tax_credit", "adjusted_gross_income", "ca_eitc_earned_income", "ca_eitc_child_count")):
    people, units, houses = {}, {}, {}
    for i, h in enumerate(homes):
        members = [f"a{i}"]
        people[members[0]] = {"age": {year: 35}, "employment_income": {year: h["earned"]}, "taxable_private_pension_income": {year: h.get("pension", 0)}, "is_tax_unit_head": {year: True}}
        for k, age in enumerate(h["ages"]):
            members.append(f"c{i}_{k}")
            people[members[-1]] = {"age": {year: age}, "is_tax_unit_dependent": {year: True}, "is_tax_unit_head": {year: False}}
        units[f"t{i}"] = {"members": members}
        houses[f"h{i}"] = {"members": members, "state_code": {year: "CA"}}
    sim = Simulation(situation={"people": people, "tax_units": units, "households": houses})
    return {n: [float(x) for x in sim.calculate(n, year)] for n in names}
ages = lambda k: [8, 10, 12][:k]
rng = random.Random(20261227)
drawn = []
for i in range(2000):
    k = i % 4
    total = rng.randint(1, 32_900)
    earned = total if rng.random() < 0.8 else rng.randint(1, total)
    drawn.append({"earned": earned, "pension": total - earned, "ages": [rng.randint(0, 17) for _ in range(k)]})
listed = [(2025, 0, 14_146), (2025, 1, 11_825), (2025, 2, 17_825), (2025, 3, 18_025), (2025, 0, 20_000), (2025, 1, 20_000), (2025, 2, 20_000), (2025, 3, 20_000),
          (2026, 0, 14_146), (2026, 1, 20_000), (2026, 2, 25_000), (2026, 3, 32_925), (2026, 0, 32_901), (2026, 1, 33_000), (2026, 3, 33_000),
          (2022, 0, 12_025), (2022, 1, 11_025), (2022, 2, 16_525), (2022, 3, 16_525), (2023, 3, 17_025), (2024, 3, 17_525), (2021, 0, 14_025), (2021, 2, 15_025),
          (2020, 3, 8_225), (2019, 3, 8_525), (2020, 0, 20_025), (2019, 1, 20_025), (2018, 0, 10_000), (2018, 1, 15_000), (2018, 3, 20_000), (2027, 0, 20_000), (2027, 3, 34_500), (2030, 1, 20_000)]
res = {"drawn": drawn, "drawn_out": amounts(2025, drawn), "listed": []}
for year in sorted({y for y, _, _ in listed}):
    rows = [(y, k, x) for y, k, x in listed if y == year]
    got = amounts(year, [{"earned": x, "ages": ages(k)} for _, k, x in rows])["ca_eitc"]
    res["listed"] += [[*r, a] for r, a in zip(rows, got)]
res["middle"] = {}
for year, t in TABLES.items():
    homes = [{"earned": (r[0] + r[1]) / 2, "ages": ages(k)} for r in t for k in range(4)]
    res["middle"][year] = amounts(int(year), homes, ("ca_eitc",))["ca_eitc"]
edge = [{"earned": 10_000, "pension": p, "ages": [4]} for p in (22_880, 22_894, 22_895, 22_896, 22_899, 22_900, 22_901)]
res["edge"] = [edge, amounts(2025, edge)]
p = CountryTaxBenefitSystem().parameters
def value(path, y):
    n = p
    for part in path.split("."):
        n = n.brackets[int(part[1:])] if part.startswith("#") else getattr(n, part)
    return n(f"{y}-01-01")
R = "gov.states.ca.tax.income.credits.earned_income"
res["param"] = {}
for path in ("earned_income_amount.#0.amount", "phase_out.start.#0.amount", "phase_out.final.start.#0.amount", "phase_out.final.start.#1.amount", "phase_out.final.end", "phase_out.final.earned_income_amount.#0.amount", "phase_out.final.earned_income_amount.#1.amount", "phase_out.final.rate.#0.amount", "phase_out.final.rate.#1.amount", "phase_out.final.credit_percentage.#0.amount"):
    try:
        res["param"][path] = {y: value(f"{R}.{path}", y) for y in (2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2030)}
    except Exception as e:
        res["param"][path] = repr(e)[:80]
json.dump(res, open(OUT, "w"))
