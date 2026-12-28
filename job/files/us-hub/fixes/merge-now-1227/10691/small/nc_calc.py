"""nc_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single|duo> <here>: the model's yearly North Carolina child care subsidy for the made-up homes.

plain: homes that enter the same calculated variables share a run. pairs: the same with another household before each home. defaults: every blank entry filled for the year, as the website does.
single: each home alone in a run. duo: one other household before it, each of four kinds.
Homes that enter different calculated variables never share a run in plain: one entry of a calculated variable empties it for every other home."""
import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import nc_kinds as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FALSE = ("nc_scca_adult_incapacity nc_scca_has_work_first_referral nc_scca_in_seasonal_work_break nc_scca_in_self_employment_seasonal_variation nc_scca_in_self_employment_startup "
         "nc_scca_is_graduate_student nc_scca_is_responsible_adult nc_scca_has_cps_referral nc_scca_has_documented_developmental_need nc_scca_cps_certification_continues "
         "is_incapable_of_self_care receives_ssi is_disabled meets_ssi_disability_criteria is_in_secondary_school is_full_time_college_student is_part_time_college_student technical_institution_student is_incarcerated").split()
FILL = {**dict.fromkeys(FALSE, False), "nc_scca_postsecondary_months_at_determination": 0, "nc_scca_activity_continuation_days_elapsed": -1,
        "nc_scca_self_employment_gross_receipts": -1, "nc_scca_cps_fee_income": -1, "employment_income": 0, "disability_benefits": 0, "pension_income": 0, "own_children_in_household": 0, "parent_1_id": 0, "parent_2_id": 0}
FILL_SPM = {"meets_ccdf_activity_test": False, "spm_unit_pre_subsidy_childcare_expenses": 0}


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = {n for p in [*h["people"].values(), h["spm"]] for n in p if known(n) and (calculated(n) or n == "person_id")}
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        spread = lambda p: {var: value if isinstance(value, dict) else {year: value} for var, value in p.items() if known(var)}  # noqa: B023, E731
        for name, p in h["people"].items():
            values = spread(p)
            for var in ("person_id", "parent_1_id", "parent_2_id"):
                if var in values:
                    values[var] = {year: values[var][year] + 100 * n}
            if mode == "defaults":
                for var, value in FILL.items():
                    if known(var):
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        adults = [p for p in everyone if "_adult" in p]
        kids = [p for p in everyone if p not in adults]
        s["families"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "NC"}, "county_str": {year: h["county"]}}
        s["spm_units"][tag] = {"members": everyone, **spread(h["spm"])}
        if mode == "defaults":
            for var, value in FILL_SPM.items():
                s["spm_units"][tag].setdefault(var, {year: value})
        claimed = {tag + p for p, v in h["people"].items() if v.get("is_tax_unit_dependent")}
        if h.get("tax"):
            for i, group in enumerate(h["tax"]):
                s["tax_units"][f"{tag}r{i}"] = {"members": [tag + p for p in group]}
            units = [g for g in ([tag + p for p in group if "adult" in p] for group in h["tax"]) if g]
        elif h["returns"] == 2:
            s["tax_units"][tag + "a"] = {"members": [adults[0], *kids]}
            s["tax_units"][tag + "b"] = {"members": adults[1:]}
            units = [[a] for a in adults]
        else:
            s["tax_units"][tag] = {"members": everyone}
            units = [[a for a in adults if a not in claimed], *([a] for a in adults if a in claimed)]
        for i, unit in enumerate([*units, *[[c] for c in kids]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": unit}
    return s


def run(homes, take):
    """The yearly amount of each home in `take` (positions), or the error that stopped the run."""
    try:
        values = np.asarray(Simulation(situation=situation(homes)).calculate("nc_scca", homes[0]["year"]))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(values) == len(homes)
    return [round(float(values[i]), 2) for i in take]


homes = K.all_homes()
NEXT = {y: K.neighbours(y) for y in (2025, 2026)}
found, count = {}, 0
if mode in ("single", "duo"):
    homes = [h for h in homes if h["kind"] == "named"] + [h for h in homes if h["kind"] == "drawn"][::16 if mode == "single" else 32] + [h for h in homes if h["group"] == "first"][::60 if mode == "single" else 120]
    for h in homes:
        if mode == "single":
            found[h["id"]] = run([h], [0])[0]
        else:
            others = K.neighbours(h["year"])
            use = others if h["kind"] == "named" else [others[h["id"] % len(others)]]
            found[h["id"]] = {o["kind"]: run([o, h], [1])[0] for o in use}
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in (NEXT[h["year"]][i % len(NEXT[h["year"]])], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
