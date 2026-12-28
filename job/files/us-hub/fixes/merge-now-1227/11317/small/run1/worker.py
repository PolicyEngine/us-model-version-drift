"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <folder with homes.py>. Every group stands in a simulation of its own; all homes of a group enter the same calculated variables."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
start = time.time()


def groups():
    """name -> (year, set, homes). Sets: wages (nothing calculated entered), premium (benchmark, payers and filing entered), income (the same with aca_magi entered, no wages), offer (benchmark and filing entered)."""
    g = {}
    for y in (2014, 2020, 2025, 2026):
        o = H.ordinary(y, 300, True, 1) + H.ordinary(y, 300, False, 1)
        g[f"{y} ordinary, wages only"] = (y, "wages", o); g[f"{y} ordinary, premium entered"] = (y, "premium", o)
    for y in (2014, 2020, 2026): g[f"{y} wide"] = (y, "wages", H.ordinary(y, 2500, True, 2) + H.ordinary(y, 2500, False, 2))
    for y in (2014, 2018, 2020, 2025, 2026, 2027): g[f"{y} limits"] = (y, "premium", H.limits(y, 150))
    for y in (2014, 2026): g[f"{y} limits, income entered"] = (y, "income", H.limits(y, 150))
    for y in (2015, 2025, 2026, 2027): g[f"{y} large"] = (y, "premium", H.large(y, 80) + H.large_ordinary(y, 150))
    for y in sorted({h["year"] for h in H.named()}): g[f"{y} named"] = (y, "premium", [h for h in H.named() if h["year"] == y])
    for y in H.OFFER: g[f"{y} offers"] = (y, "offer", H.offers(y))
    return g


NEXT = [((33, 31, 5), "AK", (31234.56, 22222.22)), ((50,), "TX", (25000.0,)), ((27, 3), "HI", (41111.11,)), ((61, 59), "FL", (0.0, 9000.4))]


def situation(rows, year, how, beside):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}; first, n = [], 0
    def put(name, ages, state, wages, slcsp, offer):
        nonlocal n
        m = []
        for i, age in enumerate(ages):
            p = {"age": {year: age}}
            w = wages[i] if i < len(wages) else 0
            if how != "income": p["employment_income"] = {year: w}
            if how in ("premium", "income"): p["pays_aca_premium"] = {year: True}
            if how == "offer": p["offered_esi"] = {year: i == 0 and offer is not None}; p["esi_self_only_required_contribution"] = {year: offer or 0 if i == 0 else 0}
            s["people"][f"{name}_{i}"] = p; m.append(f"{name}_{i}"); n += 1
        unit = {"members": m}
        if how != "wages": unit.update(slcsp={year: slcsp}, tax_unit_is_filer={year: True})
        if how == "income": unit["aca_magi"] = {year: round(sum(wages), 2)}
        couple = m[:2] if len(ages) > 1 and ages[1] > 18 else m[:1]
        s["tax_units"][name] = unit
        for k in ("families", "spm_units"): s[k][name] = {"members": m}
        s["marital_units"][name + "_m"] = {"members": couple}
        for q in m[len(couple):]: s["marital_units"][q + "_m"] = {"members": [q]}
        s["households"][name] = {"members": m, "state_code": {year: state}}
    for i, h in enumerate(rows):
        if beside:
            a, st, w = NEXT[i % 4]; put(f"n{i}", a, st, w, 8000, 1500.5 if how == "offer" and i % 2 else None)
        first.append(n); put(f"h{i}", h["ages"], h["state"], [c / 100 for c in h["wages"]], h["slcsp"], None if h["offer"] is None else h["offer"] / 100)
    return s, first


def values(rows, year, how, beside, wide=False):
    s, first = situation(rows, year, how, beside); sim = policyengine_us.Simulation(situation=s); out = {}
    names = ["aca_magi", "aca_fpg", "aca_magi_fraction", "aca_required_contribution_percentage"] + ([] if wide else ["aca_ptc"]) + (["offered_aca_disqualifying_esi"] if how == "offer" else [])
    for name in names:
        try: v = [float(x) for x in sim.calculate(name, year)]
        except Exception as e:
            out[name] = f"STOP {type(e).__name__}: {str(e)[:200]}"; continue
        v = [v[i] for i in first] if name.startswith("offered") else v[1::2] if beside else v
        assert len(v) == len(rows), (name, len(v), len(rows)); out[name] = [round(x, 6) for x in v]
    return out


result = {}
for name, (year, how, rows) in groups().items():
    wide = name.endswith("wide"); result[name] = values(rows, year, how, False, wide)
    if not wide: result[name + " | beside another household"] = values(rows, year, how, True)
    print(LABEL, name, len(rows), f"{time.time() - start:.0f} s", flush=True)
for name in ("2014 named", "2026 named", "2027 named"):    # each of these homes alone in a simulation
    year, how, rows = groups()[name]; one = [values([h], year, how, False) for h in rows]
    result[name + " | alone"] = {k: [o[k][0] for o in one] if not any(isinstance(o[k], str) for o in one) else "STOP" for k in one[0]}
json.dump(result, open(OUT, "w"))
print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
