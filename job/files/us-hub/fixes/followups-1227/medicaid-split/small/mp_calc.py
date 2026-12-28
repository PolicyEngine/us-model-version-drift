"""mp_calc.py <core folder> <tree> <out.json> <plain|defaults|alone> <scripts folder> <seed>: the model's results for every home in every way of entering it.

Every home stands four times in one run, once for each way of entering the parents. Homes of the same year run together. Every person enters the same calculated variables (checked).
"""
import collections, json, sys

core, tree, out, mode, here, seed = sys.argv[1:7]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import mp_homes as H  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
PERSON = ("medicaid_household_size", "chip_household_size", "medicaid_household_income", "is_parent_for_medicaid_nfc", "medicaid_person_is_required_to_file", "is_medicaid_eligible", "medicaid", "chip")
UNIT = ("medicaid_expects_to_file", "aca_ptc")
FILL = {"parent_1_id": 0, "parent_2_id": 0, "own_children_in_household": 0, "is_separated": False, "taxable_interest_income": 0, "medicaid_claiming_tax_unit_id": 0, "claimed_as_dependent_on_another_return": False}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def situation(cases):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for h, style in cases:
        year, tag = str(h["year"]), f"h{h['id']}_{H.STYLES.index(style)}_"
        extra = H.entries(h, style)
        role = {x: r for t in h["returns"] for r, xs in (("DEPENDENT", t["dependents"]), ("HEAD", t["filers"][:1]), ("SPOUSE", t["filers"][1:])) for x in xs}
        for n, c in h["people"].items():
            # Everybody enters these, so no calculated variable is entered by some homes of a run only.
            v = {"person_id": list(h["people"]).index(n) + 1, "immigration_status": "UNDOCUMENTED" if c["undocumented"] else "CITIZEN"}
            v |= {"age": c["age"], "employment_income": c["wages"], "tax_unit_role_input": role[n], **extra[n]}
            if c["interest"]:
                v["taxable_interest_income"] = c["interest"]
            if mode == "defaults":
                v = {**FILL, **v}
            assert {x for x in v if calculated(x)} <= {"person_id", "immigration_status", "employment_income"}, v
            s["people"][tag + n] = {k: {year: x} for k, x in v.items()}
        everyone = [tag + n for n in h["people"]]
        for plural in ("families", "spm_units"):
            s[plural][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h["state"]}}
        for i, t in enumerate(h["returns"]):
            s["tax_units"][f"{tag}{i}"] = {"members": [tag + x for x in t["filers"] + t["dependents"]]}
            if h["id"] % 5:  # four homes in five say that they will file; the others file if the model says so
                s["tax_units"][f"{tag}{i}"]["medicaid_applicant_expects_to_file"] = {year: True}
        done = set()
        for n, c in h["people"].items():
            if n not in done:
                pair = [n] + ([c["spouse"]] if c["spouse"] else [])
                done |= set(pair)
                s["marital_units"][tag + n] = {"members": [tag + x for x in pair]}
    return s


def run(cases, found):
    year = cases[0][0]["year"]
    s = situation(cases)
    sim = Simulation(situation=s)
    for names, ids in ((PERSON, list(s["people"])), (UNIT, list(s["tax_units"]))):
        for var in names:
            values = np.asarray(sim.calculate(var, year)).astype(float)
            assert len(values) == len(ids), (var, len(values), len(ids))
            for key, x in zip(ids, values):
                found[key + "|" + var] = round(float(x), 4)


homes = H.all_homes(int(seed))
if mode == "alone":
    homes = [h for h in homes if h["kind"].startswith("chosen")] + [h for h in homes if not h["kind"].startswith("chosen")][::25]
groups = collections.defaultdict(list)
for h in homes:
    for style in H.STYLES:
        groups[(h["year"], (h["id"], style) if mode == "alone" else 0)].append((h, style))
found = {}
for key in groups:
    run(groups[key], found)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes, each entered", len(H.STYLES), "ways, in", len(groups), "runs", flush=True)
