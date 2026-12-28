"""Eight kinds of run: an ordinary family of four in Oregon and in Florida, alone and beside another household, November 2026."""
import sys
from policyengine_us import Simulation

MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
SHOW = ["snap_gross_income", "snap_net_income_pre_shelter", "snap_utility_allowance", "snap_excess_shelter_expense_deduction", "snap_net_income", "snap_max_allotment", "snap"]


def home(name, state, wages, unit=None, person=None, first=None):
    ids = [f"{name}{i}" for i in range(4)]
    people = {i: {"age": {"2026": age}} for i, age in zip(ids, (35, 36, 9, 4))}
    for i, wage in zip(ids, wages):
        people[i]["employment_income"] = {"2026": wage}
    people[ids[0]].update({k: {"2026": v} for k, v in (person or {}).items()})
    people[ids[1]].update({k: {"2026": v} for k, v in (first or {}).items()})
    spm = {"members": ids}
    for k, v in (unit or {}).items():
        spm[k] = {m: v for m in MONTHS} if k in ("snap_utility_allowance", "tanf") else {"2026": v}
    return {"people": people, "spm_units": {name: spm}, "tax_units": {name: {"members": ids}}, "families": {name: {"members": ids}},
            "households": {name: {"members": ids, "state_code": {"2026": state}}}}


def run(label, homes, period="2026-11"):
    whole = {}
    for h in homes:
        for k, v in h.items():
            whole.setdefault(k, {}).update(v)
    sim = Simulation(situation=whole)
    names = list(whole["spm_units"])
    got = {v: sim.calculate(v, period) for v in SHOW}
    cost, year = sim.calculate("housing_cost", 2026), sim.calculate("snap", 2026)
    for i, n in enumerate(names):
        print(f"{label:<58}| {n:<9}| housing {float(cost[i]):>7.0f} | " + " | ".join(f"{float(got[v][i]):.2f}" for v in SHOW) + f" | year {float(year[i]):.0f}", flush=True)


def pair(entry="rent", amount=24_000):
    where = {"unit": {entry: amount}} if entry == "housing_cost" else {"person": {entry: amount}}
    return [home("oregon", "OR", (30_000, 0), **where), home("florida", "FL", (30_000, 0), **where)]


REVIEW = {"housing_cost": 36_000, "childcare_expenses": 12_000, "snap_utility_allowance": 0, "tanf": 0}
print("columns after housing cost of the year:", ", ".join(SHOW))
for h in pair():
    run("alone, rent 24,000", [h])
run("the two together, rent 24,000", pair())
run("beside a home with all four entries of the review", pair() + [home("other", "OR", (65_536.16, 463.84), REVIEW, first={"immigration_status_str": "UNDOCUMENTED"} if "status" in sys.argv else None)])
for key, value in REVIEW.items():
    run(f"beside a home that enters only {key}", pair() + [home("other", "OR", (65_536.16, 463.84), {key: value})])
run("beside a home that enters only rent", pair() + [home("other", "OR", (65_536.16, 463.84), person={"rent": 36_000})])
run("beside a home that enters nothing but wages", pair() + [home("other", "OR", (65_536.16, 463.84))])
run("all three enter housing_cost", pair("housing_cost") + [home("other", "OR", (65_536.16, 463.84), REVIEW)])
run("family enters pre_subsidy_rent, other home enters rent", pair("pre_subsidy_rent") + [home("other", "OR", (65_536.16, 463.84), person={"rent": 36_000})])
run("family alone, housing_cost 0", [home("oregon", "OR", (30_000, 0), {"housing_cost": 0})])
for amount in (9_600, 12_000, 18_000, 19_860):
    run(f"alone, rent {amount:,}", pair("rent", amount))
run("wages 15,000 each, rent 24,000", [home("oregon", "OR", (15_000, 15_000), person={"rent": 24_000}), home("florida", "FL", (15_000, 15_000), person={"rent": 24_000})])
