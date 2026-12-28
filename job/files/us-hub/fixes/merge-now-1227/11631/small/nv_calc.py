"""nv_calc.py <core folder> <tree> <out.json> <mode> <here>: the model's yearly Nevada cash aid and the unit size in January and December for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs, flag, listed: the same with another household before each home (an ordinary one; one that enters the citizenship flag;
one that enters the status in its calculated form). defaults: every plain input that a home leaves out gets its default, as on the website. single: a home alone in a run.
Homes that enter different calculated variables never share a run in plain, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import nv_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
SIZE = "nv_tanf_standard_unit_size"
FILL = {K.WAGE: 0, K.BANK: 0, K.STATUS: "CITIZEN", K.MONTH: 0, "is_pregnant": False, "is_in_secondary_school": False, "own_children_in_household": 0}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = set()
    for p in h["people"].values():
        for name, value in p.items():
            if calculated(name) or isinstance(value, dict):
                names.add(name + (f" {len(value)} months" if isinstance(value, dict) else ""))
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            values = {var: value if isinstance(value, dict) else {year: value} for var, value in p.items()}
            if mode == "defaults":
                for var, value in FILL.items():
                    assert not calculated(var), var
                    values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["spm_units"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h["state"]}}
        for i, members in enumerate(h["returns"]):
            s["tax_units"][f"{tag}t{i}"] = {"members": [tag + p for p in members]}
        paired = {p for c in h["couples"] for p in c}
        for i, members in enumerate([*h["couples"], *[[p] for p in h["people"] if p not in paired]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": [tag + p for p in members]}
    return s


def run(homes, take):
    """[grant of the year, size in January, size in December] of each home in `take` (positions), or the error that stopped the run."""
    year = homes[0]["year"]
    try:
        sim = Simulation(situation=situation(homes))
        grant = np.asarray(sim.calculate("nv_tanf", year))
        sizes = [np.asarray(sim.calculate(SIZE, f"{year}-{m}")) for m in ("01", "12")] if SIZE in SYSTEM.variables else []
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(grant) == len(homes)
    return [[round(float(grant[i]), 2), *[int(s[i]) for s in sizes]] for i in take]


homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    homes = [h for h in homes if h["kind"] != "random"] + [h for h in homes if h["kind"] == "random"][::30]
    for h in homes:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode in ("pairs", "flag", "listed"):
            others = K.neighbours(k[0], mode)
            batch = [x for i, h in enumerate(groups[k]) for x in (others[i % len(others)], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
