"""Prints one JSON line for each made-up home of the outside reading: the amounts at this tree."""
import json, sys
from policyengine_us import Simulation

def fam(i, wage, ages, state, year, head_age=36, unit=None, person=None, child=None, home=None, group="", **k):
    people = {f"p{i}": {"age": {year: head_age}, "employment_income": {year: wage}, "is_tax_unit_head": {year: True}, **{a: {year: b} for a, b in (person or {}).items()}}}
    for n, a in enumerate(ages):
        people[f"c{i}_{n}"] = {"age": {year: a}, "is_tax_unit_dependent": {year: True}, **{a2: {year: b} for a2, b in ((child or [{}] * len(ages))[n]).items()}}
    m = list(people)
    return dict(people=people, spm=dict(members=m, **(unit or {})), tax=dict(members=m, **({"filing_status": {year: "HEAD_OF_HOUSEHOLD" if ages else "SINGLE"}} if k.get("status") else {})), hh=dict(members=m, state_code={year: state}, **{a: {year: b} for a, b in (home or {}).items()}))

def situation(homes):
    s = dict(people={}, spm_units={}, tax_units={}, families={}, households={})
    for n, h in enumerate(homes):
        s["people"].update(h["people"]); s["spm_units"][f"s{n}"] = h["spm"]; s["tax_units"][f"t{n}"] = h["tax"]; s["households"][f"h{n}"] = h["hh"]; s["families"][f"f{n}"] = {"members": h["hh"]["members"]}
    return s

def show(what, values):
    print("VALUE " + json.dumps([what, values]), flush=True)

def go(label, names, homes, year, outputs):
    try:
        sim = Simulation(situation=situation(homes))
    except Exception as e:
        show(f"{label}", "STOPS: " + str(e)[:160]); return
    for o in outputs:
        var, per = o if isinstance(o, tuple) else (o, year)
        try:
            v = sim.calculate(var, per); ent = sim.tax_benefit_system.variables[var].entity.key
            v = [x.item() if hasattr(x, "item") else x for x in v]
            if ent == "person":
                k = 0; got = []
                for h in homes:
                    n = len(h["people"]); got.append(v[k:k + n]); k += n
            else:
                got = v
            for name, g in zip(names, got):
                show(f"{label} | {name} | {var} {per}", [round(x, 2) if isinstance(x, float) else x for x in g] if isinstance(g, list) else round(g, 2) if isinstance(g, float) else g)
        except Exception as e:
            show(f"{label} | all | {var} {per}", "STOPS: " + " ".join(str(e).split())[:200])

months = lambda y: [f"{y}-{m:02d}" for m in range(1, 13)]
def oregon(year, rows, extra=()):
    homes = [fam(i, w, range(2, n + 1), "OR", year, unit=dict(housing_cost={year: 24000}, childcare_expenses={year: 24000}, tanf={m: 0 for m in months(year)}, snap_utility_allowance={m: 0 for m in months(year)}), home=dict(household_vehicles_value=0)) for i, (n, w) in enumerate(rows)]
    go(f"Oregon {year}", [f"{n} people, {w:,}" for n, w in rows], homes, year, ["snap", *[("snap", f"{year}-{m}") for m in ("02", "06", "11")], "wic", "free_school_meals", "reduced_price_school_meals", "household_net_income", *extra])
near = [(2, 29639), (4, 44963), (5, 52619), (6, 60275), (7, 67955), (8, 75647), (9, 83351)]
big = [(9, 83340), (10, 91044), (10, 91056), (10, 91068), (11, 98748), (12, 106452)]
oregon(2015, big); oregon(2016, big + near); oregon(2017, big)
oregon(2019, [(9, 88512), (9, 88524), (10, 96684), (10, 96696), (11, 104856), (11, 104868), (12, 113028), (12, 113040)])
oregon(2026, [(9, 119292), (10, 134160), (10, 134172), (11, 145524), (11, 145536), (12, 156888)])
simple = lambda i, st, y, **k: fam(i, 4000, [9], st, y, head_age=35, status=True, **k)
flag = "is_parent_for_medicaid_nfc"
for y in (2014, 2015):
    S = ["MT", "HI", "CA", "OR"]
    go(f"Medicaid {y} together", S, [simple(i, st, y) for i, st in enumerate(S)], y, [flag])
    for st in S: go(f"Medicaid {y} alone", [st], [simple(0, st, y)], y, [flag])
    go(f"Medicaid {y} without children", S, [fam(i, 4000, [], st, y, status=True) for i, st in enumerate(S)], y, [flag])
    und, dec = {"immigration_status": "UNDOCUMENTED"}, {"takes_up_medicaid_if_eligible": False}
    go(f"Medicaid {y} child without coverage", ["MT undocumented", "HI declines", "CA undocumented"], [simple(0, "MT", y, child=[und]), simple(1, "HI", y, child=[dec]), simple(2, "CA", y, child=[und])], y, [flag])
for y in (2015, 2018, 2019, 2020, 2021, 2022, 2023):
    foster = dict(was_in_foster_care=True, taxable_private_pension_income=16000)
    go(f"California {y}", ["alone", "with a child of 4", "wages 10,000 only"], [fam(0, 14000, [], "CA", y, head_age=24, person=foster), fam(1, 14000, [4], "CA", y, head_age=24, person=foster), fam(2, 10000, [], "CA", y, head_age=24, person=dict(was_in_foster_care=True))], y, ["ca_foster_youth_tax_credit", "ca_refundable_credits", "ca_eitc", "ca_yctc", "household_net_income"])
go("Table bands 2026", ["two children", "four children"], [fam(0, 18205, [13, 2], "CA", 2026), fam(1, 14806, [4, 7, 19, 4], "CA", 2026, child=[{}, {}, {"is_full_time_student": True}, {}])], 2026, ["ca_eitc"])
go("Hawaii 2016", ["child of 13 declines"], [fam(0, 19560, [13], "HI", 2016, child=[{"takes_up_medicaid_if_eligible": False}])], 2016, [flag, "medicaid", "premium_tax_credit"])
print("VALUES DONE")
