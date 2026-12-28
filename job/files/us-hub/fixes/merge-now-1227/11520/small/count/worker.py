"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <this folder>."""
import json, sys, time
from collections import defaultdict

sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us.system import system  # noqa: E402

Simulation = policyengine_us.Simulation
start = time.time()
say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
V = system.variables
CALCULATED = lambda n: any(getattr(V[n], k, None) for k in ("formulas", "adds", "subtracts"))
DEFAULTS = ("child_support_expense", "alimony_expense", "alimony_income", "child_support_received", "qualified_dividend_income", "self_employment_income_before_lsr",
            "own_children_in_household", "childcare_attending_days_per_month", "childcare_hours_per_day", "is_disabled", "weekly_hours_worked_before_lsr")
used = set()


def when(name, year, value):
    if V[name].definition_period == "month": return {f"{year}-{m:02d}": value for m in range(1, 13)}
    return {str(year): value}


def place(s, name, h, defaults=False, position=0):
    y = h["year"]; keys = []; adults = h["adults"]
    known = any(a["role"] not in ("parent", "spouse") for a in adults)  # with another adult at home, the parents enter how many children they have
    children = len(h["kids"]) + h["older"]
    def person(key, **entries):
        used.update(entries); row = {v: when(v, y, x) for v, x in entries.items()}
        if defaults:
            for v in DEFAULTS:
                if not CALCULATED(v): row.setdefault(v, when(v, y, False if V[v].value_type is bool else 0))
        s["people"][key] = row; keys.append(key)
    for i, a in enumerate(adults):
        e = dict(age=a["age"], employment_income_before_lsr=float(a["wages"]))
        if a["business"]: e["self_employment_income_before_lsr"] = float(a["business"])
        if a["dividends"]: e["qualified_dividend_income"] = float(a["dividends"])
        if a["alimony_in"]: e["alimony_income"] = float(a["alimony_in"])
        if a["child_support_in"]: e["child_support_received"] = float(a["child_support_in"])
        if a["child_support"]: e["child_support_expense"] = float(a["child_support"] * 12)
        if a["alimony"]: e["alimony_expense"] = float(a["alimony"] * 12)
        if a["role"] in H.PARENT:
            e["weekly_hours_worked_before_lsr"] = 40
            if known: e["own_children_in_household"] = children
        person(f"{name}_a{i}", **e)
    grown = list(keys)
    for i, age in enumerate(h["kids"]):
        person(f"{name}_k{i}", age=age, childcare_attending_days_per_month=20, childcare_hours_per_day=8, ma_ccfa_care_provider_type="CENTER_BASED_CARE")
    for i in range(h["older"]): person(f"{name}_o{i}", age=8 + i % 5)
    small = keys[len(grown):]
    pair = [k for k, a in zip(grown, adults) if a["role"] in ("parent", "spouse")]; rest = [(k, a) for k, a in zip(grown, adults) if a["role"] not in ("parent", "spouse")]
    s["marital_units"][name] = {"members": pair}; s["tax_units"][name] = {"members": pair + small}
    for k, _ in rest: s["marital_units"][k] = {"members": [k]}; s["tax_units"][k] = {"members": [k]}
    for k in small: s["marital_units"][k] = {"members": [k]}
    apart = [k for k, a in rest if a["role"] == "roommate" and position % 2]
    unit = {"members": [k for k in keys if k not in apart], "spm_unit_pre_subsidy_childcare_expenses": {str(y): float(h["price"] * len(h["kids"]) * 12)}}
    extra = {}
    if h["enrolled"]: extra["ma_ccfa_enrolled"] = True
    if h["tafdc"]: extra["receives_tanf"] = True
    if h["total"] is not None: extra["ma_ccfa_countable_income"] = float(h["total"])
    if defaults: [extra.setdefault(v, False) for v in ("ma_ccfa_enrolled", "receives_tanf")]
    used.update(extra); unit.update({v: when(v, y, x) for v, x in extra.items()})
    s["spm_units"][name] = unit; s["families"][name] = {"members": list(unit["members"])}
    for k in apart: s["spm_units"][k] = {"members": [k]}; s["families"][k] = {"members": [k]}
    house = {"members": keys, "state_code": {str(y): h["state"]}, "county_str": when("county_str", y, h["county"] if h["state"] == "MA" else "ALBANY_COUNTY_NY")}
    if h["homeless"] or defaults: house["is_homeless"] = {str(y): h["homeless"]}
    s["households"][name] = house


NAMES = ("ma_ccfa_total_copay", "ma_ccfa")


def run(rows, neighbours=False, defaults=False):
    """(fees, aid) of the twelve months for each home; a home that enters the family total stands in a simulation of its own kind."""
    out = [None] * len(rows); groups = defaultdict(list)
    for i, h in enumerate(rows): groups[(h["year"], h["total"] is not None)].append(i)
    for (year, total), which in groups.items():
        s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
        for i in which:
            if neighbours:
                n = H.neighbour(i, year)
                if total: n["total"] = H.F(6500)
                place(s, f"n{i}", n)
            place(s, f"h{i}", rows[i], defaults, i)
        sim = Simulation(situation=s); unit = {k: j for j, k in enumerate(s["spm_units"])}
        got = [[sim.calculate(n, f"{year}-{m:02d}") for m in range(1, 13)] for n in NAMES]
        for i in which: out[i] = [[round(float(x[unit[f"h{i}"]]), 4) for x in g] for g in got]
    return out


result = {}
SETS = H.sets()
for key, rows in SETS.items():
    result[key] = run(rows); say(key, len(rows))
    result[key + " | second household first"] = run(rows, neighbours=True); say(key, "with a second household first")
one = [h for h in SETS["payers 2026"] + SETS["ordinary 2026"]][::40]
result["alone"] = [run([h])[0] for h in one]
plain = [h for h in SETS["payers 2026"] + SETS["ordinary 2026"] if all(a["role"] in ("parent", "spouse") for a in h["adults"])][:150]
result["defaults"] = [run(plain), run(plain, defaults=True)]
say("alone and with every default entered")
print(LABEL, "calculated variables entered:", sorted(v for v in used if CALCULATED(v)))
json.dump(result, open(OUT, "w"))
