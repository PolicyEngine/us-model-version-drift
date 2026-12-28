"""ga_calc.py <core folder> <tree> <out.json> <plain|pairs|blanks|named|entries> <here>. Every person in a run enters the same calculated variable (social_security_retirement), so all homes of a year share a run."""
import collections, json, sys
core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402
import ga_homes as K  # noqa: E402
from policyengine_us import Simulation  # noqa: E402


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, tag, p = str(h["year"]), f"h{n}_", h["people"]
        names = [f"{tag}p{i}" for i in range(len(p))]
        for a, q in zip(names, p):
            e = {"age": q["age"], "tax_unit_role_input": q["role"], "social_security_retirement": 0, **q["income"]}
            if q["property"]:
                e["personal_property"] = q["property"]
            if mode == "blanks":
                e = {**{v: 0 for v in K.PLAIN}, "personal_property": 0, "receives_ssi": False, **e}
            s["people"][a] = {k: {y: v} for k, v in e.items()}
        s["families"][tag], s["spm_units"][tag] = {"members": names}, {"members": names}
        s["households"][tag] = {"members": names, "state_code": {y: "CA"}, "county_fips": {y: "06001"}}
        for u in sorted({q["unit"] for q in p}):
            s["tax_units"][f"{tag}t{u}"] = {"members": [a for a, q in zip(names, p) if q["unit"] == u]}
        for i, q in enumerate(p):
            if q["spouse"] is None or q["spouse"] > i:
                s["marital_units"][f"{tag}m{i}"] = {"members": [names[i]] + ([] if q["spouse"] is None else [names[q["spouse"]]])}
    return s


def run(homes, take):
    y = homes[0]["year"]; sim = Simulation(situation=situation(homes))
    grant, snap = (np.asarray(sim.calculate(v, y), dtype=float) for v in ("ca_ala_general_assistance", "snap"))
    aid = np.asarray(sim.calculate("ssi", y), dtype=float) + np.asarray(sim.calculate("ca_state_supplement_person", y), dtype=float)
    start = np.cumsum([0] + [len(h["people"]) for h in homes])
    return [dict(grant=round(float(grant[i]), 2), snap=round(float(snap[i]), 2), aid=[bool(x > 0) for x in aid[start[i]:start[i + 1]]]) for i in take]


found = {}
groups = collections.defaultdict(list)
if mode == "entries":
    for name, s, want, why in K.entries():
        sim = Simulation(situation=s); found[name] = round(float(sim.calculate("ca_ala_general_assistance", 2025)[0]), 2)
for h in {"named": K.named_homes, "entries": list}.get(mode, K.homes)():
    groups[h["year"]].append(h)
for y in sorted(groups):
    batch, take = groups[y], range(len(groups[y]))
    if mode == "pairs":
        batch = [x for n, h in enumerate(groups[y]) for x in (K.neighbour(h, n), h)]; take = range(1, len(batch), 2)
    found.update((h["id"], v) for h, v in zip(groups[y], run(batch, take), strict=True))
    print(mode, y, len(groups[y]), flush=True)
json.dump(found, open(out, "w"))
