"""One version of the model: worker.py <tree> <core folder> <label> <result file> <this folder>.

Homes that enter the same variables for the same periods share a simulation, so nobody's entry changes what another home left blank ("alone").
Then each of these groups stands after one second household, once for each kind of second household. "single" is a sample in a simulation of its own.
"""
import collections, json, sys, time

sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import numpy as np  # noqa: E402
import policyengine_us  # noqa: E402

start = time.time()


def entries(h):
    """People and family entries of a home."""
    y, people, unit = h["year"], [], {}
    each = lambda k: [f"{y + k}-{m:02d}" for m in range(1, 13)]  # noqa: E731
    for a in h["adults"]:
        p = {"age": {y - 1: a["age"], y: a["age"]}, "weekly_hours_worked_before_lsr": {y: a["hours"]}}
        if a["wages"]: p["self_employment_income_before_lsr" if a["own"] else "employment_income_before_lsr"] = {y + k: v for k, v in a["wages"].items()}
        if a["months"]: p["tanf_gross_earned_income"] = {f"{y + k}-{m:02d}": v for (k, m), v in a["months"].items()}
        if a["told"]: p["ok_tanf_adult_outside_case"] = {y: True}
        people.append(p)
    for i, age in enumerate(h["kids"]):
        p = {"age": {y - 1: age, y: age}}
        if i == 0 and h["support"]: p["child_support_received"] = {y: h["support"]}
        if h["bill"] and h["bill_on"] == "child" and i == 0: p["pre_subsidy_childcare_expenses"] = {y: h["bill"]}
        if h.get("subsidized"): p.update(childcare_hours_per_day={y: 8}, childcare_attending_days_per_month={y: 20})
        people.append(p)
    if h["how"] == "enrolled": unit["is_tanf_enrolled"] = {m: True for k in h["tanf"] for m in each(k)}
    elif h["tanf"]: unit["receives_tanf"] = {y + k: True for k in h["tanf"]}
    if h["bill"] and h["bill_on"] == "unit": unit["spm_unit_pre_subsidy_childcare_expenses"] = {y: h["bill"]}
    if h["bill"] and h["bill_on"] == "net": unit["childcare_expenses"] = {y: h["bill"]}
    if h.get("subsidized"): unit["meets_ccdf_activity_test"] = {y: True}
    if h.get("defaults"):                                        # what the website stores: every plain default, for the year itself
        for p in people:
            for name in ("employment_income_before_lsr", "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr", "weekly_hours_worked_before_lsr", "child_support_received"): p.setdefault(name, {}).setdefault(y, 0)
            p.setdefault("ok_tanf_adult_outside_case", {}).setdefault(y, False)
        unit.setdefault("receives_tanf", {}).setdefault(y, False)
        unit.setdefault("spm_unit_pre_subsidy_childcare_expenses", {}).setdefault(y, 0)
    for name, v in h.get("also", {}).items(): unit[name] = v
    return people, unit, [a["grand"] for a in h["adults"]]


def neighbour(y, e):
    each = lambda k: [f"{y + k}-{m:02d}" for m in range(1, 13)]  # noqa: E731
    public = e.get("public")
    parent = {"age": {y - 1: 30, y: 30}, "employment_income" if public else "employment_income_before_lsr": {y - 1: 6000, y: 6000}, "weekly_hours_worked" if public else "weekly_hours_worked_before_lsr": {y: 40}}
    kid = {"age": {y - 1: 8, y: 8}}
    if e.get("dec"): parent["tanf_gross_earned_income"] = {each(-1)[-1]: 500}
    if e.get("last"): parent["tanf_gross_earned_income"] = {m: 500 for m in each(-1)}
    if e.get("jan"): parent["tanf_gross_earned_income"] = {each(0)[0]: 500}
    if e.get("other"): parent["tanf_gross_unearned_income"] = {each(0)[0]: 10}
    if e.get("charge"): kid["pre_subsidy_childcare_expenses"] = {y: 600}
    if e.get("age"): kid["monthly_age"] = {m: 8 for m in each(0)}
    unit = {"is_tanf_enrolled": {m: True for m in (*each(-1), *each(0))}} if e.get("enrolled") else {"receives_tanf": {y - 1: True} if e.get("last_tanf") else {y - 1: True, y: True}}
    if e.get("net"): unit["childcare_expenses"] = {y: 600}
    return [parent, kid], unit, [False]


def simulate(year, rows):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    for n, (people, unit, grand) in enumerate(rows):
        names = [f"h{n}_{i}" for i in range(len(people))]
        s["people"].update(zip(names, people))
        filers = [names[i] for i, g in enumerate(grand) if not g]
        s["tax_units"][f"h{n}"] = {"members": filers + names[len(grand):]}
        s["marital_units"][f"h{n}"] = {"members": filers}
        for i, g in enumerate(grand):
            if g: s["tax_units"][f"h{n}g{i}"] = {"members": [names[i]]}; s["marital_units"][f"h{n}g{i}"] = {"members": [names[i]]}
        for p in names[len(grand):]: s["marital_units"][p] = {"members": [p]}
        s["families"][f"h{n}"] = {"members": list(names)}
        s["spm_units"][f"h{n}"] = {"members": list(names), **unit}
        s["households"][f"h{n}"] = {"members": list(names), "state_code": {year - 1: "OK", year: "OK"}}
    return policyengine_us.Simulation(situation=s)


def values(year, rows, skip=0, more=False):
    """[year, January, April] for each home."""
    try:
        sim = simulate(year, rows)
        months = [np.asarray(sim.calculate("ok_tanf", f"{year}-{m:02d}"), dtype=np.float64) for m in range(1, 13)]
        assert all(len(m) == len(rows) for m in months)
        got = [[round(float(sum(m[i] for m in months)), 2), round(float(months[0][i]), 2), round(float(months[3][i]), 2)] for i in range(len(rows))]
        if more: sim.calculate("snap", year); sim.calculate("household_net_income", year)          # only to see a stop
    except Exception as e:  # a stop is a result here
        got = [[f"STOP {type(e).__name__}: {str(e)[:150]}"] * 3] * len(rows)
    return got[skip:]


def pattern(h):
    people, unit, _ = entries(h)
    return h["year"], str(sorted({(name, str(when)) for p in (*people, unit) for name, v in p.items() for when in v}))


homes, result, groups = H.all_homes(), collections.defaultdict(dict), collections.defaultdict(list)
for h in homes: groups[pattern(h)].append(h)
print(LABEL, len(homes), "homes in", len(groups), "groups of the same entries", flush=True)
for (year, _), rows in groups.items():
    result["alone"].update({h["id"]: v for h, v in zip(rows, values(year, [entries(h) for h in rows], more=len(rows) > 40), strict=True)})
print(LABEL, "alone", f"{time.time() - start:.0f} s", flush=True)
for kind, e in H.NEIGHBOURS.items():
    for (year, _), rows in groups.items():
        result[kind].update({h["id"]: v for h, v in zip(rows, values(year, [neighbour(year, e), *(entries(h) for h in rows)], 1), strict=True)})
    print(LABEL, "after:", kind, f"{time.time() - start:.0f} s", flush=True)
for h in [h for h in homes if h["block"] == "named" and h["year"] == 2026]:
    result["single"][h["id"]] = values(2026, [entries(h)])[0]
    for kind, e in H.NEIGHBOURS.items():                         # the other order: the home first
        result["before: " + kind][h["id"]] = values(2026, [entries(h), neighbour(2026, e)])[0]
plain = collections.defaultdict(list)
for h in homes:
    if h["how"] == "receives" and h["bill_on"] == "unit" and not any(a["months"] for a in h["adults"]): plain[pattern({**h, "defaults": True})].append(h)
for (year, _), rows in plain.items(): result["defaults"].update({h["id"]: v for h, v in zip(rows, values(year, [entries({**h, "defaults": True}) for h in rows]), strict=True)})
# Entries of one family that contradict each other.
months = lambda *m: [f"2026-{k:02d}" for k in m]  # noqa: E731
new_worker, young = (next(h for h in homes if h["year"] == 2026 and h["kind"] == k) for k in ("child 8, $10,800 now, year before blank", "child 2, $7,200, 22 hours"))
for text, h in {
    "TANF for the year, is_tanf_enrolled false for February": {**new_worker, "also": {"is_tanf_enrolled": {"2025-12": True, "2026-01": True, "2026-02": False, "2026-03": True, "2026-04": True}}},
    "TANF for the year, is_tanf_enrolled false for every month, child 2, 22 hours": {**young, "also": {"is_tanf_enrolled": {m: False for m in months(*range(1, 13))}}},
}.items(): result["odd"][text] = values(2026, [entries(h)])[0]
json.dump(result, open(OUT, "w"))
print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
