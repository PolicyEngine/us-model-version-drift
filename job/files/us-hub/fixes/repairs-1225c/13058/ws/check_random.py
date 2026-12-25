"""Compare the EAEDC amount with a plain calculation, home by home, for random homes in May 2026.

Every home is entered twice: as drawn, and with the people listed in reverse order under reversed IDs."""
import random
import sys

import policyengine_core
from policyengine_us import Simulation

print("core", policyengine_core.__file__)
A = [0, 441.10, 573.90, 706.70, 839.70, 972.70, 1105.30, 1238.40, 1371.50]
H = [0, 294.10, 382.60, 471.20, 559.80, 648.60, 736.80, 825.70, 914.60]
TABLE = {"A": A, "D": A, "H": H}
INCOMES = [0, 0, 0, 0, 50, 100, 250, 294.10, 294.11, 441.10, 441.11, 600, 1000, 1500, 1500.01, 2000]
rng = random.Random(13058)


def cents(x):
    return round(x * 100)


def draw():
    people, units = [], rng.choice([1, 1, 2, 2, 3])
    for unit in range(units):
        married = rng.random() < 0.4
        for role in ["head"] + ["spouse"] * married:
            people.append(dict(tu=unit, role=role, couple=unit if married else None, age=rng.choice([25, 40, 45, 60, 65, 70, 80]),
                               related=True, custody=False, report="EXCLUDED" if rng.random() < 0.08 else None))
        for _ in range(rng.choice([0, 0, 1, 1, 2])):
            people.append(dict(tu=unit, role="dependent", couple=None, age=rng.choice([6, 12, 17, 17, 30, 30]), related=rng.random() < 0.25,
                               custody=rng.random() < 0.8, report=None))
    for p in people:
        p["disabled"] = rng.random() < (0.6 if p["role"] == "dependent" and p["age"] >= 18 else 0.2)
        p["ssi"] = rng.random() < (0.2 if p["disabled"] or p["age"] >= 65 else 0)
        # SSI, a report of SSI, or the State Supplement, whatever is_ssi_eligible says
        p["receipt"] = rng.choice(["ssi", "reported", "supplement"]) if rng.random() < 0.15 else None
        p["undocumented"] = rng.random() < 0.12
        p["earned"] = rng.choice(INCOMES) if rng.random() < 0.4 else 0
        p["unearned"] = rng.choice(INCOMES)
    return people, rng.choice(["A", "A", "A", "H", "D"])


def reference(people, arrangement):
    table = TABLE[arrangement]
    spouse = {}
    for i, p in enumerate(people):
        for j, q in enumerate(people):
            if i != j and p["couple"] is not None and p["couple"] == q["couple"]:
                spouse[i] = j
    everyone = range(len(people))
    own = [cents(max(p["earned"] - 230, 0) + p["unearned"]) for p in people]
    deems = [0 if p["receipt"] else cents(max(max(p["earned"] - 200, 0) + p["unearned"] - 294.10, 0)) for p in people]

    def joint(members):
        members = set(members)
        income = sum(own[i] for i in members) + sum(deems[spouse[i]] for i in members if i in spouse and spouse[i] not in members)
        return cents(table[len(members)]) - income

    adult = [p["role"] != "dependent" and p["age"] >= 18 for p in people]
    joins = [not p["ssi"] and not p["undocumented"] for p in people]
    applies = [joins[i] and people[i]["report"] != "EXCLUDED" for i in everyone]
    wards = [i for i in everyone if people[i]["role"] == "dependent" and people[i]["age"] < 18 and not people[i]["related"]]
    tafdc = [i for i in everyone if people[i]["role"] == "dependent" and people[i]["age"] < 18 and people[i]["related"]]

    def carers(cared):
        return [i for i in everyone if adult[i] and any(people[i]["tu"] == people[j]["tu"] for j in cared)]

    # 1. the caretaker family, or None when there is none
    family = None
    if wards and not tafdc and all(people[i]["custody"] for i in wards) and carers(wards):
        child = [i for i in wards if joins[i]]
        guardians = [i for i in carers(wards) if applies[i]]
        if child or all(people[i]["ssi"] for i in wards):
            options = [joint(child + [g]) for g in guardians] or ([joint(child)] if child else [])
            if options:
                family = max(options)
    # 2. everyone who is elderly or disabled, and one other adult for each tax unit
    # with a disabled dependent within the limit, each a unit of one
    alone = [i for i in everyone if adult[i] and applies[i] and (people[i]["age"] >= 65 or people[i]["disabled"])]
    cared = [i for i in everyone if people[i]["role"] == "dependent" and people[i]["disabled"]
             and (people[i]["receipt"] or cents(people[i]["earned"] + people[i]["unearned"]) <= 150_000)]
    for unit in {people[j]["tu"] for j in cared}:
        others = [i for i in everyone if people[i]["tu"] == unit and adult[i] and applies[i] and i not in alone]
        if others:
            alone.append(min(others, key=lambda i: own[i] + (deems[spouse[i]] if i in spouse else 0)))
    total, passes, done = 0, False, set()
    for i in alone:
        if i in done:
            continue
        j = spouse.get(i)
        if j in alone:
            done |= {i, j}
            single = cents(A[1] if arrangement == "H" else table[1])
            both = cents(H[1] if arrangement == "A" else table[1])
            options = [single - own[i] - deems[j], single - own[j] - deems[i]]
            if both >= own[i] and both >= own[j]:
                options.append(2 * both - own[i] - own[j])
        else:
            options = [cents(table[1]) - own[i] - (deems[j] if j is not None else 0)]
        if max(options) >= 0:
            total, passes = total + max(options), True
    # 3. the way that pays more
    eligible = passes or (family is not None and family >= 0)
    return max(family if family is not None else 0, total if passes else 0, 0), eligible


def situation(homes):
    s = {"people": {}, "tax_units": {}, "marital_units": {}, "spm_units": {}, "households": {}, "families": {}}
    for h, (people, arrangement, backwards) in enumerate(homes):
        n = len(people)
        names = [f"h{h:04d}_{(n - 1 - i) if backwards else i}" for i in range(n)]
        order = list(range(n))[::-1] if backwards else list(range(n))
        for i in order:
            p = people[i]
            person = dict(age={"2026": p["age"]}, is_disabled={"2026": p["disabled"]}, is_ssi_eligible={"2026-05": p["ssi"]},
                          ssi={"2026-05": 300 if p["receipt"] == "ssi" else 0}, receives_ssi={"2026-05": p["receipt"] == "reported"},
                          ma_state_supplement={"2026-05": 50 if p["receipt"] == "supplement" else 0},
                          is_tax_unit_head={"2026": p["role"] == "head"}, is_tax_unit_spouse={"2026": p["role"] == "spouse"},
                          is_tax_unit_dependent={"2026": p["role"] == "dependent"},
                          is_tafdc_related_to_head_or_spouse={"2026": p["related"]},
                          ma_eaedc_caretaker_custody_eligible={"2026-05": p["custody"]},
                          immigration_status={"2026": "UNDOCUMENTED" if p["undocumented"] else "CITIZEN"},
                          ma_tcap_gross_earned_income={"2026-05": p["earned"]}, ma_tcap_gross_unearned_income={"2026-05": p["unearned"]})
            if p["report"]:
                person["ma_eaedc_reported_assistance_unit_membership"] = {"2026-05": p["report"]}
            s["people"][names[i]] = person
        for unit in sorted({p["tu"] for p in people}):
            s["tax_units"][f"h{h:04d}_t{unit}"] = {"members": [names[i] for i in order if people[i]["tu"] == unit]}
        couples = {p["couple"] for p in people if p["couple"] is not None}
        for c in couples:
            s["marital_units"][f"h{h:04d}_c{c}"] = {"members": [names[i] for i in order if people[i]["couple"] == c]}
        for i in order:
            if people[i]["couple"] is None:
                s["marital_units"][f"h{h:04d}_m{i}"] = {"members": [names[i]]}
        members = [names[i] for i in order]
        s["families"][f"h{h:04d}"] = {"members": members}
        s["spm_units"][f"h{h:04d}"] = {"members": members, "ma_eaedc_living_arrangement": {"2026-05": arrangement}}
        s["households"][f"h{h:04d}"] = {"members": members, "state_code": {"2026": "MA"}}
    return s


drawn = [draw() for _ in range(1500)]
homes = [(p, a, b) for p, a in drawn for b in (False, True)]
expected = [reference(p, a) for p, a, _ in homes]
sim = Simulation(situation=situation(homes))
got = [(round(float(x) * 100), bool(y)) for x, y in zip(sim.calculate("ma_eaedc_if_claimed", "2026-05"), sim.calculate("ma_eaedc_eligible", "2026-05"))]
wrong = [k for k in range(len(homes)) if got[k] != expected[k]]
flipped = [k for k in range(0, len(homes), 2) if got[k] != got[k + 1]]
paid = sum(x > 0 for x, _ in expected)
print(f"{len(homes)} homes ({len(drawn)} drawn, each in both orders), {paid} paid; different from the plain calculation: {len(wrong)}; changed by the order: {len(flipped)}")
members = sim.calculate("ma_eaedc_assistance_unit_member", "2026-05")
print("members", int(sum(members)), "separate applicants", int(sum(sim.calculate("ma_eaedc_separate_applicant", "2026-05"))),
      "family members", int(sum(sim.calculate("ma_eaedc_caretaker_family_member", "2026-05"))))
for k in wrong[:12]:
    print(k, "got", got[k], "expected", expected[k], homes[k][1], homes[k][2])
    for p in homes[k][0]:
        print("    ", p)
sys.exit(bool(wrong or flipped))
