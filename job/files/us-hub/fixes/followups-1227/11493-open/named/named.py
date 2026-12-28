"""Named homes, each alone, on one version of the model. Arguments: tree, core folder. By hand: January 2026, dollars a month."""
import json, os, sys
TREE, CORE = sys.argv[1:3]; sys.path[:0] = [CORE, TREE]; os.chdir(TREE)
import numpy as np, policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(TREE + "/")
Y = "2026"; W, B = "employment_income_before_lsr", "self_employment_income_before_lsr"
part = {"is_in_k12_school": False, "is_part_time_college_student": True}; full = {"is_in_k12_school": False, "is_full_time_college_student": True}; left = {"is_in_k12_school": False}
no = {"is_in_k12_school": False}
def home(people, county="ARLINGTON_COUNTY_VA", couple=False, unit=None):
    names = [f"p{i}" for i in range(len(people))]; mates = [names[:2], *[[n] for n in names[2:]]] if couple else [[n] for n in names]
    group = {"members": names}
    return {"people": {n: {k: ({f"{Y}-{m:02d}": v for m in range(1, 13)} if k == "va_tanf_is_qualifying_student" else {Y: v}) for k, v in p.items()} for n, p in zip(names, people)},
            "marital_units": {f"m{i}": {"members": m} for i, m in enumerate(mates)}, "tax_units": {"t": group}, "families": {"f": group}, "spm_units": {"s": {**group, **{k: {Y: v} for k, v in (unit or {}).items()}}},
            "households": {"h": {**group, "state_name": {Y: "VA"}, "county_str": {Y: county}}}}
P = lambda **k: {"age": 40, **no, **k}
HOMES = {   # name: (home, by law in January 2026: under the regulation)
    "A parent without income, 17 in college part-time with $700 a month": (home([P(), {"age": 17, W: 8400, **part}]), 489),
    "A in Pittsylvania County (Group II)": (home([P(), {"age": 17, W: 8400, **part}], "PITTSYLVANIA_COUNTY_VA"), 385),
    "B as A, left school": (home([P(), {"age": 17, W: 8400, **left}]), 96),
    "C as A, college full-time": (home([P(), {"age": 17, W: 8400, **full}]), 489),
    "D as A, nothing entered about school": (home([{"age": 40}, {"age": 17, W: 8400}]), 489),
    "E parent with $700 a month, student with $600": (home([P(**{W: 8400}), {"age": 17, W: 7200, **part}]), 96),
    "F parent with $700 a month, student with a business loss of $200": (home([P(**{W: 8400}), {"age": 17, B: -2400, **part}]), 96),
    "G parent with $700 a month, children of 6 and 9, student with $1,000": (home([P(**{W: 8400}), {"age": 6, "is_in_k12_school": True}, {"age": 9, "is_in_k12_school": True}, {"age": 17, W: 12000, **part}]), 299),
    "H as A, the student is 18, child of 9 at home": (home([P(), {"age": 18, W: 8400, **part}, {"age": 9, "is_in_k12_school": True}]), 194),
    "I student of 17 heads the home, husband of 19 without income, baby, not entered as head": (home([{"age": 17, W: 8400, **part}, {"age": 19, **no}, {"age": 0, **no}], couple=True), 194),
    "I with is_household_head for the student": (home([{"age": 17, W: 8400, "is_household_head": True, **part}, {"age": 19, "is_household_head": False, **no}, {"age": 0, "is_household_head": False, **no}], couple=True), 194),
    "J as A, less than half-time, so no college entry": (home([P(), {"age": 17, W: 8400, **left}]), 489),
    "J with va_tanf_is_qualifying_student true for the student": (home([P(va_tanf_is_qualifying_student=False), {"age": 17, W: 8400, "va_tanf_is_qualifying_student": True, **left}]), 489),
    "K as A, with va_tanf_is_qualifying_student false for both (manual 305.1: $96)": (home([P(va_tanf_is_qualifying_student=False), {"age": 17, W: 8400, "va_tanf_is_qualifying_student": False, **part}]), 489),
    "L as A, is_part_time_college_student false entered for the parent too": (home([P(is_part_time_college_student=False), {"age": 17, W: 8400, **part}]), 489),
}
for name, (s, law) in HOMES.items():
    try:
        sim = Simulation(situation=s); month = lambda v: round(float(np.sum(sim.calculate(v, "2026-01"))), 2); year = lambda v: round(float(np.sum(sim.calculate(v, Y))), 2)
        print("HOME", json.dumps([name, {"law": law, "va_tanf 2026-01": month("va_tanf"), "gross 2026-01": month("va_tanf_gross_income"), "va_tanf": year("va_tanf"), "snap": year("snap"), "net income": year("household_net_income")}]), flush=True)
    except Exception as e: print("HOME", json.dumps([name, f"{type(e).__name__} {str(e)[-300:]}"]), flush=True)
