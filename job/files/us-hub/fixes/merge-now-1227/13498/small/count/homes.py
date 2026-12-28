"""Made-up homes for 2025 and 2026 and their lawful federal income tax. No import of the model.

Amounts: Rev. Proc. 2024-40 as changed by Public Law 119-21 (2025), Rev. Proc. 2025-32 (2026); 26 USC 24(h): $2,200 a child under 17, $500 another dependent.
Only wages, the standard deduction, and incomes above the earned income credit's end.
"""

import random

INF = float("inf")
RATES = {
    (2025, "joint"): (31500, [(23850, 0.10), (96950, 0.12), (206700, 0.22), (394600, 0.24)]),
    (2025, "head"): (23625, [(17000, 0.10), (64850, 0.12), (103350, 0.22), (197300, 0.24)]),
    (2025, "single"): (15750, [(11925, 0.10), (48475, 0.12), (103350, 0.22), (197300, 0.24)]),
    (2026, "joint"): (32200, [(24800, 0.10), (100800, 0.12), (211400, 0.22), (403550, 0.24)]),
    (2026, "head"): (24150, [(17700, 0.10), (67450, 0.12), (105700, 0.22), (201750, 0.24)]),
    (2026, "single"): (16100, [(12400, 0.10), (50400, 0.12), (105700, 0.22), (201775, 0.24)]),
}
RATES |= {(y, "separate"): RATES[y, "single"] for y in (2025, 2026)}


def law(year, status, wages, children=0, others=0, extra=0.0):
    """children: under 17. others: every other dependent. extra: taxable income beside the wages."""
    deduction, steps = RATES[year, status]
    base, total, low = max(0.0, wages + extra - deduction), 0.0, 0.0
    assert base <= steps[-1][0], (year, status, wages)
    for top, rate in steps:
        total += rate * max(0.0, min(base, top) - low)
        low = top
    total -= min(total, 500 * others)
    credit = 2200 * children
    used = min(total, credit)
    back = min(credit - used, 1700 * children, max(0.0, 0.15 * (wages - 2500)))
    return round(total - used - back, 2)


# The second household that stands before the home in the same calculation.
NEIGHBOURS = {
    "alone": None,
    "head": ({"h": {"age": 42, "is_tax_unit_head": True}}, {}),
    "head+dependent": ({"h": {"age": 42, "is_tax_unit_head": True}, "c": {"age": 8, "is_tax_unit_dependent": True}}, {}),
    "head+spouse": ({"h": {"age": 42, "is_tax_unit_head": True}, "s": {"age": 41, "is_tax_unit_spouse": True}}, {}),
    "head+spouse+dependent": ({"h": {"age": 42, "is_tax_unit_head": True}, "s": {"age": 41, "is_tax_unit_spouse": True}, "c": {"age": 8, "is_tax_unit_dependent": True}}, {}),
    "head+spouse false": ({"h": {"age": 42, "is_tax_unit_head": True, "is_tax_unit_spouse": False}}, {}),
    "head+status": ({"h": {"age": 42, "is_tax_unit_head": True}}, {"filing_status": "SINGLE"}),
    "head+dependent+status": ({"h": {"age": 42, "is_tax_unit_head": True}, "c": {"age": 8, "is_tax_unit_dependent": True}}, {"filing_status": "HEAD_OF_HOUSEHOLD"}),
}


def home(kind, year, people, unit, right, **more):
    return {"kind": kind, "year": year, "people": people, "unit": unit, "law": right, **more}


def ordinary(r, n):
    out = []
    for _ in range(n):
        year = r.choice([2025, 2026])
        t = r.random()
        people, status = {}, "single"
        grown = r.randint(25, 60)
        people["a"] = {"age": grown}
        kids, other = [], False
        if t < 0.25:
            wages = r.randrange(30000, 190000, 100)
        elif t < 0.5:
            kids, status = [r.randint(0, 17) for _ in range(r.choice([1, 2]))], "head"
            wages = r.randrange(66000, 190000, 100)
        elif t < 0.8:
            kids, status = [r.randint(0, 17) for _ in range(r.choice([1, 2, 3]))], "joint"
            wages = r.randrange(76000, 230000, 100)
        elif t < 0.88:
            status, wages = "joint", r.randrange(50000, 230000, 100)
        else:
            kids, other = [r.randint(0, 17) for _ in range(r.choice([1, 2]))], True
            status = r.choice(["head", "joint"])
            wages = r.randrange(95000, 190000, 100)
        roles = {"a": "is_tax_unit_head"}
        unit = {}
        if status == "joint":
            people["b"] = {"age": max(22, grown + r.randint(-6, 6))}
            roles["b"] = "is_tax_unit_spouse"
            share = r.choice([0, 0, 0.3, 0.5]) * wages // 100 * 100
            people["b"]["employment_income"] = share
            people["a"]["employment_income"] = wages - share
            if r.random() < 0.5:
                unit["cohabitating_spouses"] = True
        else:
            people["a"]["employment_income"] = wages
        ended = False
        for i, age in enumerate(kids):
            p = people[f"c{i}"] = {"age": age}
            roles[f"c{i}"] = "is_tax_unit_dependent"
            if age >= 14 and r.random() < 0.15:
                p["employment_income"] = {str(year - 1): 300, str(year): 0}
                ended = True
        if other:
            people["g"] = {"age": r.randint(max(66, grown + 18), 90)}
            roles["g"] = "is_tax_unit_dependent"
        t = r.random()
        gap = "none entered"
        if t >= 0.25:
            left = r.choice(list(roles)) if t >= 0.6 else None
            # A grandparent without an entry would be read as a spouse on every version.
            if left == "g":
                left = "a"
            gap = "complete" if left is None else f"without {left[0]}"
            for name, role in roles.items():
                if name != left:
                    people[name][role] = True
        elif other:
            people["g"]["is_tax_unit_dependent"] = True
            gap = "grandparent only"
        young = sum(a < 17 for a in kids)
        out.append(home("ordinary", year, people, unit, law(year, status, wages, young, len(kids) - young + other), gap=gap, ended=ended))
    return out


def kinds(r):
    out = []

    def pair(kind_a, law_a, kind_b, law_b, year, people, unit):
        out.append(home(kind_a, year, people, unit, law_a, twin=True))
        out.append(home(kind_b, year, people, unit, law_b, twin=True))

    for _ in range(60):  # living together, no role entry for either
        year, wages, age, baby = r.choice([2025, 2026]), r.randrange(70000, 190000, 100), r.choice([16, 17]), r.random() < 0.3
        people = {"a": {"age": r.randint(34, 50), "employment_income": wages}, "t": {"age": age}}
        if r.random() < 0.5:
            people["a"]["is_tax_unit_dependent"] = False
        if baby:
            people["b"] = {"age": 1, "is_tax_unit_dependent": True}
        pair("together: couple", law(year, "joint", wages, baby), "together: parent, separate return", law(year, "separate", wages, baby + (age == 16), age == 17), year, people, {"cohabitating_spouses": True})
    for _ in range(40):  # the same parent, the teenager's parent ID names them
        year, wages, age, baby = r.choice([2025, 2026]), r.randrange(70000, 190000, 100), r.choice([16, 17]), r.random() < 0.3
        people = {"a": {"age": r.randint(34, 50), "employment_income": wages, "person_id": 11}, "t": {"age": age, "person_id": 12, r.choice(["parent_1_id", "parent_2_id"]): 11}}
        if baby:
            people["b"] = {"age": 1, "person_id": 13, "is_tax_unit_dependent": True}
        out.append(home("together: parent with parent ID", year, people, {"cohabitating_spouses": True}, law(year, "separate", wages, baby + (age == 16), age == 17)))
    for _ in range(20):  # the couple, the older one entered as head
        year, wages = r.choice([2025, 2026]), r.randrange(70000, 190000, 100)
        out.append(home("together: couple, head entered", year, {"a": {"age": r.randint(20, 40), "employment_income": wages, "is_tax_unit_head": True}, "t": {"age": r.choice([16, 17])}}, {"cohabitating_spouses": True}, law(year, "joint", wages)))
    for _ in range(45):  # joint return, a dependent adult, a teenager without an entry
        year, wages, age, old = r.choice([2025, 2026]), r.randrange(80000, 190000, 100), r.choice([16, 17]), r.choice([19, 20, 68, 75])
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages}, "o": {"age": old, "is_tax_unit_dependent": True}, "t": {"age": age}}
        if r.random() < 0.5:
            people["a"]["is_tax_unit_head"] = True
        pair("joint: spouse", law(year, "joint", wages, 0, 1), "joint: child of a widowed filer", law(year, "joint", wages, age == 16, 1 + (age == 17)), year, people, {"filing_status": "JOINT"})
    for _ in range(40):  # the widowed filer's child with a parent ID
        year, wages, age, old = r.choice([2025, 2026]), r.randrange(80000, 190000, 100), r.choice([16, 17]), r.choice([19, 20, 68, 75])
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages, "person_id": 11}, "o": {"age": old, "person_id": 12, "is_tax_unit_dependent": True}, "t": {"age": age, "person_id": 13, r.choice(["parent_1_id", "parent_2_id"]): 11}}
        if r.random() < 0.5:
            people["a"]["is_tax_unit_head"] = True
        out.append(home("joint: child with parent ID", year, people, {"filing_status": "JOINT"}, law(year, "joint", wages, age == 16, 1 + (age == 17))))
    for _ in range(20):  # a spouse whose parent ID names somebody who isn't there
        year, wages, age = r.choice([2025, 2026]), r.randrange(80000, 190000, 100), r.choice([16, 17])
        people = {"a": {"age": r.randint(20, 30), "employment_income": wages, "person_id": 11, "is_tax_unit_head": True}, "o": {"age": 68, "person_id": 12, "is_tax_unit_dependent": True}, "t": {"age": age, "person_id": 13, "parent_1_id": 14}}
        out.append(home("joint: spouse with an absent parent's ID", year, people, {"filing_status": "JOINT"}, law(year, "joint", wages, 0, 1)))
    for i in range(40):  # ended pay
        year, wages, age, paid = r.choice([2025, 2026]), r.randrange(66000, 190000, 100), r.choice([14, 15, 16, 17]), r.randrange(300, 12000, 100)
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": age, "employment_income": {str(year - 1): paid, str(year): 0}}}
        if i % 4:
            out.append(home("ended pay: supported child", year, people, {}, law(year, "head", wages, age < 17, age == 17), twin=True))
        else:
            out.append(home("ended pay: child on own savings", year, people, {}, law(year, "single", wages), twin=True))
    for i in range(40):  # an unrelated child who moved in during the year
        year, wages = r.choice([2025, 2026]), r.randrange(66000, 180000, 100)
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": r.randint(3, 15), "is_related_to_head_or_spouse": False, "lived_with_tax_filer_all_year": False}}
        if i % 4 == 0:
            people["t"]["taxable_interest_income"] = 12000
        out.append(home("unrelated child" + (" with $12,000 of interest" if i % 4 == 0 else ""), year, people, {}, law(year, "single", wages)))
    for _ in range(20):  # living together, no role entry for either, the younger one has pay
        year, wages, paid = r.choice([2025, 2026]), r.randrange(70000, 180000, 100), r.randrange(5000, 30000, 100)
        out.append(home("together: couple, both paid", year, {"a": {"age": r.randint(20, 45), "employment_income": wages}, "t": {"age": r.choice([16, 17]), "employment_income": paid}}, {"cohabitating_spouses": True}, law(year, "joint", wages + paid)))
    return out


# State income tax: the states that put a joint return's income on the head, three others, and Nevada without one.
PLACES = [("AR", 2025), ("DE", 2025), ("KY", 2025), ("MO", 2025), ("MS", 2025), ("MT", 2025), ("MT", 2023), ("IA", 2021), ("NV", 2025)]
ALL_STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()


def moved(h, state, year):
    def value(v):
        return {str(int(y) - h["year"] + year): x for y, x in v.items()} if isinstance(v, dict) else v

    return {**h, "people": {n: {k: value(v) for k, v in p.items()} for n, p in h["people"].items()}, "state": state, "year": year}


def entered(h):
    """The same home with every role entered: the older one the head, a spouse the spouse."""
    p = {n: dict(q) for n, q in h["people"].items()}
    p["a"]["is_tax_unit_head"] = True
    if h["kind"] in ("joint: child with parent ID", "joint: child of a widowed filer"):
        p["t"]["is_tax_unit_dependent"] = True
    else:
        p["t"]["is_tax_unit_spouse"] = True
    return {**h, "people": p, "kind": "entered " + h["kind"]}


def rejected():
    """The five homes that the earlier reading named."""
    t = {"cohabitating_spouses": True}
    rows = [(40, 17, 150000, 24000), (21, 17, 150000, 24000), (43, 16, 159500, 0), (43, 17, 159600, 0), (40, 16, 150000, 0)]
    return [home("together: named", 2025, {"a": {"age": a, "employment_income": w}, "t": {"age": b, **({"employment_income": x} if x else {})}}, t, None) for a, b, w, x in rows]


def state_homes():
    """[(home, second households)], each home with a state."""
    few, every = ["alone", "head", "head+dependent", "head+spouse"], list(NEIGHBOURS)
    base = [h for h in all_homes() if h["kind"] not in ("together: parent, separate return",)]
    pick = lambda start: [h for h in base if h["kind"].startswith(start)]
    out = []
    for state, year in PLACES:
        for h in rejected():
            out += [(moved(h, state, year), few), (moved(entered(h), state, year), few)]
        out += [(moved(h, state, year), few) for h in pick("together") + pick("ended pay") + pick("unrelated") + pick("ordinary")[:100]]
        for h in pick("joint"):
            out += [(moved(h, state, year), every), (moved(entered(h), state, year), every)]
    for state in ALL_STATES:
        for h in pick("joint: spouse")[:10] + pick("joint: child with")[:4] + pick("joint: child of")[:4]:
            g = {**h, "kind": "51 " + h["kind"]}
            out += [(moved(g, state, 2025), every), (moved({**entered(h), "kind": "51 entered " + h["kind"]}, state, 2025), every)]
    return out


def named():
    """(label, home, neighbour kind)."""
    out = []

    def add(label, neighbour, right, people, unit, year=2025):
        out.append({**home("named", year, people, unit, right), "label": label, "neighbour": neighbour})

    together = {"cohabitating_spouses": True}
    for n in NEIGHBOURS:
        add("parent 159,600, child 17, together", n, law(2025, "separate", 159600, 0, 1), {"a": {"age": 43, "employment_income": 159600}, "t": {"age": 17}}, together)
        add("couple 159,500, spouse 16, together", n, law(2025, "joint", 159500), {"a": {"age": 43, "employment_income": 159500}, "t": {"age": 16}}, together)
        add("couple 157,900, spouse 16, together", n, law(2025, "joint", 157900), {"a": {"age": 43, "employment_income": 157900}, "t": {"age": 16}}, together)
        add("parent 150,000, child 16, together", n, law(2025, "separate", 150000, 1), {"a": {"age": 40, "employment_income": 150000}, "t": {"age": 16}}, together)
        add("couple of 40 and 17 (24,000), 150,000, together", n, law(2025, "joint", 174000), {"a": {"age": 40, "employment_income": 150000}, "t": {"age": 17, "employment_income": 24000}}, together)
        add("the same couple, head and spouse entered", n, law(2025, "joint", 174000), {"a": {"age": 40, "employment_income": 150000, "is_tax_unit_head": True}, "t": {"age": 17, "employment_income": 24000, "is_tax_unit_spouse": True}}, together)
        add("couple of 21 and 17 (24,000), 150,000, together", n, law(2025, "joint", 174000), {"a": {"age": 21, "employment_income": 150000}, "t": {"age": 17, "employment_income": 24000}}, together)
    for spot in ("parent_1_id", "parent_2_id"):
        for named_id in (11, 12, 0):
            right = law(2025, "joint", 150000, 1, 1) if named_id == 11 else law(2025, "joint", 150000, 0, 1)
            add(f"joint 150,000, dependent 19, teenager 16, {spot} {named_id}", "alone", right, {"a": {"age": 40, "employment_income": 150000, "person_id": 11, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "o": {"age": 19, "person_id": 12, "is_tax_unit_dependent": True}, "t": {"age": 16, "person_id": 13, spot: named_id}}, {"filing_status": "JOINT"})
            right = law(2025, "separate", 150000, 0, 1) if named_id == 11 else law(2025, "joint", 150000)
            add(f"150,000, teenager 17, together, {spot} {named_id}", "head", right, {"a": {"age": 40, "employment_income": 150000, "person_id": 11, "is_tax_unit_dependent": False}, "t": {"age": 17, "person_id": 12, spot: named_id}}, together)
    for age in (15, 16, 17, 18):
        add(f"joint 150,000, dependent 19, person of {age}: by law as a child", "alone", law(2025, "joint", 150000, age < 17, 1 + (age >= 17)), {"a": {"age": 40, "employment_income": 150000, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "o": {"age": 19, "is_tax_unit_dependent": True}, "t": {"age": age}}, {"filing_status": "JOINT"})
        add(f"150,000, person of {age}, together: by law as a couple", "head+dependent", law(2025, "joint", 150000), {"a": {"age": 40, "employment_income": 150000}, "t": {"age": age}}, together)
    for share, right in ((0.49, 25067), (0.5, 25067), (0.51, 24567)):
        add(f"unrelated child of 12, share of support {share}", "alone", right, {"a": {"age": 40, "employment_income": 150000, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": 12, "is_related_to_head_or_spouse": False, "share_of_care_and_support_costs_paid_by_tax_filer": share}}, {})
    for age, pay in ((16, 0), (16, 0.01), (17, 0), (18, 0)):
        add(f"150,000, supported child of {age}, 300 last year, {pay} now", "alone", law(2025, "head", 150000, age < 17, age >= 17), {"a": {"age": 40, "employment_income": 150000, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": age, "employment_income": {"2024": 300, "2025": pay}}}, {})
    for n in ("alone", "head+spouse"):
        for spot in ({}, {"is_tax_unit_head": True}):
            add("joint 150,000, dependent 19, child 16 with parent ID" + (", filer entered as head" if spot else ""), n, law(2025, "joint", 150000, 1, 1), {"a": {"age": 40, "employment_income": 150000, "person_id": 11, **spot}, "o": {"age": 19, "person_id": 12, "is_tax_unit_dependent": True}, "t": {"age": 16, "person_id": 13, "parent_1_id": 11}}, {"filing_status": "JOINT"})
    add("parent 150,000, child 12", "head+dependent", 19238, {"a": {"age": 40, "employment_income": 150000}, "t": {"age": 12}}, {})
    add("parent 150,000, child 12", "head+spouse+dependent", 19238, {"a": {"age": 40, "employment_income": 150000}, "t": {"age": 12}}, {})
    add("couple 100,000, children 12 and 9, one entered", "alone", 3343, {"a": {"age": 40, "employment_income": 100000, "is_tax_unit_head": True}, "b": {"age": 39, "is_tax_unit_spouse": True}, "c": {"age": 12, "is_tax_unit_dependent": True}, "d": {"age": 9}}, {})
    return out


def all_homes():
    r = random.Random(13498)
    homes = ordinary(r, 480) + kinds(r)
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


if __name__ == "__main__":
    import collections

    H = all_homes()
    print(len(H), collections.Counter(h["kind"] for h in H), len(named()))
    for args, right in {(2025, "head", 159600, 0, 1): 23242, (2025, "head", 159500, 1): 21518, (2025, "head", 157900, 1): 21134, (2025, "separate", 159600, 0, 1): 26871, (2025, "joint", 159500): 17988,
                        (2025, "joint", 157900): 17636, (2025, "joint", 150000, 1, 1): 13198, (2025, "joint", 150000, 0, 1): 15398, (2025, "head", 150000, 0, 1): 20938, (2025, "separate", 150000, 0, 1): 24567,
                        (2025, "separate", 150000, 1): 22867, (2025, "head", 150000, 1): 19238, (2025, "joint", 100000, 2): 3343}.items():
        assert law(*args) == right, (args, law(*args), right)
    print("hand amounts agree")
