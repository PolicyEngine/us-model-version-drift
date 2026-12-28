"""calc.py <core folder> <tree> <out.json> <all|single|states|roles> <here>: the model's federal income tax for the made-up homes.

all: each home alone and with each of seven other households before it. Homes with exactly the same entries by name share a run, so no home meets an entry that its own run wouldn't hold.
single: one home for each run, to prove that sharing changes nothing.
states: federal and state income tax of homes in every state. roles: the role entries after the filling step, for the home as it is, without the entry for living together, and with every plain input at its default, as the website stores it.
"""

import collections
import copy
import hashlib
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
    rows = [("n_", *K.NEIGHBOURS[neighbour], {})] if K.NEIGHBOURS[neighbour] else []
    rows += [(f"h{i}_", h["people"], h["unit"], h) for i, h in enumerate(homes)]
    for n, (tag, people, unit, more) in enumerate(rows):
        for name, p in people.items():
            s["people"][tag + name] = {k: v if isinstance(v, dict) else {year: v + 100 * n if k in IDS and v else v} for k, v in p.items()}
        members = [tag + name for name in people]
        for plural in ("families", "spm_units"):
            s[plural][tag] = {"members": members}
        s["tax_units"][tag] = {"members": members, **{k: {year: v} for k, v in unit.items()}}
        s["households"][tag] = {"members": members, "state_code": {year: more.get("state", "NV")}}
    return s, len(rows) - len(homes)


def run(homes, neighbour, names=("income_tax",)):
    try:
        s, skip = situation(homes, neighbour)
        sim = Simulation(situation=s)
        values = [np.asarray(sim.calculate(n, homes[0]["year"]))[skip:] for n in names]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(homes)
    assert all(len(v) == len(homes) for v in values)
    rows = [[round(float(x), 2) for x in row] for row in zip(*values, strict=True)]
    return rows if len(names) > 1 else [row[0] for row in rows]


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
elif mode == "states":
    groups = collections.defaultdict(list)
    for i, (h, near) in enumerate(K.state_homes()):
        for n in near:
            groups[n, key(h)].append((i, h))
    for n, k in sorted(groups):
        for (i, _), pair in zip(groups[n, k], run([h for _, h in groups[n, k]], n, ("income_tax", "state_income_tax")), strict=True):
            found[f"{i}|{n}"] = pair
        count += 1
elif mode == "roles":
    from policyengine_us.tools.tax_unit_roles import complete_missing_tax_unit_roles as fill

    DEFAULTS = {"claimed_as_dependent_on_another_return": False, "eitc_child_lived_with_taxpayer_more_than_half_year": True, "is_related_to_head_or_spouse": True, "lived_with_tax_filer_all_year": True,
                "is_claimed_under_multiple_support_agreement": False, "employment_income": 0, "self_employment_income": 0, "farm_operations_income": 0, "person_id": 0, "parent_1_id": 0, "parent_2_id": 0}

    def roles(s):
        """The role entries after the filling step."""
        people = fill(copy.deepcopy(s), None)["people"]
        return hashlib.sha256(json.dumps([[n, {k: v for k, v in p.items() if "tax_unit" in k}] for n, p in people.items()], sort_keys=True).encode()).hexdigest()[:16]

    for h in homes + [dict(h, id=f"n{i}") for i, h in enumerate(K.named())]:
        for n in K.NEIGHBOURS:
            s, _ = situation([h], n)
            apart, blank = copy.deepcopy(s), copy.deepcopy(s)
            for u in apart["tax_units"].values():
                u.pop("cohabitating_spouses", None)
            for p in blank["people"].values():
                for k, v in DEFAULTS.items():
                    p.setdefault(k, {str(h["year"]): v})
            for u in blank["tax_units"].values():
                u.setdefault("cohabitating_spouses", {str(h["year"]): False})
            found[f"{h['id']}|{n}"] = [roles(s), roles(apart), roles(blank)]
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
