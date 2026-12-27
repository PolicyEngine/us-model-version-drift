"""A child who turns 18 during the year, each household in a simulation of its own, and the home of the second count with the largest gap that stays."""
import json
import os
import pathlib
import sys

NAME = sys.argv[1]
sys.path.insert(0, os.environ["PROBEDIR"])
import made  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

Y = 2026


def child(support, change, second=None, school=None, both_home=False, father_pays=0):
    ages = {f"{Y}-{m:02d}": 17 if m < change else 18 for m in range(1, 13)}
    c = dict(age={Y: 17 if change < 13 else 9}, person_id={Y: 2}, parent_1_id={Y: 1}, meets_ssi_disability_criteria={Y: True}, child_support_received={Y: support * 12})
    if change < 13:
        c["monthly_age"] = ages
    if second:
        c["parent_2_id"] = {Y: second}
    if school is not None:
        c["is_full_time_student"] = {Y: school}
    people, couple = dict(mother=dict(age={Y: 45}, person_id={Y: 1}), child=c), ["mother"]
    if both_home:
        people["father"] = dict(age={Y: 46}, person_id={Y: second}, **({"child_support_expense": {Y: father_pays * 12}} if father_pays else {}))
        couple.append("father")
    sim = Simulation(situation=dict(people=people, tax_units=dict(t=dict(members=list(people))), marital_units=dict(a=dict(members=couple), b=dict(members=["child"])),
                                    households=dict(h=dict(members=list(people), state_code={Y: "KS"}))))
    return round(float(sim.calculate("ssi", Y)[1]), 2), bool(sim.calculate("is_full_time_student", Y)[1])


for text, args in {
    "turns 18 in July, $300, one id, no school entry": (300, 7),
    "turns 18 in July, $300, absent parent's id, no school entry": (300, 7, 9),
    "turns 18 in July, $300, absent parent's id, entered as no student": (300, 7, 9, False),
    "turns 18 in July, $300, absent parent's id, entered as a student": (300, 7, 9, True),
    "turns 18 in February, $1,014, absent parent's id, no school entry": (1_014, 2, 9),
    "turns 18 in February, $1,014, absent parent's id, entered as no student": (1_014, 2, 9, False),
}.items():
    print(NAME, "ALONE |", text, "| SSI, counted as a student:", child(*args), flush=True)
print(NAME, "ALONE | aged 9, both parents at home, $1,014, no payment entered | SSI, counted as a student:", child(1_014, 13, 3, None, True), flush=True)
print(NAME, "ALONE | aged 9, both parents at home, $1,014, the father enters it as paid | SSI, counted as a student:", child(1_014, 13, 3, None, True, 1_014), flush=True)
worst = []
homes = [(i, h) for i, h in enumerate(made.homes()) if "two sides" in h["kind"]]
for i, h in homes:
    people = {}
    for j, p in enumerate(h["parents"]):
        people[f"a{j}"] = {k: {Y: v} for k, v in dict(age=41 + j, person_id=j + 1, employment_income=p["wages"] * 12 / 100, taxable_private_pension_income=p["pension"] * 12 / 100, rental_income=p["rent"] * 12 / 100, child_support_expense=p["pays"] * 12 / 100).items() if v}
    for j, c in enumerate(h["children"]):
        people[f"k{j}"] = {k: {Y: v} for k, v in dict(age=c["age"], person_id=j + 3, parent_1_id=1, parent_2_id=2, child_support_received=c["absent"] * 12 / 100, **({"meets_ssi_disability_criteria": True} if c["disabled"] else {})).items()}
    names = list(people)
    sim = Simulation(situation=dict(people=people, tax_units=dict(t=dict(members=names)), marital_units={**{"p": dict(members=["a0", "a1"])}, **{f"m{n}": dict(members=[n]) for n in names if n[0] == "k"}}, households=dict(h=dict(members=names, state_code={Y: "KS"}))))
    got = [float(v) for n, v in zip(names, sim.calculate("ssi", Y)) if n[0] == "k" and people[n].get("meets_ssi_disability_criteria")]
    for v, law in zip(got, made.lawful(h)):
        worst.append((round(abs(v - law), 2), round(v, 2), round(law, 2), i))
worst.sort(reverse=True)
print(NAME, "TWO SIDES | homes", len(homes), "| children", len(worst), "| largest gaps (gap, model, law, home):", worst[:4], flush=True)
print(NAME, "TWO SIDES | worst home:", json.dumps(homes[[i for i, _ in homes].index(worst[0][3])][1])[:900], flush=True)
