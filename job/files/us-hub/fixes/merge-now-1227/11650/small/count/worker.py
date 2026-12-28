"""One version of the model: worker.py <tree> <core folder> <label> <result file> <this folder>.

Homes that enter the same variables for the same periods share a simulation, so nobody's entry adds a year for anybody else ("plain").
Then each home stands after a second household that enters wages and TANF for three years ("after"), or before one ("before"), and all homes of a year stand together ("all").
Homes that enter a calculated variable (is_tanf_enrolled, childcare_expenses, monthly tanf_gross_earned_income) never share a simulation with homes that don't.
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
    """{person: {variable: {period: value}}}, and the family's entries."""
    y, people = h["year"], {}
    months = lambda k: [f"{y + k}-{m:02d}" for m in range(1, 13)]  # noqa: E731
    for i, a in enumerate(h["adults"]):
        p = {"age": {y: a["age"]}}
        wages = {y + k: w for k, w in a["wages"].items()}
        if h.get("monthly"):
            p["tanf_gross_earned_income"] = {k: w for k, w in h["monthly"].items()} if i == 0 else {}
        elif h.get("both_sources"):
            p["employment_income_before_lsr"] = wages
            p["self_employment_income_before_lsr"] = {k: 0 for k in wages}
        elif wages:
            p["self_employment_income_before_lsr" if a["own"] else h.get("name", "employment_income_before_lsr")] = wages
        if a["hours"]: p["weekly_hours_worked_before_lsr"] = {y: a["hours"]}
        if a["pension"]: p["social_security_retirement"] = {y: a["pension"]}
        if a["outside"]: p["ok_tanf_adult_outside_case"] = {y: True}
        people[f"adult{i}"] = p
    for i, age in enumerate(h["kids"]):
        p = {"age": {y: age}}
        if i == 0 and h["support"]: p["child_support_received"] = {y: h["support"]}
        if i < 3 and h["care"]: p["pre_subsidy_childcare_expenses"] = {y: h["care"] / 3}
        people[f"kid{i}"] = p
    unit = {}
    if h["tanf"] or h.get("tanf_months"):
        if h["how"] == "enrolled":
            unit["is_tanf_enrolled"] = {m: True for m in h.get("tanf_months") or [m for k in h["tanf"] for m in (months(k)[-1:] if k == -1 else months(k))]}
        else:
            unit["receives_tanf"] = {y + k: True for k in h["tanf"]}
    if "false_before" in h: unit["receives_tanf"] = {y - 1: False, **unit.get("receives_tanf", {})}
    if h["care"] or h.get("care_entry"): unit["childcare_expenses"] = {y: h["care"]}
    if h.get("defaults"):
        for p in people.values():
            for name in ("employment_income_before_lsr", "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr", "weekly_hours_worked_before_lsr", "child_support_received", "social_security_retirement"):
                p.setdefault(name, {}).setdefault(y, 0)
            p.setdefault("ok_tanf_adult_outside_case", {}).setdefault(y, False)
        unit.setdefault("receives_tanf", {}).setdefault(y, False)
    return people, unit


def pattern(h):
    people, unit = entries(h)
    return tuple(sorted({(name, str(when)) for p in (*people.values(), unit) for name, v in p.items() for when in v}))


def simulate(rows):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    for n, h in enumerate(rows):
        people, unit = entries(h)
        tag = f"h{n}_"
        names = [tag + p for p in people]
        s["people"].update({tag + p: v for p, v in people.items()})
        own = [i for i, a in enumerate(h["adults"]) if a["role"] == "grandparent at home"]
        first = [tag + f"adult{i}" for i in range(len(h["adults"])) if i not in own]
        s["tax_units"][tag] = {"members": first + [p for p in names if "_kid" in p]}
        s["marital_units"][tag] = {"members": first}
        for i in own: s["tax_units"][tag + f"g{i}"] = s["marital_units"][tag + f"g{i}"] = {"members": [tag + f"adult{i}"]}
        for p in names:
            if "_kid" in p: s["marital_units"][p] = {"members": [p]}
        s["families"][tag] = {"members": names}
        s["spm_units"][tag] = {"members": names, **unit}
        s["households"][tag] = {"members": names, "state_code": {h["year"]: "OK"}}
    return policyengine_us.Simulation(situation=s)


def values(rows, take=None, more=False):
    try:
        sim, y = simulate(rows), rows[0]["year"]
        months = [np.asarray(sim.calculate("ok_tanf", f"{y}-{m:02d}"), dtype=np.float64) for m in range(1, 13)]
        assert all(len(m) == len(rows) for m in months)
        got = [[round(float(sum(m[i] for m in months)), 2), *(round(float(months[k][i]), 2) for k in (0, 3))] for i in range(len(rows))]
        if more: sim.calculate("household_net_income", y); sim.calculate("snap", y)     # only to see a stop
    except Exception as e:  # a stop is a result here
        got = [[f"STOP {type(e).__name__}: {str(e)[:150]}"] * 3] * len(rows)
    return got if take is None else [got[i] for i in take]


def calculated(h): return ("care" if h["care"] else "") + (h["how"] if h["how"] == "enrolled" else "") + ("monthly" if h.get("monthly") else "")


homes, result = H.all_homes(), collections.defaultdict(dict)
groups = collections.defaultdict(list)
for h in homes: groups[(h["year"], calculated(h), pattern(h))].append(h)
print(LABEL, len(homes), "homes in", len(groups), "groups of the same entries", flush=True)
for (year, kind, _), rows in sorted(groups.items(), key=lambda g: str(g[0])):
    result["plain"].update({h["id"]: v for h, v in zip(rows, values(rows, more=len(rows) > 60), strict=True)})
print(LABEL, "plain", f"{time.time() - start:.0f} s", flush=True)
sets = collections.defaultdict(list)
for h in homes: sets[(h["year"], calculated(h))].append(h)


def beside(h, i): return H.neighbour(h["year"], h["how"] if h["tanf"] else ("enrolled" if "enrolled" in calculated(h) else "receives"), ("steady", "starts")[i % 2], care=300 if h["care"] else 0)


for (year, kind), rows in sorted(sets.items()):
    for mode, order in (("after", 1), ("before", 0)):
        batch = [x for i, h in enumerate(rows) for x in ((beside(h, i), h) if order else (h, beside(h, i)))]
        result[mode].update({h["id"]: v for h, v in zip(rows, values(batch, range(order, len(batch), 2)), strict=True)})
    result["all"].update({h["id"]: v for h, v in zip(rows, values(rows), strict=True)})
    print(LABEL, year, kind or "plain entries", len(rows), "homes, beside others", f"{time.time() - start:.0f} s", flush=True)

if LABEL == "new":
    # Each on its own, and with one second household: every home with a name, every 6th job start, every 25th other home.
    some = [h for h in homes if h["block"] == "named"] + [h for h in homes if h["block"] == "job starts"][::6] + [h for h in homes if h["block"] in ("ordinary", "recipients at work")][::25]
    for i, h in enumerate(some):
        result["single"][h["id"]] = values([h])[0]
        result["single, one household before it"][h["id"]] = values([beside(h, i), h], [1])[0]
    print(LABEL, "single", len(some), f"{time.time() - start:.0f} s", flush=True)
    fill = [h for h in homes if not calculated(h)][:: len(homes) // 90]
    for year in H.YEARS:
        rows = [h for h in fill if h["year"] == year]
        result["defaults"].update({h["id"]: v for h, v in zip(rows, values([{**h, "defaults": True} for h in rows]), strict=True)})

# Odd entries, each alone and after a second household: what the entry says for the months around the start.
odd = {}
for y in H.YEARS:
    base = lambda **more: H.home("odd", y, [H.adult(35, 10800, 20)], [8], (-1, 0), **more)  # noqa: B023, E731
    prior = lambda *m: [f"{y - 1}-{k:02d}" for k in m]  # noqa: B023, E731
    this = lambda *m: [f"{y}-{k:02d}" for k in m]  # noqa: B023, E731
    odd[f"{y} employment_income entered instead"] = base(name="employment_income")
    odd[f"{y} TANF false for the year before, true now"] = {**base(), "tanf": (0,), "false_before": True}
    odd[f"{y} TANF entered for the year before only"] = {**base(), "tanf": (-1,), "adults": [H.adult(35, {-1: 0, 0: 10800}, 20)]}
    odd[f"{y} the same, child of 3, $6,000, 25 hours"] = {**H.home("odd", y, [H.adult(30, 6000, 25)], [3], (-1,))}
    odd[f"{y} monthly: $0 in December, $900 from January to June"] = {**base(how="enrolled"), "monthly": {prior(12)[0]: 0, **{m: 900 for m in this(1, 2, 3, 4, 5, 6)}}, "tanf_months": prior(12) + this(1, 2, 3, 4, 5, 6)}
    odd[f"{y} monthly: December blank, $900 from January to June"] = {**base(how="enrolled"), "monthly": {m: 900 for m in this(1, 2, 3, 4, 5, 6)}, "tanf_months": prior(12) + this(1, 2, 3, 4, 5, 6)}
    odd[f"{y} monthly: $900 from November to June"] = {**base(how="enrolled"), "monthly": {m: 900 for m in prior(11, 12) + this(1, 2, 3, 4, 5, 6)}, "tanf_months": prior(11, 12) + this(1, 2, 3, 4, 5, 6)}
    odd[f"{y} monthly: start in November, three months end in January"] = {**base(how="enrolled"), "monthly": {prior(10)[0]: 0, **{m: 900 for m in prior(11, 12) + this(1, 2, 3, 4, 5, 6)}}, "tanf_months": prior(10, 11, 12) + this(1, 2, 3, 4, 5, 6)}
    odd[f"{y} monthly: start in April"] = {**base(how="enrolled"), "monthly": {**{m: 0 for m in this(1, 2, 3)}, **{m: 900 for m in this(4, 5, 6, 7, 8)}}, "tanf_months": this(1, 2, 3, 4, 5, 6, 7, 8)}
for name, h in odd.items():
    other = {**H.neighbour(h["year"], h["how"], "steady")}
    if h.get("monthly"):
        y = h["year"]
        every = [f"{y - 1}-{k:02d}" for k in range(1, 13)] + [f"{y}-{k:02d}" for k in range(1, 13)]
        other = {**other, "both_sources": False, "monthly": {m: 500 for m in every}, "tanf_months": every}
    result["odd"][name] = [values([h])[0], values([other, h], [1])[0], values([h, other], [0])[0]]
if LABEL != "main":
    for y in (2012, 2014, 2015, 2019, 2020, 2021):      # no new stop in years without the rule
        h = H.home("old", y, [H.adult(35, {-1: 0, 0: 10800}, 20)], [8], (-1, 0))
        result["old years"][str(y)] = values([h])[0]
else:
    for y in (2012, 2014, 2015, 2019, 2020, 2021):
        result["old years"][str(y)] = values([H.home("old", y, [H.adult(35, {-1: 0, 0: 10800}, 20)], [8], (-1, 0))])[0]
json.dump(result, open(OUT, "w"))
print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
