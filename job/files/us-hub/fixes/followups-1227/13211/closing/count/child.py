"""The grants of the homes with one version of the model. argv: the version's folder, the homes, the named homes, the output."""
import json, os, re, sys
repo, homes_file, named_file, out = sys.argv[1:5]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import policyengine_us
from policyengine_us import Simulation
import sweep_homes_wa
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
PT = "wa_tanf_attends_school_part_time"; MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]; homes = json.load(open(homes_file)); groups, result = {}, {}
for i, h in enumerate(homes): groups.setdefault(("sweep", *sweep_homes_wa.way_of(h)) if h["part"] == "sweep" else ("part", tuple(sorted(h["rows"][0])), tuple(sorted(h["unit"]))), []).append(i)
def put(name, v):
    if v == "January": return {m: i == 0 for i, m in enumerate(MONTHS)}
    if v == "after January": return {m: i > 0 for i, m in enumerate(MONTHS)}
    return {m: v for m in MONTHS} if name in ("ssi", "receives_ssi", "is_tanf_enrolled", "wa_tanf_is_new_applicant") else {"2026": v}
def of_sweep(hs):
    s = sweep_homes_wa.situation(hs)
    for j, h in enumerate(hs):
        for x, q in enumerate(h["people"]): s["people"][f"h{j}p{x}"][PT] = {"2026": q.get("student") == "part" and q["age"] == 18}
    return s
def of_part(hs):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; first = 0
    for j, h in enumerate(hs):
        names = [f"h{j}p{x}" for x in range(len(h["rows"]))]
        for name, row in zip(names, h["rows"]): s["people"][name] = {k: put(k, v + first if k in ("person_id", "parent_1_id", "parent_2_id") and v else v) for k, v in row.items()}
        first += len(names); paired = {x for w in h["wed"] for x in w}
        for u, w in enumerate([*h["wed"], *[[x] for x in range(len(names)) if x not in paired]]): s["marital_units"][f"h{j}m{u}"] = {"members": [names[x] for x in w]}
        alone = [x for x, r in enumerate(h["rows"]) if not r["is_tax_unit_dependent"]]; filers = next((w for w in h["wed"] if alone[0] in w), [alone[0]]); others = [x for x in alone if x not in filers]
        s["tax_units"][f"h{j}t0"] = {"members": [names[x] for x in range(len(names)) if x not in others]}
        for x in others: s["tax_units"][f"h{j}t{x}"] = {"members": [names[x]]}
        s["spm_units"][f"h{j}spm"] = {"members": names, **{k: put(k, v) for k, v in h["unit"].items()}}; s["families"][f"h{j}fam"] = {"members": names}; s["households"][f"h{j}hh"] = {"members": names, "state_code": {"2026": "WA"}}
    return s
for key, mine in sorted(groups.items(), key=str):
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; hs = [homes[i] for i in group]; sim = Simulation(situation=(of_sweep if key[0] == "sweep" else of_part)(hs)); units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        got = {g: {m: np.asarray(sim.calculate(g, f"2026-{m:02d}"), float) for m in (1, 11)} for g in ("wa_tanf", "wa_sfa", "wa_tanf_assistance_unit_size")}
        for k, j in enumerate(units): result[group[j]] = {**{str(m): round(float(got["wa_tanf"][m][k] + got["wa_sfa"][m][k]), 2) for m in (1, 11)}, "size": int(got["wa_tanf_assistance_unit_size"][11][k])}
        if key[1] == "worked out":
            people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]; ssi = {m: np.asarray(sim.calculate("ssi", f"2026-{m:02d}"), float) for m in (1, 11)}
            for k in sorted(range(len(people)), key=lambda k: people[k]): result[group[people[k][0]]].setdefault("ssi", []).append({m: round(float(ssi[m][k]), 2) for m in (1, 11)})
    print(key[0], key[1] if key[0] == "sweep" else "", len(mine), flush=True)
named = []
for c in json.load(open(named_file)):
    sim = Simulation(situation=c["input"]); named.append({v: {m: round(float(sim.calculate(v, m).sum()), 2) for m in ms} for v, ms in c["main"].items()})
json.dump(dict(homes=[result[i] for i in range(len(homes))], named=named), open(out, "w"))
