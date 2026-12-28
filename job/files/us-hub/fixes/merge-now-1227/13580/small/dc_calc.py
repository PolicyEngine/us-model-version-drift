"""dc_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single> <here>: the model's yearly D.C. child care subsidy for the made-up homes.

plain: homes that enter the same calculated variables share a run. pairs: the same with another household before each home. defaults: every blank entry filled with its default. single: each home alone.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import dc_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"parent_1_id": 0, "parent_2_id": 0, "own_children_in_household": 0, "is_part_time_college_student": False, "childcare_attending_days_per_month": 0}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        number = {name: i + 1 for i, name in enumerate(h["people"])} | {None: 0, "away": 90}
        units, spm = collections.defaultdict(list), collections.defaultdict(list)
        for name, p in h["people"].items():
            v = {"age": p["age"], "employment_income": p["wage"], "tax_unit_role_input": p["role"]}
            if p["study"]:
                v["is_part_time_college_student"] = True
            if p["days"]:
                v |= {"childcare_attending_days_per_month": p["days"], "dc_ccsp_childcare_provider_category": "CHILD_CENTER", "dc_ccsp_schedule_type": "FULL_TIME_TRADITIONAL"}
            if h["numbered"]:
                v["person_id"] = number[name]
            if p["ids"]:
                v |= {f"parent_{i + 1}_id": number[x] for i, x in enumerate(p["ids"]) if x}
            if p["count"] is not None:
                v["own_children_in_household"] = p["count"]
            if mode == "defaults":
                v = FILL | v
            s["people"][tag + name] = {k: {year: x} for k, x in v.items()}
            units[p["unit"]].append(tag + name)
            spm[p["home"]].append(tag + name)
            if p["mate"] is None:
                s["marital_units"][tag + name] = {"members": [tag + name]}
            elif p["role"] == "HEAD":
                s["marital_units"][tag + name] = {"members": [tag + name, tag + p["mate"]]}
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "DC"}}
        for u, m in units.items():
            s["tax_units"][f"{tag}t{u}"] = {"members": m}
        for u, m in spm.items():
            s["spm_units"][f"{tag}s{u}"] = {"members": m, "spm_unit_pre_subsidy_childcare_expenses": {year: 120_000}}
    return s


def run(homes):
    """The yearly amount of each home, its SPM units added up."""
    try:
        values = np.asarray(Simulation(situation=situation(homes)).calculate("dc_child_care_subsidies", homes[0]["year"]))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:200]}"] * len(homes)
    result, at = [], 0
    for h in homes:
        size = len({p["home"] for p in h["people"].values()})
        result.append(round(float(values[at : at + size].sum()), 2))
        at += size
    assert at == len(values), (at, len(values))
    return result


homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    for h in [h for h in homes if h["kind"].startswith("named") and h["year"] == 2026] + homes[:1200:60] + homes[1200:1800:30]:
        found[h["id"]] = run([h])[0]
        count += 1
else:
    names = {"person_id", "employment_income"}
    print("calculated:", sorted(n for n in names | set(FILL) | {"age", "tax_unit_role_input", "dc_ccsp_childcare_provider_category", "dc_ccsp_schedule_type", "spm_unit_pre_subsidy_childcare_expenses"} if calculated(n)), flush=True)
    groups = collections.defaultdict(list)
    for h in homes:
        groups[(h["year"], h["numbered"])].append(h)
    for key in sorted(groups):
        if mode == "pairs":
            # A home without IDs gets both neighbors in turn, one of which enters IDs; a home with IDs too.
            batch = [x for i, h in enumerate(groups[key]) for x in (K.neighbours(h["year"])[i % 2], h)]
            values = run(batch)[1::2]
        else:
            values = run(groups[key])
        for h, value in zip(groups[key], values, strict=True):
            found[h["id"]] = value
        count += 1
json.dump(found, open(out, "w"))
print(mode, len(found), "homes in", count, "runs", flush=True)
