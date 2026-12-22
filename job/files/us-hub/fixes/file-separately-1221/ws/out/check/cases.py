"""Hand-worked households, and random ones against a rule that reads only the inputs."""
import collections
import copy
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loader import MAIN, NAME, NEW, tbs, use

import numpy as np
from policyengine_us import Simulation

OUT = [NAME, "medicaid_magi", "aca_magi", "medicaid_household_income"]
FORMULA = {"main": MAIN, "new": NEW}


def simulate(year, homes, which, marital=True, outs=OUT):
    """homes: list of (people, units, couples). Each home is one household and family."""
    dated = lambda d: {k: v if k == "members" else {str(year): v} for k, v in d.items()}
    people, units, M, HH = {}, {}, [], []
    for p, t, m in homes:
        people.update(p), units.update(t)
        M += m
        HH.append(list(p))
    group = lambda g: {f"g{i}": {"members": x} for i, x in enumerate(g)}
    situation = {"people": {k: dated(v) for k, v in people.items()}, "tax_units": {k: dated(v) for k, v in units.items()},
                 "families": group(HH), "spm_units": group(HH), "households": group(HH)}
    if marital:
        situation["marital_units"] = group(M)
    use(FORMULA[which])
    sim = Simulation(tax_benefit_system=tbs, situation=copy.deepcopy(situation))
    return {v: np.array(sim.calculate(v, year)) for v in outs}


HEAD, DEP = {"tax_unit_role_input": "HEAD"}, {"tax_unit_role_input": "DEPENDENT"}


def show(label, year, home, expected=None, outs=OUT):
    for which in ("main", "new"):
        r = simulate(year, [home], which, outs=outs)
        line = {v: [round(float(x), 2) for x in r[v]] for v in outs}
        note = ""
        if expected and which == "new":
            good = [bool(x) for x in r[NAME]] == expected[0] and np.allclose(r["medicaid_magi"], expected[1]) and np.allclose(r["aca_magi"], expected[1])
            note = "MATCHES THE HAND ANSWER" if good else f"DIFFERS FROM THE HAND ANSWER {expected}"
        print("CASE", label, year, which, line, note, flush=True)


# 1, 2025. Ana, 19, wages $900 and interest $100, is on Bea's return. Her husband Carl, 22, files his own separate return.
# (f)(2)(C) fails for Ana, and she has gross income, so she must file: Bea's unit counts 30,000 + 1,000.
show("1 Ana", 2025, (
    {"bea": {"age": 48, "employment_income": 30_000, **HEAD}, "ana": {"age": 19, "employment_income": 900, "taxable_interest_income": 100, **DEP}, "carl": {"age": 22, "employment_income": 14_000, **HEAD}},
    {"bea_unit": {"members": ["bea", "ana"], "filing_status": "HEAD_OF_HOUSEHOLD"}, "carl_unit": {"members": ["carl"], "filing_status": "SEPARATE"}},
    [["bea"], ["ana", "carl"]]), ([True, True, False], [31_000, 14_000]))
# 2 and 3. Dee, 20, interest $1,300, on her mother's return. Eli, 21, wages $15,000, on his father's.
# 2025, father files separately: neither spouse files a return. Dee's interest is under $1,350. Eli's limit is 15,000 + 450. Neither must file.
# 2026, father is head of household: each is claimed by another taxpayer, so (iv) is gone for both and both must file.
def dee(status):
    return ({"mother": {"age": 50, "employment_income": 28_000, **HEAD}, "dee": {"age": 20, "taxable_interest_income": 1_300, **DEP}, "father": {"age": 55, "employment_income": 40_000, **HEAD}, "eli": {"age": 21, "employment_income": 15_000, **DEP}},
            {"m": {"members": ["mother", "dee"], "filing_status": "HEAD_OF_HOUSEHOLD"}, "f": {"members": ["father", "eli"], "filing_status": status}},
            [["mother"], ["dee", "eli"], ["father"]])
show("2 Dee and Eli", 2025, dee("SEPARATE"), ([True, False, True, False], [28_000, 40_000]))
show("3 Dee and Eli", 2026, dee("HEAD_OF_HOUSEHOLD"), ([True, True, True, True], [29_300, 55_000]))
# 4, 2026. Hal claims Finn (18, $600), Finn's wife Gia (18, $0) and Finn's unmarried sister Ivy (16, $800).
# Finn and Gia must file. Ivy has clause (i) and $800 is under $1,350, so she need not. Hal's unit: 20,000 + 600.
show("4 Hal", 2026, (
    {"hal": {"age": 60, "employment_income": 20_000, **HEAD}, "finn": {"age": 18, "employment_income": 600, **DEP}, "gia": {"age": 18, **DEP}, "ivy": {"age": 16, "employment_income": 800, **DEP}},
    {"h": {"members": ["hal", "finn", "gia", "ivy"], "filing_status": "HEAD_OF_HOUSEHOLD"}},
    [["hal"], ["finn", "gia"], ["ivy"]]), ([True, True, True, False], [20_600]))

# 5. Is a claimed person who has their own tax unit covered? Pat has a unit, is claimed by the parent, and is married to Sam, who files separately.
for year in (2025, 2026):
    for sam_status in ("SEPARATE", "SINGLE"):
        show(f"5 Pat claimed from own unit, Sam's unit {sam_status}", year, (
            {"parent": {"age": 45, "employment_income": 25_000, **HEAD}, "pat": {"age": 18, "employment_income": 1_000, "claimed_as_dependent_on_another_return": True, "medicaid_claiming_tax_unit_id": 1, **HEAD}, "sam": {"age": 18, **HEAD}},
            {"a": {"members": ["parent"], "tax_unit_id": 1, "filing_status": "HEAD_OF_HOUSEHOLD"}, "b": {"members": ["pat"], "tax_unit_id": 2, "filing_status": "SINGLE"}, "c": {"members": ["sam"], "tax_unit_id": 3, "filing_status": sam_status}},
            [["parent"], ["pat", "sam"]]), outs=OUT + ["medicaid_is_tax_dependent"])
# 6. The way the documentation says to enter a claimed spouse who also files: is Sam, who files, required?
for year in (2025, 2026):
    show("6 Sam own separate unit and claimed", year, (
        {"parent": {"age": 45, "employment_income": 25_000, **HEAD}, "pat": {"age": 18, "employment_income": 1, **DEP}, "sam": {"age": 18, "employment_income": 500, "claimed_as_dependent_on_another_return": True, **HEAD}},
        {"a": {"members": ["parent", "pat"], "filing_status": "HEAD_OF_HOUSEHOLD"}, "c": {"members": ["sam"], "filing_status": "SEPARATE"}},
        [["parent"], ["pat", "sam"]]))

# Random households. The rule below reads only the inputs: who is on which unit, statuses, claims, wages and interest.
LIMIT = {2016: (1050, 350, 6300), 2017: (1050, 350, 6350), 2018: (1050, 350, 12000), 2023: (1250, 400, 13850), 2025: (1350, 450, 15750), 2026: (1350, 450, 16100)}


def build(rng, i, entered):
    """Returns a home and, for each person, what the rule needs."""
    k, tag, a = i % 7, f"{i:04d}_", rng.randint
    people, units, couples, facts = {}, {}, [], {}

    def add(name, age, role, unit, claim=False):
        wages = rng.choice([0, 0, 1, 500, 1000, 1349, 1350, 1351, 3000, 9000, 15000, 20000])
        interest = rng.choice([0, 0, 0, 1, 900, 1350, 1351, 2000])
        q = tag + name
        people[q] = {"age": age, "employment_income": wages, "taxable_interest_income": interest}
        if entered:
            people[q]["tax_unit_role_input"] = role
        if claim:
            people[q][claim] = True
        facts[q] = {"role": role, "unit": tag + unit, "wages": wages, "interest": interest, "claim": bool(claim), "spouse": None}
        units.setdefault(tag + unit, {"members": []})["members"].append(q)
        return q

    def wed(x, y):
        facts[x]["spouse"], facts[y]["spouse"] = y, x
        couples.append([x, y])

    young = lambda: a(18, 23) if entered else a(15, 18)
    status = lambda: rng.choice(["SEPARATE", "SEPARATE", "HEAD_OF_HOUSEHOLD", "SINGLE"])
    claim = lambda: rng.choice([False, False, "claimed_as_dependent_on_another_return", "claimable_as_dependent_on_another_return"])
    st = {}
    if k in (0, 1):  # each spouse on their own parent's return
        add("p1", a(40, 60), "HEAD", "a"), add("p2", a(40, 60), "HEAD", "b")
        wed(add("x", young(), "DEPENDENT", "a"), add("y", young(), "DEPENDENT", "b"))
        st = {"a": status(), "b": status()}
    elif k in (2, 3):  # a dependent and a spouse with an own unit, sometimes with a baby
        add("p1", a(40, 60), "HEAD", "a")
        wed(add("x", young(), "DEPENDENT", "a"), add("y", a(16, 25) , "HEAD", "b", claim()))
        if k == 3:
            add("baby", 0, "DEPENDENT", "b")
        st = {"a": status(), "b": rng.choice(["SEPARATE", "SEPARATE", "SINGLE"])}
    elif k == 4:  # one taxpayer claims both, and an unmarried child
        add("p1", a(40, 60), "HEAD", "a")
        wed(add("x", young(), "DEPENDENT", "a"), add("y", young(), "DEPENDENT", "a"))
        add("z", a(10, 17), "DEPENDENT", "a")
        st = {"a": status()}
    elif k == 5:  # parents file jointly and claim a dependent whose spouse has an own unit
        wed(add("p1", a(45, 60), "HEAD", "a"), add("p2", a(40, 44), "SPOUSE", "a"))
        wed(add("x", young(), "DEPENDENT", "a"), add("y", a(18, 25), "HEAD", "b", claim()))
        st = {"a": "JOINT", "b": rng.choice(["SEPARATE", "SINGLE"])}
    else:  # nobody married
        add("p1", a(40, 60), "HEAD", "a"), add("x", young(), "DEPENDENT", "a"), add("z", a(5, 17), "DEPENDENT", "a")
        st = {"a": status()}
    for name, s in st.items():
        units[tag + name]["filing_status"] = s
    couples += [[q] for q in people if facts[q]["spouse"] is None]
    return (people, units, couples), facts


def rule(q, facts, units, year):
    f, (floor, extra, full) = facts[q], LIMIT[year]
    gross, special = f["wages"] + f["interest"], 2018 <= year <= 2025
    s = facts.get(f["spouse"])
    if s:
        files = s["role"] != "DEPENDENT" and units[s["unit"]]["filing_status"] == "SEPARATE"
        claimed = s["role"] == "DEPENDENT" or s["claim"]
        if special and files:
            return gross > 0
        if not special and (files or claimed):
            return True
    limit = min(full, max(floor, f["wages"] + extra))
    return f["interest"] > floor or (gross > limit if special else gross >= limit)


for year in LIMIT:
    for entered in (True, False):
        rng = random.Random(7 * year + entered)
        homes, facts, units = [], {}, {}
        for i in range(420):
            home, f = build(rng, i, entered)
            homes.append(home), facts.update(f), units.update(home[1])
        names, unit_names = list(facts), list(units)
        try:
            R = {w: simulate(year, homes, w) for w in FORMULA}
        except Exception as error:
            print("RANDOM", year, entered, type(error).__name__, str(error)[:200])
            continue
        wrong, differs, other = collections.Counter(), collections.Counter(), 0
        for i, q in enumerate(names):
            was, now = (bool(R[w][NAME][i]) for w in ("main", "new"))
            if facts[q]["role"] != "DEPENDENT":
                other += was != now
                continue
            right = rule(q, facts, units, year)
            differs[f"{was}->{now}"] += was != now
            for w, value in (("main", was), ("new", now)):
                if value != right:
                    wrong[w] += 1
                    if w == "new" and wrong[w] < 6:
                        print("   NEW DIFFERS", q, facts[q], facts.get(facts[q]["spouse"]), "model", now, "rule", right)
        money = collections.Counter()
        for i, u in enumerate(unit_names):
            total = sum(facts[q]["wages"] + facts[q]["interest"] for q in units[u]["members"] if facts[q]["role"] != "DEPENDENT" or rule(q, facts, units, year))
            for w in FORMULA:
                if abs(R[w]["medicaid_magi"][i] - total) > 0.5:
                    money[w] += 1
                    if w == "new" and money[w] < 4:
                        print("   MONEY DIFFERS", u, units[u], float(R[w]["medicaid_magi"][i]), total)
        print(f"RANDOM {year} roles entered {entered}: {len(names)} people, {sum(f['role'] == 'DEPENDENT' for f in facts.values())} dependents; changed from main {dict(+differs)}; "
              f"non-dependents changed {other}; answers unlike the rule: main {wrong['main']}, new {wrong['new']}; unit incomes unlike the rule: main {money['main']}, new {money['new']}", flush=True)
        # The same homes with no marital units entered.
        if entered:
            R = {w: simulate(year, homes, w, marital=False) for w in FORMULA}
            d = [names[i] for i in np.where(R["main"][NAME] != R["new"][NAME])[0]]
            print("   no marital units entered: people whose answer differs from main:", len(d), d[:5], flush=True)
print("DONE")
