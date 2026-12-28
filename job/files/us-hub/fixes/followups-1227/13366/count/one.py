"""One version of the model on the made-up homes: one.py <tree> <core> <out> <date or no date>"""
import json, sys, time

tree, core, out, dates = sys.argv[1:5]
sys.path[:0] = [core, tree, "/w/us-hub-count"]
import homes
import policyengine_us
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
Y, K = 2026, [f"2026-{k:02d}" for k in range(1, 13)]


def situation(rows):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "households", "marital_units", "families")}
    for i, h in enumerate(rows):
        people = {}
        for j, m in enumerate(h["mothers"]):
            p = {"age": {Y: m["age"]}, "is_female": {Y: True}, "is_mother": {Y: True}, "employment_income": {Y: m["wages"]}, "medicaid_enrolled": {Y: False}, "under_60_days_postpartum": {Y: h.get("yes", True)},
                 "takes_up_wic_if_eligible": {k: n + 1 in m["months"] for n, k in enumerate(K)}}
            if dates == "date":
                p["ri_pregnancy_end_date"] = {Y: "%d-%02d-%02d" % m["end"]}
            if h.get("control", "").endswith("breastfeeding"):
                p["is_breastfeeding"] = {Y: True}
            if h.get("control", "").endswith("pregnant"):
                p["is_pregnant"] = {Y: True}
            people[f"m{j}_{i}"] = p
        if h["child"] is not None:
            people[f"c_{i}"] = {"age": {Y: h["child"]}, "medicaid_enrolled": {Y: False}}
        if h["infant"] is not None:
            people[f"i_{i}"] = {"age": {Y: h["infant"]}, "medicaid_enrolled": {Y: False}, "is_in_foster_care": {k: n + 1 in h["foster"] for n, k in enumerate(K)}}
        ids = list(people)
        s["people"].update(people)
        s["tax_units"][f"t{i}"] = {"members": ids}
        s["spm_units"][f"s{i}"] = {"members": ids, "snap": {k: 0 for k in K}, "tanf": {Y: 0}}
        s["families"][f"f{i}"] = {"members": ids}
        s["households"][f"h{i}"] = {"members": ids, "state_code": {Y: h["state"]}}
        for one in ids:
            s["marital_units"]["m" + one] = {"members": [one]}
    return s


R = {}
for name, rows in (("random", homes.random_homes()), ("placed", homes.placed()), ("controls", homes.controls())):
    if dates == "date" and name == "controls":
        continue
    t = time.time()
    s = situation(rows)
    sim = Simulation(situation=s)
    months = [[float(v) for v in sim.calculate("wic", k)] for k in K]
    cats = [[str(v) for v in sim.calculate("wic_category", k).decode_to_str()] for k in K]
    names = list(s["people"])
    R[name] = {n: dict(wic=[m[j] for m in months], cat=[c[j] for c in cats]) for j, n in enumerate(names)}
    print(name, len(rows), "homes", len(names), "people", round(time.time() - t), "s", flush=True)
json.dump(R, open(out, "w"))
