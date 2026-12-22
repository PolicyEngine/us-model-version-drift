"""For every state and every emergency-allotment month: is snap_normal_allotment the federal benefit alone?"""
import itertools, os
import numpy as np
import yaml
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem, Simulation

root = os.path.dirname(policyengine_us.__file__)
listed = yaml.safe_load(open(f"{root}/parameters/gov/usda/snap/emergency_allotment/in_effect.yaml"))
STATES = sorted(k for k in listed if len(k) == 2)
print(len(STATES), "jurisdictions:", " ".join(STATES), flush=True)
system = CountryTaxBenefitSystem()
P = system.parameters
YEARS = ("2020", "2021", "2022", "2023")
months = [f"{y}-{m:02d}" for y in YEARS for m in range(1, 13)]
months = [m for m in months if "2020-02" <= m <= "2023-04"]
# (unit size, maximum minus contribution)
KINDS = [(1, 0), (1, 20), (1, 100), (3, 0), (3, 1), (3, 29), (3, 200)]
rows = list(itertools.product(STATES, KINDS))
n = len(rows)
sit = {"people": {}, "households": {}, "spm_units": {}, "tax_units": {}, "families": {}, "marital_units": {}}
for i, (st, _) in enumerate(rows):
    p = f"p{i}"
    sit["people"][p] = {"age": {y: 70 for y in YEARS}}
    sit["households"][f"h{i}"] = {"members": [p], "state_code": {y: st for y in YEARS}}
    for e in ("spm_units", "tax_units", "families", "marital_units"):
        sit[e][f"{e}{i}"] = {"members": [p]}
sim = Simulation(tax_benefit_system=system, situation=sit)
size = np.array([k[0] for _, k in rows])
x = np.array([k[1] for _, k in rows], dtype=float)
differ, zero_paid, wrong, cents, on_cells = [], [], [], [], 0
for month in months:
    snap = P(month + "-01").gov.usda.snap
    for region in ("CONTIGUOUS_US", "AK_URBAN", "AK_RURAL_1", "AK_RURAL_2", "HI", "GU", "VI"):
        for s in range(1, 9):
            v = float(snap.max_allotment.main[region][str(s)])
            if abs(v - round(v)) > 1e-6:
                cents.append((month, region, s, v))
    sim.set_input("is_snap_eligible", month, np.ones(n, dtype=bool))
    sim.set_input("snap_unit_size", month, size)
    mx = sim.calculate("snap_max_allotment", month)
    sim.set_input("snap_expected_contribution", month, mx - x)
    federal = np.maximum(sim.calculate("snap_min_allotment", month), x)
    normal = sim.calculate("snap_normal_allotment", month)
    emergency = sim.calculate("snap_emergency_allotment", month)
    ea = snap.emergency_allotment
    for i, (st, k) in enumerate(rows):
        on = bool(ea.allowed) and bool(ea.in_effect[st])
        on_cells += on
        if abs(normal[i] - federal[i]) > 0.005:
            differ.append((month, st, "EA" if on else "no EA", k, float(federal[i]), float(normal[i]), float(emergency[i])))
        if federal[i] == 0 and emergency[i] > 0:
            zero_paid.append((month, st, k, float(emergency[i])))
        want = max(float(ea.minimum), mx[i] - federal[i]) if on and federal[i] >= 1 else 0
        if abs(emergency[i] - want) > 0.005:
            wrong.append((month, st, k, float(federal[i]), float(normal[i]), float(emergency[i]), float(want)))
print(f"{months[0]} to {months[-1]}; {n} households a month; {on_cells} household-months with emergency allotments on")
print("maximum allotments with cents:", cents)
print("differs from the federal benefit while emergency allotments are on (month, state, _, (size, max - contribution), federal, normal, emergency):")
for d in differ:
    if d[2] == "EA": print("  ", d)
rest = [d for d in differ if d[2] != "EA"]
print("differs with no emergency allotment:", sorted({(d[0], d[1]) for d in rest}))
print("zero federal benefit but an emergency allotment:", len(zero_paid), "household-months in", len({z[1] for z in zero_paid}), "jurisdictions;", zero_paid[:1])
print("emergency allotment not equal to the rule:", len(wrong), "; with a federal benefit above zero:")
for r in wrong:
    if r[3] > 0: print("  ", r)
print("DONE")
