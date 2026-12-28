"""calc.py <core folder> <tree> <out.json> <all|single> <here>: the model's federal income tax for the made-up homes.

all: each home alone and with each of seven other households before it. Homes with exactly the same entries by name share a run, so no home meets an entry that its own run wouldn't hold.
single: one home for each run, to prove that sharing changes nothing.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
IDS = ("person_id", "parent_1_id", "parent_2_id")


def key(h):
    people = sorted({k + ("/dated" if isinstance(v, dict) else "") for p in h["people"].values() for k, v in p.items() if k not in ("age",)})
    return (h["year"], tuple(people), tuple(sorted(h["unit"])))


def situation(homes, neighbour):
    year = str(homes[0]["year"])
    s = {k: {} for k in ("people", "families", "tax_units", "spm_units", "households")}
    rows = [("n_", *K.NEIGHBOURS[neighbour])] if K.NEIGHBOURS[neighbour] else []
    rows += [(f"h{i}_", h["people"], h["unit"]) for i, h in enumerate(homes)]
    for n, (tag, people, unit) in enumerate(rows):
        for name, p in people.items():
            s["people"][tag + name] = {k: v if isinstance(v, dict) else {year: v + 100 * n if k in IDS and v else v} for k, v in p.items()}
        members = [tag + name for name in people]
        for plural in ("families", "spm_units"):
            s[plural][tag] = {"members": members}
        s["tax_units"][tag] = {"members": members, **{k: {year: v} for k, v in unit.items()}}
        s["households"][tag] = {"members": members, "state_code": {year: "NV"}}
    return s, len(rows) - len(homes)


def run(homes, neighbour):
    try:
        s, skip = situation(homes, neighbour)
        values = np.asarray(Simulation(situation=s).calculate("income_tax", homes[0]["year"]))[skip:]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(homes)
    assert len(values) == len(homes)
    return [round(float(v), 2) for v in values]


found, count = {}, 0
homes = K.all_homes()
if mode == "single":
    kinds = collections.defaultdict(list)
    for h in homes:
        kinds[h["kind"]].append(h)
    names = list(K.NEIGHBOURS)
    for kind, rows in kinds.items():
        for i, h in enumerate(rows[:: 24 if kind == "ordinary" else 9]):
            for n in (names[i % 8], names[(i + 3) % 8]):
                found[f"{h['id']}|{n}"] = run([h], n)[0]
                count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for n in K.NEIGHBOURS:
        for k in sorted(groups):
            for h, value in zip(groups[k], run(groups[k], n), strict=True):
                found[f"{h['id']}|{n}"] = value
            count += 1
    for i, h in enumerate(K.named()):
        found[f"named {i}"] = run([h], h["neighbour"])[0]
        count += 1
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
