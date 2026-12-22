"""Main against the change, on made-up households: eligibility worked out by the model, other programs, and four reforms or supplied values."""
import collections, gc, os, sys, time
import numpy as np
import yaml
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem, Simulation

t0 = time.time()
root = os.path.dirname(policyengine_us.__file__)
W = os.path.dirname(os.path.dirname(root))
def cls(path, name):
    ns = {}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns[name]
FOLDER = f"{root}/variables/gov/usda/snap"
# Main's two formulas, saved from the commit the change starts from.
MAIN = [f"{W}/out/scripts/main_code/main_snap_emergency_allotment.py", f"{W}/out/scripts/main_code/main_snap_allotment_before_eligibility.py"]
NAMES = ["snap_emergency_allotment", "snap_allotment_before_eligibility"]
VARS = {"main": [cls(p, n) for p, n in zip(MAIN, NAMES)], "change": [cls(f"{FOLDER}/{n}.py", n) for n in NAMES]}
def use(system, name):
    for v in VARS[name]:
        system.replace_variable(v)
system = CountryTaxBenefitSystem()
print(f"ready {time.time()-t0:.0f}s", flush=True)

# USDA's maximums for the 48 states and DC, typed from its yearly tables.
MAXES = {"2020-03": ([194, 355, 509, 646, 768, 921, 1018, 1164], 146, 16), "2020-10": ([204, 374, 535, 680, 807, 969, 1071, 1224], 153, 16),
         "2021-01": ([234, 430, 616, 782, 929, 1114, 1232, 1408], 176, 19), "2021-10": ([250, 459, 658, 835, 992, 1190, 1316, 1504], 188, 20),
         "2022-10": ([281, 516, 740, 939, 1116, 1339, 1480, 1691], 211, 23)}
def table(month):
    return MAXES[max(k for k in MAXES if k <= month)]
YEARS = (2020, 2021, 2022, 2023)
def situation(rows):
    s = {k: {} for k in ("people", "households", "spm_units", "tax_units", "families", "marital_units")}
    for i, (st, ages, monthly) in enumerate(rows):
        m = []
        for j, a in enumerate(ages):
            n = f"p{i}_{j}"; m.append(n)
            s["people"][n] = {"age": {y: a for y in YEARS}, "is_in_k12_school": {y: 5 <= a < 18 for y in YEARS}}
            if j == 0: s["people"][n]["employment_income"] = {y: monthly * 12 for y in YEARS}
            s["marital_units"][n] = {"members": [n]}
        s["households"][f"h{i}"] = {"members": m, "state_code": {y: st for y in YEARS}}
        s["spm_units"][f"s{i}"] = {"members": m, "tanf": {y: 0 for y in YEARS}}
        s["tax_units"][f"t{i}"] = {"members": m}; s["families"][f"f{i}"] = {"members": m}
    return s
ea = yaml.safe_load(open(f"{root}/parameters/gov/usda/snap/emergency_allotment/in_effect.yaml"))
STATES = sorted(k for k in ea if len(k) == 2)
def in_effect(st, month):
    if not "2020-03" <= month <= "2023-02": return False
    v = False
    for d, x in sorted((str(d), x) for d, x in ea[st].items()):
        if d <= month + "-01": v = x if isinstance(x, bool) else x["value"]
    return bool(v)
AGES = {1: [40], 2: [35, 8], 3: [35, 8, 4], 4: [35, 34, 8, 4], 9: [40, 38, 16, 14, 12, 10, 8, 6, 2]}
FPL = {1: 1073, 2: 1452, 3: 1830, 4: 2208, 9: 4101}
rows = [(st, AGES[n], round(FPL[n] * f)) for st in STATES for n in AGES for f in (0, 0.7, 1.0, 1.15, 1.25, 1.45, 1.6, 1.8, 1.95)]
MONTHS = ["2020-03", "2020-04", "2020-11", "2021-02", "2021-05", "2021-11", "2022-07", "2022-11", "2023-02", "2023-03"]
sit = situation(rows)
res = {}
for name in VARS:
    use(system, name)
    sim = Simulation(tax_benefit_system=system, situation=sit)
    for m in MONTHS:
        res[name, m] = {x: np.array(sim.calculate(x, m)).astype(float) for x in ("snap_emergency_allotment", "snap", "is_snap_eligible", "snap_normal_allotment", "snap_expected_contribution", "snap_unit_size")}
    del sim; gc.collect()
    print(name, f"{time.time()-t0:.0f}s", flush=True)
lost, bad, over, up = collections.Counter(), [], [], []
size1 = np.array([len(r[1]) for r in rows])
for m in MONTHS:
    a, b = res["main", m], res["change", m]
    mx, extra, low = table(m)
    floor = 95 if m >= "2021-04" else 0
    for i, (st, ages, inc) in enumerate(rows):
        d = b["snap_emergency_allotment"][i] - a["snap_emergency_allotment"][i]
        if d < 0: lost[st, len(ages), m] += 1
        if d > 0: up.append((m, st, len(ages), inc, a["snap"][i], b["snap"][i]))
        if st in ("AK", "HI", "GU", "VI"): continue
        n = len(ages); top = mx[min(n, 8) - 1] + max(0, n - 8) * extra
        fed = max(top - b["snap_expected_contribution"][i], (22 if low == 23 else low) if n <= 2 else 0)
        want = max(floor, top - fed) if b["is_snap_eligible"][i] and fed >= 1 and in_effect(st, m) else 0
        if abs(want - b["snap_emergency_allotment"][i]) > 0.01: bad.append((m, st, n, inc, want, b["snap_emergency_allotment"][i], a["snap_emergency_allotment"][i], b["snap_unit_size"][i]))
print(len(rows), "households,", len(MONTHS), "months; allotment above zero (main, change):", sum(int((res["main", m]["snap_emergency_allotment"] > 0).sum()) for m in MONTHS), sum(int((res["change", m]["snap_emergency_allotment"] > 0).sum()) for m in MONTHS))
print("lost by unit size:", dict(collections.Counter({k: 0 for k in AGES}) + sum((collections.Counter({k[1]: v}) for k, v in lost.items()), collections.Counter())))
print("states with a household that loses it:", len({k[0] for k in lost}), sorted({k[0] for k in lost}))
print("states with none:", sorted(set(STATES) - {k[0] for k in lost}))
print("rises:", up[:12])
print("not the hand-typed rule (48 states and DC):", len(bad), bad[:12], flush=True)

# What else moves for families that lose it.
who = [(st, [35, 8, 4], inc) for st, inc in (("WA", 3600), ("ID", 1960), ("NY", 2700), ("TX", 2900), ("NC", 3600), ("WI", 3500), ("MD", 3600), ("FL", 3500), ("PA", 2900), ("SD", 1900), ("DC", 3500), ("AZ", 3300))]
LIST = """snap wic lifeline acp ebb free_school_meals reduced_price_school_meals school_meal_net_subsidy is_head_start_categorically_eligible head_start early_head_start
id_grocery_credit wa_eceap_eligible meets_wic_categorical_eligibility meets_school_meal_categorical_eligibility is_lifeline_eligible is_acp_eligible is_approved_for_free_or_reduced_price_school_meals
pell_grant_simplified_formula_applies spm_unit_benefits household_benefits household_net_income household_state_benefits ny_heap wi_wheap dc_liheap_payment md_meap fl_liheap az_liheap sd_liheap id_liheap state_income_tax household_tax""".split()
LIST = [x for x in LIST if x in system.variables]
sit2 = situation(who); got = {}
for name in VARS:
    use(system, name)
    sim = Simulation(tax_benefit_system=system, situation=sit2)
    for x in LIST:
        for y in ("2020", "2021", "2022", "2023"):
            try: got[name, x, y] = np.array(sim.calculate(x, y, map_to="spm_unit")).astype(float)
            except Exception as e: got[name, x, y] = None; print("  skip", x, y, type(e).__name__, str(e)[:80]) if name == "main" and y == "2022" else None
    del sim; gc.collect()
print("families of three that change, main -> change:")
for x in LIST:
    for y in ("2020", "2021", "2022", "2023"):
        a, b = got["main", x, y], got["change", x, y]
        if a is None or b is None: continue
        ch = [f"{who[i][0]} {a[i]:.0f}->{b[i]:.0f}" for i in range(len(who)) if abs(a[i] - b[i]) > 0.5 or (a[i] > 0) != (b[i] > 0)]
        if ch: print("  ", y, x, "; ".join(ch))
print(f"{time.time()-t0:.0f}s", flush=True)

# A regular benefit supplied by the caller that is above the calculated one.
for name in VARS:
    use(system, name)
    s = situation([("WA", [35, 8, 4], 2900)] * 2)
    s["spm_units"]["s1"]["snap_normal_allotment"] = {"2022-01": 300}
    sim = Simulation(tax_benefit_system=system, situation=s)
    print("supplied regular benefit of 300,", name, {x: np.array(sim.calculate(x, "2022-01")).tolist() for x in ("snap_max_allotment", "snap_normal_allotment", "snap_emergency_allotment", "snap")})
# Minnesota's file starts emergency allotments in April 2020; Maryland paid its supplement in March 2020.
for name in VARS:
    use(system, name)
    s = {k: {} for k in ("people", "households", "spm_units", "tax_units", "families", "marital_units")}
    for i, (st, cost) in enumerate((("MN", 100), ("MD", 174), ("MD", 300))):
        s["people"][f"p{i}"] = {"age": {2020: 70}}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], "state_code": {2020: st}}
        s["spm_units"][f"s{i}"] = {"members": [f"p{i}"], "is_snap_eligible": {m: True for m in ("2020-03", "2020-04")}, "snap_expected_contribution": {m: cost for m in ("2020-03", "2020-04")}}
        for e in ("tax_units", "families", "marital_units"): s[e][f"{e}{i}"] = {"members": [f"p{i}"]}
    sim = Simulation(tax_benefit_system=system, situation=s)
    print("MN, MD, MD in March and April 2020,", name, {x: [np.array(sim.calculate(x, m)).tolist() for m in ("2020-03", "2020-04")] for x in ("snap_normal_allotment", "snap_emergency_allotment", "snap")})
# The old whole-dollar uplift as a reform.
P = system.parameters.gov.usda.snap
P.low_allotment_uplift.update(period="year:2022:1", value=[1, 3, 5]); system._clear_parameter_caches(system.parameters)
for name in VARS:
    use(system, name)
    s = situation([("WA", [35, 8, 4], 0)]); s["spm_units"]["s0"]["snap_expected_contribution"] = {"2022-01": 657}
    sim = Simulation(tax_benefit_system=system, situation=s)
    print("uplift reform,", name, {x: np.array(sim.calculate(x, "2022-01")).tolist() for x in ("snap_normal_allotment", "snap_emergency_allotment", "snap")})
# Emergency allotments switched back on in 2024 with one parameter.
P.emergency_allotment.allowed.update(period="year:2024:3", value=True); system._clear_parameter_caches(system.parameters)
for name in VARS:
    use(system, name)
    s = {k: {} for k in ("people", "households", "spm_units", "tax_units", "families", "marital_units")}
    for i, st in enumerate(("NJ", "DC", "MD", "WA")):
        s["people"][f"p{i}"] = {"age": {2024: 70}}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], "state_code": {2024: st}}
        s["spm_units"][f"s{i}"] = {"members": [f"p{i}"], "is_snap_eligible": {"2024-02": True}, "snap_expected_contribution": {"2024-02": 400}}
        for e in ("tax_units", "families", "marital_units"): s[e][f"{e}{i}"] = {"members": [f"p{i}"]}
    sim = Simulation(tax_benefit_system=system, situation=s)
    print("2024-02, allotments allowed again, NJ DC MD WA,", name, {x: np.array(sim.calculate(x, "2024-02")).tolist() for x in ("snap_max_allotment", "snap_normal_allotment", "snap_emergency_allotment", "snap")})
print(f"DONE {time.time()-t0:.0f}s")
