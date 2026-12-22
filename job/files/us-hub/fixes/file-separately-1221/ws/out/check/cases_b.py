"""Random households against a rule that reads only the inputs, with one claim input per simulation."""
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


# Random households. The rule below reads only the inputs: who is on which unit, statuses, claims, wages and interest.
LIMIT = {2016: (1050, 350, 6300), 2017: (1050, 350, 6350), 2018: (1050, 350, 12000), 2023: (1250, 400, 13850), 2025: (1350, 450, 15750), 2026: (1350, 450, 16100)}


def build(rng, i, entered, claim_input):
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
    claim = lambda: rng.choice([False, claim_input])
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
        wed(add("x", young(), "DEPENDENT", "a"), add("y", young() if entered else a(15, 17), "DEPENDENT", "a"))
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


for year, entered, claim_input in [(y, e, c) for y in LIMIT for e in (True, False) for c in ("claimed_as_dependent_on_another_return", "claimable_as_dependent_on_another_return")]:
    if True:
        rng = random.Random(7 * year + entered)
        homes, facts, units, people_age = [], {}, {}, {}
        for i in range(420):
            home, f = build(rng, i, entered, claim_input)
            homes.append(home), facts.update(f), units.update(home[1]), people_age.update({q: d["age"] for q, d in home[0].items()})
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
            if not entered and max(people_age[q] for q in units[u]["members"]) < 18:
                continue  # no head is inferred, so the return itself has no income on main or now
            total = sum(facts[q]["wages"] + facts[q]["interest"] for q in units[u]["members"] if facts[q]["role"] != "DEPENDENT" or rule(q, facts, units, year))
            for w in FORMULA:
                if abs(R[w]["medicaid_magi"][i] - total) > 0.5:
                    money[w] += 1
                    if w == "new" and money[w] < 4:
                        print("   MONEY DIFFERS", u, units[u], float(R[w]["medicaid_magi"][i]), total)
        print(f"RANDOM {year} roles entered {entered}, input {claim_input[:9]}: {len(names)} people, {sum(f['role'] == 'DEPENDENT' for f in facts.values())} dependents; changed from main {dict(+differs)}; "
              f"non-dependents changed {other}; answers unlike the rule: main {wrong['main']}, new {wrong['new']}; unit incomes unlike the rule: main {money['main']}, new {money['new']}", flush=True)
        # The same homes with no marital units entered.
        if entered:
            R = {w: simulate(year, homes, w, marital=False) for w in FORMULA}
            d = [names[i] for i in np.where(R["main"][NAME] != R["new"][NAME])[0]]
            print("   no marital units entered: people whose answer differs from main:", len(d), d[:5], flush=True)
print("DONE")
