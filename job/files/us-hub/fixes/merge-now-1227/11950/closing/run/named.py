"""named.py <core> <checkout> <results>: the named households, each in a run of its own. The last number of each is the award by law, by hand."""
import json, os, sys

core, tree, out = sys.argv[1:4]
sys.path[:0] = [core, tree]
os.chdir(tree)
from policyengine_us import Simulation


def home(label, law, people, units=None, homes=None, status=None, extra=None, year=2026, student="student"):
    """people: name -> (role, age, wages, entries)."""
    years = [str(year - 2), str(year)]
    both = lambda v: {y: v for y in years}
    s = {"people": {}, "tax_units": {}, "households": {}, "marital_units": {}, "spm_units": {}, "families": {}}
    for i, (name, (role, age, wages, entries)) in enumerate(people.items(), 1):
        s["people"][name] = {"person_id": {str(year): i}, "age": both(age), "is_tax_unit_head": both(role == "head"), "is_tax_unit_spouse": both(role == "spouse"),
                             "is_tax_unit_dependent": both(role == "dependent"), "employment_income": both(wages), **{k: v if isinstance(v, dict) else {str(year): v} for k, v in entries.items()}}
        s["people"][name].setdefault("is_full_time_college_student", {str(year): name == student})
        s["people"][name].setdefault("cost_of_attending_college", {str(year): 20_000 if name == student else 0})
    for i, members in enumerate(units or [list(people)]):
        s["tax_units"][f"t{i}"] = {"members": members, **((status or {}).get(i, {})), **((extra or {}).get(i, {}))}
        couple = [m for m in members if people[m][0] != "dependent"]
        s["marital_units"][f"m{i}"] = {"members": couple}
        for m in members:
            if m not in couple:
                s["marital_units"][f"m{i}{m}"] = {"members": [m]}
    for i, members in enumerate(homes or [list(people)]):
        s["households"][f"h{i}"] = {"members": members, "state_code": both("CA")}
        s["spm_units"][f"s{i}"] = {"members": members}
        s["families"][f"f{i}"] = {"members": members}
    award = Simulation(situation=s).calculate("pell_grant", str(year))[list(people).index(student)]
    return label, round(float(award), 2), law


I = {"pell_grant_sai": 8_000}
fixed = lambda v: {"filing_status": {"2024": v, "2026": v}}
me = lambda wages, age=35, **more: ("head", age, wages, {**I, **more})
kid = lambda age, **ids: ("dependent", age, 0, ids)
rows = []
for wages, law in ((26_355, 7395), (26_356, 740), (41_415, 740), (41_416, 0)):
    rows.append(home(f"alone, {wages:,}", law, {"student": me(wages, 25)}))
rows.append(home("alone, 29,000, index from the wages", None, {"student": ("head", 25, 29_000, {})}))
for wages, law in ((45_990, 7395), (45_991, 740), (81_760, 740), (81_761, 0)):
    rows.append(home(f"child of 10 without parent IDs, {wages:,}", law, {"student": me(wages), "child": kid(10)}))
rows.append(home("supports their mother, 40,000", 740, {"student": me(40_000), "mother": ("dependent", 60, 0, {"is_parent_of_filer_or_spouse": {"2024": True, "2026": True}})}))
rows.append(home("supports an unrelated adult of 30, 40,000", 740, {"student": me(40_000), "adult": ("dependent", 30, 0, {"is_related_to_head_or_spouse": {"2024": False, "2026": False}})}))
rows.append(home("couple with an unrelated adult, 2024, guideline 23,030, 70,000", 0, {"student": ("head", 45, 70_000, I), "spouse": ("spouse", 44, 0, {}), "adult": ("dependent", 30, 0, {"is_related_to_head_or_spouse": {"2022": False, "2024": False}})}, year=2024))
rows.append(home("child of 12 names only the other parent, 40,880", 7395, {"student": me(40_880), "child": kid(12, parent_1_id=99)}))
rows.append(home("the same with the defaults typed", 7395, {"student": me(40_880, parent_1_id=0, parent_2_id=0, own_children_in_household=0), "child": kid(12, parent_1_id=99, parent_2_id=0, own_children_in_household=0)}))
rows.append(home("the same entries, a sibling", 740, {"student": me(40_880), "child": kid(12, parent_1_id=99)}))
rows.append(home("child of 12 names two others, 40,880", 740, {"student": me(40_880), "child": kid(12, parent_1_id=98, parent_2_id=99)}))
rows.append(home("sibling of 10, both name the mother, 40,880", 740, {"student": me(40_880, 25, parent_1_id=99), "sibling": kid(10, parent_1_id=99)}))
rows.append(home("sibling of 10, both name the mother in different places, 40,880", 740, {"student": me(40_880, 25, parent_1_id=99), "sibling": kid(10, parent_2_id=99)}))
rows.append(home("married, child of 9 names only the spouse, 77,460", 740, {"student": me(77_460), "spouse": ("spouse", 34, 0, {}), "child": kid(9, parent_1_id=2)}))
three = lambda wages, **more: {"student": me(wages, 32, **more), "child": kid(7, parent_1_id=1, parent_2_id=3), "other": ("head", 34, 62_000, {})}
units = [["student"], ["other", "child"]]
apart = [["student", "child"], ["other"]]
for wages, law in ((30_000, 740), (45_000, 740), (52_710, 740), (52_711, 0), (54_000, 0)):
    rows.append(home(f"other parent in the same home claims the child, {wages:,}", law, three(wages), units))
for wages, law in ((30_000, 7395), (54_000, 740)):
    rows.append(home(f"child lives with the student, claimed from another home, {wages:,}", law, three(wages), units, apart))
bare = lambda wages, **more: {"student": me(wages, 32, **more), "child": kid(7), "other": ("head", 34, 62_000, {})}
rows.append(home("the same with only the own-child count, 30,000", 7395, bare(30_000, own_children_in_household=1), units, apart))
rows.append(home("the same with nothing recorded, 30,000", 7395, bare(30_000), units, apart))
rows.append(home("the same with nothing recorded, head of household entered, 30,000", 7395, bare(30_000), units, apart, status={0: fixed("HEAD_OF_HOUSEHOLD"), 1: fixed("SINGLE")}))
rows.append(home("child lives with the other parent, who claims it, 45,000", 740, three(45_000), units, [["student"], ["other", "child"]]))
family = {"parent": ("head", 46, 60_000, {}), "student": ("dependent", 19, 0, {"is_full_time_college_student": {"2024": False, "2026": True}, **I})}
rows.append(home("dependent student of 19, parent 60,000", 740, family))
rows.append(home("the same, single entered", 0, family, status={0: fixed("SINGLE")}))
for flag, law in ((True, 7395), (False, 740)):
    rows.append(home(f"other parent claims, 30,000, head of household in 2024, single in 2026, tax-year option {flag}", law, three(30_000), units,
                     status={0: {"filing_status": {"2024": "HEAD_OF_HOUSEHOLD", "2026": "SINGLE"}}, 1: {"filing_status": {"2024": "SINGLE", "2026": "HEAD_OF_HOUSEHOLD"}}},
                     extra={0: {"pell_grant_uses_second_preceding_tax_year": {"2026": True}}} if flag else None))
json.dump(rows, open(out, "w"))
