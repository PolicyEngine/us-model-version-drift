"""nm_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single> <here>: the model's yearly New Mexico Works for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: the same with another household before each home. defaults: every blank plain entry holds its default for the year, as the website stores it.
single: each home alone in a run. Homes that enter different calculated variables never share a run, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import nm_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = ["is_in_secondary_school", "nm_works_high_school_enrolled", "nm_works_receives_special_education", "has_individualized_education_program", "is_pregnant", "current_pregnancy_month",
        "nm_works_pregnancy_medically_verified", "nm_works_unborn_child_eligible", "nm_works_is_unborn_child_father", "is_related_to_head_or_spouse", "parent_1_id", "parent_2_id", "bank_account_assets"]
FILL_SPM = ["nm_works_available_real_estate_equity"]


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = {name for p in [*h["people"].values(), h["spm"]] for name in p if known(name) and calculated(name) and name not in ("age", "employment_income")}
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    where = []
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        spread = lambda p: {var: value if isinstance(value, dict) else {year: value} for var, value in p.items() if known(var)}  # noqa: B023, E731
        ids = {name: n * 20 + i + 1 for i, name in enumerate(h["people"])}
        linked = any("parents" in p for p in h["people"].values())
        for name, p in h["people"].items():
            values = spread(p)
            if linked:
                values["person_id"] = {year: ids[name]}
                for slot, parent in zip(("parent_1_id", "parent_2_id"), p.get("parents", ())):
                    values[slot] = {year: ids.get(parent, n * 20 + 19)}
            if h.get("roles"):
                values["tax_unit_role_input"] = {year: h["roles"][name]}
            if mode == "defaults":
                for var in FILL:
                    if known(var):
                        assert not calculated(var), var
                        values.setdefault(var, {year: SYSTEM.variables[var].default_value})
            s["people"][tag + name] = values
        mark = lambda names: [tag + p for p in names]  # noqa: B023, E731
        s["families"][tag] = {"members": mark(h["people"])}
        for i, names in enumerate(h["returns"]):
            s["tax_units"][f"{tag}return{i}"] = {"members": mark(names)}
        for i, names in enumerate(h["houses"]):
            s["households"][f"{tag}house{i}"] = {"members": mark(names), "state_code": {year: "NM"}}
        where.append(len(s["spm_units"]))
        for i, names in enumerate(h["units"]):
            unit = {"members": mark(names), **(spread(h["spm"]) if i == 0 else {})}
            if mode == "defaults":
                for var in FILL_SPM:
                    if known(var):
                        unit.setdefault(var, {year: SYSTEM.variables[var].default_value})
            s["spm_units"][f"{tag}unit{i}"] = unit
        paired = {p for c in h["couples"] for p in c}
        for i, names in enumerate([*h["couples"], *[[p] for p in h["people"] if p not in paired]]):
            s["marital_units"][f"{tag}marital{i}"] = {"members": mark(names)}
    return s, where


def run(homes, take):
    """The yearly amount of the family's unit of each home in `take` (positions), or the error that stopped the run."""
    s, where = situation(homes)
    try:
        values = np.asarray(Simulation(situation=s).calculate("nm_works", homes[0]["year"]))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(values) == len(s["spm_units"])
    return [round(float(values[where[i]]), 2) for i in take]


homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    homes = [h for h in homes if h["kind"] != "random" or h["id"] % 10 == 0]
    for h in homes:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 4], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
