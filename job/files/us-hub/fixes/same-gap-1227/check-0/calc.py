"""calc.py TREE NAME LABEL OUT [alone]: the homes of homes.py on one checkout, one month; or the chosen homes alone, month by month."""
import collections, json, random, sys, time
import numpy as np
import homes as H
TREE, NAME, LABEL, OUT = sys.argv[1:5]
import policyengine_us
from policyengine_us import Simulation
from policyengine_us.system import system
V = system.variables
VAR, YEAR, MONTH = H.PROGS[LABEL]


def situation(hs):
    s = {p: {} for p in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for i, h in enumerate(hs):
        n = lambda p: f"h{i}_{p}"
        for p, d in h["people"].items():
            s["people"][n(p)] = {k: {YEAR: x + 1000 * (i + 1) if k in ("person_id", "parent_1_id", "parent_2_id") else x} for k, x in d.items() if k in V}
        everybody = [n(p) for p in h["people"]]
        s["households"][f"h{i}"] = {"members": everybody, "state_code": {YEAR: H.STATE[LABEL]}}
        s["families"][f"h{i}"] = {"members": everybody}
        for j, g in enumerate(h["tax"]):
            s["tax_units"][f"h{i}_{j}"] = {"members": [n(p) for p in g], **{k: {YEAR: x} for k, x in h["taxd"].items()}}
        for j, g in enumerate(h["spm"]):
            s["spm_units"][f"h{i}_{j}"] = {"members": [n(p) for p in g]}
            if VAR == "dc_ccsp":
                s["spm_units"][f"h{i}_{j}"]["spm_unit_pre_subsidy_childcare_expenses"] = {YEAR: 14400 * sum("childcare_attending_days_per_month" in h["people"][p] for p in g)}
        for j, g in enumerate(h["mar"] or []):
            s["marital_units"][f"h{i}_{j}"] = {"members": [n(p) for p in g]}
    if hs[0]["mar"] is None:
        del s["marital_units"]
    return s


def per_home(sim, hs, month):
    x = np.asarray(sim.calculate(VAR, month), dtype=float)
    size = [len(h["people"]) if V[VAR].entity.key == "person" else len(h["spm"]) for h in hs]
    assert len(x) == sum(size), (len(x), sum(size))
    return [float(part.sum()) for part in np.split(x, np.cumsum(size)[:-1])]


def safe(hs):
    try:
        return per_home(Simulation(situation=situation(hs)), hs, MONTH)
    except Exception as x:
        said = f"{type(x).__name__}: {str(x)[:200]}"
        safe.failed += 1
        if len(hs) <= 4 or safe.failed > 40:
            return [said] * len(hs)
        half = len(hs) // 2
        return safe(hs[:half]) + safe(hs[half:])
safe.failed = 0

began = time.time()
if len(sys.argv) > 5:
    out = []
    for name, h in json.load(open(f"{OUT}/alone-{LABEL}.json")):
        try:
            sim = Simulation(situation=situation([h]))
            out.append((name, sum(per_home(sim, [h], f"{YEAR}-{m:02d}")[0] for m in range(1, 13))))
        except Exception as x:
            out.append((name, f"{type(x).__name__}: {str(x)[:150]}"))
    json.dump(out, open(f"{OUT}/alone-{LABEL}-{NAME}.json", "w"))
else:
    todo = {}
    for e in H.entries(LABEL):
        todo[e["key"]] = e["home"]
        k = H.law_of(e)
        for one in k if isinstance(k, list) else [k]:
            if H.is_home(one):
                todo.setdefault(H.canon(one), one)
    pools = collections.defaultdict(list)
    for key, h in todo.items():
        pools[H.signature(h)].append((key, h))
    result = {}
    for pool in pools.values():
        for at in range(0, len(pool), 400):
            part = pool[at:at + 400]
            result.update(zip([k for k, _ in part], safe([h for _, h in part])))
    off = []
    for key in random.Random(3).sample(sorted(todo), 6):
        x = safe([todo[key]])[0]
        if isinstance(x, str) or isinstance(result[key], str) or abs(x - result[key]) > 0.02:
            off.append((key[:200], result[key], x))
    json.dump(result, open(f"{OUT}/{NAME}-{LABEL}.json", "w"))
    print(NAME, LABEL, len(pools), "pools", len(todo), "homes; failed groups", safe.failed, "; 6 homes alone that differ from their pool:", len(off), off[:2])
print(NAME, LABEL, policyengine_us.__file__, "done in", round(time.time() - began), "s")
