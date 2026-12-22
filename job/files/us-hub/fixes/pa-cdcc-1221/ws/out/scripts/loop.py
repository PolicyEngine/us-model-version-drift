"""List every variable the federal care credit reads for Pennsylvania filers, and compute the full result in each year."""
import itertools, sys
from policyengine_us import Simulation

YEARS = [2021, 2022, 2023, 2024, 2025, 2026]


def situation(year, wages, spouse, itemize, benefits):
    people = {
        "parent": {"age": {year: 33}, "employment_income": {year: wages}},
        "child": {"age": {year: 4}, "pre_subsidy_childcare_expenses": {year: 6_500}},
    }
    if spouse:
        people["spouse"] = {"age": {year: 34}, "employment_income": {year: wages / 2}}
    if itemize:
        people["parent"].update({"real_estate_taxes": {year: 12_000}, "deductible_interest_expense": {year: 30_000}, "charitable_cash_donations": {year: 9_000}})
    if benefits:
        people["parent"].update({"weekly_hours_worked": {year: 40}})
    members = list(people)
    units = {name: {"unit": {"members": members}} for name in ("families", "spm_units", "tax_units")}
    units["marital_units"] = {"adults": {"members": [m for m in members if m != "child"]}, "child": {"members": ["child"]}}
    return {"people": people, **units, "households": {"unit": {"members": members, "state_code": {year: "PA"}}}}


def names(node, found):
    found.add(node.name)
    for child in node.children:
        names(child, found)
    return found


read, rows = set(), []
for year, wages, spouse, itemize, benefits in itertools.product(YEARS, (20_200, 22_000, 60_000, 250_000), (False, True), (False, True), (False, True)):
    sim = Simulation(situation=situation(year, wages, spouse, itemize, benefits))
    sim.trace = True
    sim.calculate("cdcc", year)
    for tree in sim.tracer.trees:
        names(tree, read)
    sim.trace = False
    value = {v: float(sim.calculate(v, year)[0]) for v in ("cdcc_potential", "cdcc", "pa_income_tax", "income_tax", "household_net_income")}
    value["pa_cdcc"] = float(sim.calculate("pa_cdcc", year)[0])
    rows.append((year, wages, spouse, itemize, benefits, value))
print(len(rows), "households computed without a cycle;", len(read), "variables read by cdcc")
print("Pennsylvania variables read:", sorted(n for n in read if n.startswith("pa_")))
print("State tax variables read:", sorted(n for n in read if n.startswith("state_") or "state_income_tax" in n or "local_income_tax" in n))
bad = [n for n in ("pa_cdcc", "pa_income_tax", "pa_refundable_tax_credits", "state_income_tax", "state_refundable_credits") if n in read]
print("Reads Pennsylvania's tax or credits:", bad or "no")
wrong = [r for r in rows if r[0] >= 2022 and (r[-1]["pa_cdcc"] > 0) != (r[-1]["cdcc"] > 0)]
print("State credit above zero exactly when the federal one is, 2022 on:", not wrong)
for row in rows:
    if not row[3] and not row[4]:
        print(row[0], row[1], "joint" if row[2] else "one parent", {k: round(v, 2) for k, v in row[-1].items()})
sys.exit(bool(bad or wrong))
