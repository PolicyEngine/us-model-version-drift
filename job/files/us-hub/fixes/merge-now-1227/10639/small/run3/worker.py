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
EXEMPT = "ca_oc_general_relief_exempt_vehicle_equity"
GROUPS = ("tax_units", "families", "spm_units", "marital_units", "households")
DEFAULTS = {"people": dict(bank_account_assets=0, stock_assets=0, bond_assets=0, social_security_retirement=0, employment_income_before_lsr=0, is_separated_under_decree=False, child_support_expense=0, alimony_expense=0),
            "households": dict(household_vehicles_value=0, household_vehicles_debt=0, household_vehicles_equity=0), "spm_units": {EXEMPT: -1}}
used = set()


def when(name, year, value):
    if V[name].definition_period == "month": return {f"{year}-{m:02d}": value for m in range(1, 13)}
    return {str(year): value}


def put(row, year, **entries):
    for name, value in entries.items():
        if name in V: used.add(name); row[name] = when(name, year, value)  # main has no input for the exempt vehicle


def place(s, name, h, defaults=False):
    y, keys = h["year"], []
    for i, p in enumerate(h["people"]):
        key = f"{name}_{i}"; row = {}; keys.append(key)
        put(row, y, age=p["age"], **{v: float(a) for v, a in zip(("bank_account_assets", "stock_assets", "bond_assets"), p["accounts"])})
        if p["ss"]: put(row, y, social_security_retirement=float(p["ss"] * 12))
        if p["wages"]: put(row, y, employment_income_before_lsr=float(p["wages"]))
        if h["place"] == "CO" and h["decree"] and h["entered"]: put(row, y, is_separated_under_decree=True)
        s["people"][key] = row
    pair = h["place"] == "OC" or h["tie"] == "couple"
    joint = pair and not (h["place"] == "CO" and (h["decree"] or h["home"] == "apart"))
    homes = [keys] if h["place"] == "OC" or h["home"] == "same" else [[k] for k in keys]
    for g, parts in (("marital_units", [keys] if pair else [[k] for k in keys]), ("tax_units", [keys] if joint else [[k] for k in keys]), ("spm_units", homes), ("families", homes), ("households", homes)):
        for j, members in enumerate(parts): s[g][f"{name}_{j}"] = {"members": members}
    for j in range(len(homes)): put(s["households"][f"{name}_{j}"], y, state_code="CO" if h["place"] == "CO" else "CA")
    if h["place"] == "OC":
        house, unit, e = s["households"][f"{name}_0"], s["spm_units"][f"{name}_0"], y - 1 if h["early"] else y
        put(house, y, county_str="ORANGE_COUNTY_CA")
        if h["cars"]: put(house, e, household_vehicles_value=float(sum(v for v, _ in h["cars"])))
        loans = float(sum(l for _, l in h["cars"]))
        if loans and h["debt_entered"]: put(house, e, household_vehicles_debt=loans)
        if h["equity"] is not None: put(house, e, household_vehicles_equity=float(h["equity"]))
        if h["exempt"] is not None: put(unit, e, **{EXEMPT: float(h["exempt"])})
    if defaults:
        for g, d in DEFAULTS.items():
            for row in [s[g][k] for k in (keys if g == "people" else [f"{name}_{j}" for j in range(len(homes))])]:
                put(row, y, **{v: x for v, x in d.items() if v not in row and v in V and not CALCULATED(v)})


def run(rows, neighbours=False, defaults=False):
    """The year's Old Age Pension or General Relief of each home. Colorado and Orange County, and early entries, stand in simulations of their own."""
    out = [None] * len(rows); groups = defaultdict(list)
    for i, h in enumerate(rows): groups[(h["year"], h["place"], h.get("early", False))].append(i)
    for (year, where, _), which in groups.items():
        s = {k: {} for k in ("people", *GROUPS)}
        for i in which:
            if neighbours: place(s, f"n{i}", H.neighbour(rows[i], i))
            place(s, f"h{i}", rows[i], defaults)
        sim = Simulation(situation=s); months = [f"{year}-{m:02d}" for m in range(1, 13)]
        x = sum(sim.calculate("co_oap" if where == "CO" else "ca_oc_general_relief", m).astype(float) for m in months)
        at = {k: j for j, k in enumerate(s["people" if where == "CO" else "spm_units"])}
        for i in which: out[i] = round(sum(float(x[at[f"h{i}_{j}"]]) for j in range(len(rows[i]["people"]) if where == "CO" else 1)), 4)
    return out


def splits():
    out = []; rows = H.splits(); groups = defaultdict(list)
    for i, r in enumerate(rows): groups[r[:3]].append(i)
    out = [None] * len(rows)
    for (state, year, name), which in groups.items():
        s = {k: {} for k in ("people", *GROUPS)}
        for i in which:
            k = [f"h{i}_a", f"h{i}_b"]
            for key, age, money in zip(k, (70, 68), rows[i][4:]): s["people"][key] = {"age": {str(year): age}, "bank_account_assets": {str(year): money}}
            for g in GROUPS: s[g][f"h{i}"] = {"members": k}
            s["households"][f"h{i}"]["state_code"] = {str(year): state}
        x = Simulation(situation=s).calculate(name, f"{year}-01"); at = {k: j for j, k in enumerate(s["people"])}
        for i in which: out[i] = [bool(x[at[f"h{i}_a"]]), bool(x[at[f"h{i}_b"]])]
    return out


def elsewhere(neighbours=False):
    rows = H.elsewhere(); out = [None] * len(rows)
    for year in H.YEARS:
        s = {k: {} for k in ("people", *GROUPS)}; which = [i for i, r in enumerate(rows) if r[1] == year]
        for i in which:
            state, _, adults, kids, car = rows[i]; keys = []
            if neighbours: place(s, f"n{i}", H.neighbour(H.co(year, "", []), i))
            for j, (age, accounts, wages, ss) in enumerate(adults):
                row = {}; put(row, year, age=age, **{v: float(a) for v, a in zip(("bank_account_assets", "stock_assets", "bond_assets"), accounts)})
                if wages: put(row, year, employment_income_before_lsr=float(wages))
                if ss: put(row, year, social_security_retirement=float(ss))
                s["people"][f"h{i}_{j}"] = row; keys.append(f"h{i}_{j}")
            grown = list(keys)
            for j, age in enumerate(kids): s["people"][f"h{i}_k{j}"] = {"age": {str(year): age}}; keys.append(f"h{i}_k{j}")
            for g in ("tax_units", "families", "spm_units", "households"): s[g][f"h{i}"] = {"members": list(keys)}
            s["marital_units"][f"h{i}"] = {"members": grown}
            for k in keys[len(grown):]: s["marital_units"][k] = {"members": [k]}
            put(s["households"][f"h{i}"], year, state_code=state)
            if car: put(s["households"][f"h{i}"], year, household_vehicles_value=float(car))
        x = Simulation(situation=s).calculate("household_net_income", year); at = {k: j for j, k in enumerate(s["households"])}
        for i in which: out[i] = round(float(x[at[f"h{i}"]]), 2)
    return out


result = {}
SETS = H.sets()
for key, rows in SETS.items():
    result[key] = run(rows); result[key + " | second household first"] = run(rows, neighbours=True); say(key, len(rows), "alone and with a second household first")
some = (SETS["ordinary Colorado 2026"] + SETS["ordinary Orange County 2026"] + SETS["rare"])[::18]
result["alone"] = [run([h])[0] for h in some]
plain = SETS["ordinary Colorado 2026"][:60] + SETS["ordinary Orange County 2026"][:60] + SETS["rare"][:60]
result["defaults"] = [run(plain), run(plain, defaults=True)]
say("alone and with every default entered")
result["splits"] = splits(); say("splits")
result["elsewhere"] = elsewhere(); say("elsewhere"); result["elsewhere | second household first"] = elsewhere(True); say("elsewhere with a second household first")
print(LABEL, "calculated variables entered:", sorted(v for v in used if CALCULATED(v)), "| index of the exempt vehicle's value:", V[EXEMPT].uprating if EXEMPT in V else "no such input")
json.dump(result, open(OUT, "w"))
