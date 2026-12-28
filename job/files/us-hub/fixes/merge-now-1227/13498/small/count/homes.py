"""Made-up homes for 2025 and 2026 and their lawful federal income tax. No import of the model.

Amounts: Rev. Proc. 2024-40 as changed by Public Law 119-21 (2025), Rev. Proc. 2025-32 (2026); 26 USC 24 (a child under 17 $2,200, of which $1,700 can be paid out; another dependent $500) and 26 USC 32.
Only wages and the standard deduction. Pay starts at $15,000; half of the homes earn less than $60,000.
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
# Earned income credit by the number of children: phase-in rate, most, start of the phase-out (not joint, joint), rate of the phase-out.
EARNED = {
    2025: [(0.0765, 649, 10620, 17730, 0.0765), (0.34, 4328, 23350, 30470, 0.1598), (0.40, 7152, 23350, 30470, 0.2106), (0.45, 8046, 23350, 30470, 0.2106)],
    2026: [(0.0765, 664, 10860, 18140, 0.0765), (0.34, 4427, 23890, 31160, 0.1598), (0.40, 7316, 23890, 31160, 0.2106), (0.45, 8231, 23890, 31160, 0.2106)],
}


def earned_credit(year, status, wages, children, grown):
    """grown: a filer is 25 to 64, which the credit without children needs. None on a separate return of spouses who live together."""
    if status == "separate" or (not children and not grown):
        return 0.0
    rate, most, other, joint, back = EARNED[year][min(children, 3)]
    return max(0.0, min(most, rate * wages) - back * max(0.0, wages - (joint if status == "joint" else other)))


def law(year, status, wages, children=0, others=0, earned=None, grown=True):
    """children: under 17. others: every other dependent. earned: children for the earned income credit, if not the same as children."""
    deduction, steps = RATES[year, status]
    base, total, low = max(0.0, wages - deduction), 0.0, 0.0
    assert base <= steps[-1][0], (year, status, wages)
    for top, rate in steps:
        total += rate * max(0.0, min(base, top) - low)
        low = top
    total -= min(total, 500 * others)
    credit = 2200 * children
    used = min(total, credit)
    back = min(credit - used, 1700 * children, max(0.0, 0.15 * (wages - 2500)))
    return round(total - used - back - earned_credit(year, status, wages, children if earned is None else earned, grown), 2)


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


def pay(r, most):
    """From $15,000, half of the homes below $60,000."""
    return r.randrange(15000, 60000, 100) if r.random() < 0.5 else r.randrange(60000, most, 100)


def ordinary(r, n):
    out = []
    for _ in range(n):
        year = r.choice([2025, 2026])
        t = r.random()
        people, status = {}, "single"
        grown = r.randint(25, 60)
        people["a"] = {"age": grown}
        kids, other = [], False
        if t < 0.2:
            wages = pay(r, 190000)
        elif t < 0.5:
            kids, status = [r.randint(0, 17) for _ in range(r.choice([1, 2]))], "head"
            wages = pay(r, 190000)
        elif t < 0.8:
            kids, status = [r.randint(0, 17) for _ in range(r.choice([1, 2, 3]))], "joint"
            wages = pay(r, 230000)
        elif t < 0.88:
            status, wages = "joint", pay(r, 230000)
        else:
            kids, other = [r.randint(0, 17) for _ in range(r.choice([1, 2]))], True
            status = r.choice(["head", "joint"])
            wages = pay(r, 190000)
        roles = {"a": "is_tax_unit_head"}
        unit = {}
        if status == "joint":
            people["b"] = {"age": min(64, max(22, grown + r.randint(-6, 6)))}
            roles["b"] = "is_tax_unit_spouse"
            share = r.choice([0, 0, 0.3, 0.5]) * wages // 100 * 100
            people["b"]["employment_income"] = share
            people["a"]["employment_income"] = wages - share
            if r.random() < 0.5:
                unit["cohabitating_spouses"] = True
            if r.random() < 0.3:
                unit["filing_status"] = "JOINT"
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
        out.append(home("ordinary", year, people, unit, law(year, status, wages, young, len(kids) - young + other, len(kids)), gap=gap, ended=ended, wages=wages))
    return out


JOINT = {"filing_status": "JOINT"}
TOGETHER = {"cohabitating_spouses": True}


def kinds(r):
    out = []

    def add(kind, year, people, unit, right, **more):
        out.append(home(kind, year, people, unit, right, **more))

    def widowed(year, wages, age):
        return law(year, "joint", wages, age < 17, 1 + (age == 17), 1)

    for _ in range(60):  # joint return, a dependent adult, a teenager without an entry
        year, wages, age = r.choice([2025, 2026]), pay(r, 190000), r.choice([16, 17])
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages}, "o": {"age": r.choice([19, 20, 68, 75]), "is_tax_unit_dependent": True}, "t": {"age": age}}
        if r.random() < 0.5:
            people["a"]["is_tax_unit_head"] = True
        add("joint: child of 16 or 17 of a widowed filer", year, people, JOINT, widowed(year, wages, age), twin=True, wages=wages)
        add("joint: spouse of 16 or 17 without an entry", year, people, JOINT, law(year, "joint", wages, 0, 1, 0), twin=True, wages=wages)
    for _ in range(20):  # a younger child
        year, wages, age = r.choice([2025, 2026]), pay(r, 190000), r.randint(3, 15)
        add("joint: child under 16 of a widowed filer", year, {"a": {"age": r.randint(30, 50), "employment_income": wages, "is_tax_unit_head": True}, "o": {"age": r.choice([19, 68]), "is_tax_unit_dependent": True}, "t": {"age": age}}, JOINT, widowed(year, wages, age), wages=wages)
    for _ in range(30):  # the spouse has the entry
        year, wages = r.choice([2025, 2026]), pay(r, 190000)
        add("joint: spouse of 16 or 17 with a spouse entry", year, {"a": {"age": r.randint(25, 40), "employment_income": wages, "is_tax_unit_head": True}, "o": {"age": r.choice([19, 68]), "is_tax_unit_dependent": True}, "t": {"age": r.choice([16, 17]), "is_tax_unit_spouse": True}}, JOINT, law(year, "joint", wages, 0, 1, 0), wages=wages)
    for _ in range(30):  # the teenager's pay ended
        year, wages, age = r.choice([2025, 2026]), pay(r, 190000), r.choice([16, 17])
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True}, "o": {"age": r.choice([19, 68]), "is_tax_unit_dependent": True}, "t": {"age": age, "employment_income": {str(year - 1): r.randrange(300, 12000, 100), str(year): 0}}}
        add("joint: the same child, pay ended", year, people, JOINT, widowed(year, wages, age), twin=True, wages=wages)
        add("joint: the same spouse, pay ended", year, people, JOINT, law(year, "joint", wages, 0, 1, 0), twin=True, wages=wages)
    for _ in range(20):  # the widowed filer's child with a parent ID
        year, wages, age = r.choice([2025, 2026]), pay(r, 190000), r.choice([16, 17])
        add("joint: child with parent ID", year, {"a": {"age": r.randint(38, 50), "employment_income": wages, "person_id": 11, "is_tax_unit_head": True}, "o": {"age": r.choice([19, 68]), "person_id": 12, "is_tax_unit_dependent": True}, "t": {"age": age, "person_id": 13, r.choice(["parent_1_id", "parent_2_id"]): 11}}, JOINT, widowed(year, wages, age), wages=wages)
    for i in range(80):  # ended pay
        year, wages, age, paid = r.choice([2025, 2026]), pay(r, 190000), r.choice([14, 15, 16, 17]), r.randrange(300, 12000, 100)
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": age, "employment_income": {str(year - 1): paid, str(year): 0}}}
        if i % 4:
            add("ended pay: supported child", year, people, {}, law(year, "head", wages, age < 17, age == 17, 1), wages=wages)
        else:  # 26 USC 32(c)(3)(A) leaves out the support test, so the earned income credit stays
            add("ended pay: child on own savings", year, people, {}, law(year, "single", wages, 0, 0, 1), wages=wages)
    for _ in range(40):  # living together, no role entry for either
        year, wages, age, baby = r.choice([2025, 2026]), pay(r, 190000), r.choice([16, 17]), r.random() < 0.3
        people = {"a": {"age": r.randint(34, 50), "employment_income": wages}, "t": {"age": age}}
        if r.random() < 0.5:
            people["a"]["is_tax_unit_dependent"] = False
        if baby:
            people["b"] = {"age": 1, "is_tax_unit_dependent": True}
        add("together: couple", year, people, TOGETHER, law(year, "joint", wages, baby), twin=True, wages=wages)
        add("together: parent, separate return", year, people, TOGETHER, law(year, "separate", wages, baby + (age == 16), age == 17), twin=True, wages=wages)
    for _ in range(40):  # the same, the younger one's pay ended
        year, wages, age, baby, old = r.choice([2025, 2026]), pay(r, 190000), r.choice([16, 17]), r.random() < 0.5, r.randint(20, 40)
        people = {"a": {"age": old, "employment_income": wages}, "t": {"age": age, "employment_income": {str(year - 1): r.randrange(300, 12000, 100), str(year): 0}}}
        if baby:
            people["b"] = {"age": 1, "is_tax_unit_dependent": True}
        add("together: spouse whose pay ended", year, people, TOGETHER, law(year, "joint", wages, baby, grown=old >= 25), wages=wages, ended=True)
    for i in range(40):  # an unrelated child who moved in during the year
        year, wages = r.choice([2025, 2026]), pay(r, 180000)
        people = {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": r.randint(3, 15), "is_related_to_head_or_spouse": False, "lived_with_tax_filer_all_year": False}}
        if i % 4 == 0:
            people["t"]["taxable_interest_income"] = 12000
        add("ruled out: unrelated child" + (" with $12,000 of interest" if i % 4 == 0 else ""), year, people, {}, law(year, "single", wages), wages=wages)
    for _ in range(30):  # claimed on another return, lived there
        year, wages = r.choice([2025, 2026]), pay(r, 180000)
        add("ruled out: claimed elsewhere, didn't live there", year, {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": r.randint(3, 15), "claimed_as_dependent_on_another_return": True, "eitc_child_lived_with_taxpayer_more_than_half_year": False}}, {}, law(year, "single", wages), wages=wages)
    for _ in range(20):  # half of the support or less
        year, wages = r.choice([2025, 2026]), pay(r, 180000)
        add("ruled out: unrelated, half of the support or less", year, {"a": {"age": r.randint(38, 50), "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": r.randint(3, 15), "is_related_to_head_or_spouse": False, "share_of_care_and_support_costs_paid_by_tax_filer": r.choice([0.1, 0.4, 0.5])}}, {}, law(year, "single", wages), wages=wages)
    return out


ALL_STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()


def entered(h):
    """The same home with the entry that says what the child is by law."""
    p = {n: dict(q) for n, q in h["people"].items()}
    p["t"]["is_tax_unit_dependent"] = h["kind"].startswith(("ended pay: supported", "joint: child"))
    return {**h, "people": p, "kind": "entered " + h["kind"]}


def state_homes():
    """[(home, second households)], each home in every state for 2025, then the same home with the entry."""
    few = ["alone", "head+dependent", "head+spouse"]
    base = [h for h in all_homes() if h["year"] == 2025]
    pick = lambda start, n: [h for h in base if h["kind"].startswith(start)][:n]
    chosen = pick("ended pay: supported", 8) + pick("ruled out: unrelated child", 20)[1:5] + pick("ruled out: claimed", 4) + pick("ruled out: unrelated, half", 2) + pick("joint: child of", 4)
    chosen = [h for h in chosen if "interest" not in h["kind"]]
    return [(dict(g, state=s), few) for s in ALL_STATES for h in chosen for g in (h, entered(h))]


def named():
    """(label, home, neighbour kind)."""
    out = []

    def add(label, neighbour, right, people, unit, year=2025):
        out.append({**home("named", year, people, unit, right), "label": label, "neighbour": neighbour})

    for wages in (15000, 27000, 40000, 60000, 150000):
        for age in (15, 16, 17, 18):
            people = {"a": {"age": 45, "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "o": {"age": 19, "is_tax_unit_dependent": True}, "t": {"age": age}}
            child = law(2025, "joint", wages, age < 17, 1 + (age >= 17), 1)
            add(f"joint {wages:,}, dependent 19, child of {age} without an entry", "alone", child, people, JOINT)
            if age in (16, 17):
                add(f"joint {wages:,}, dependent 19, spouse of {age} entered as the spouse", "alone", law(2025, "joint", wages, 0, 1, 0), {**people, "t": {"age": age, "is_tax_unit_spouse": True}}, JOINT)
                add(f"joint {wages:,}, dependent 19, spouse of {age} without an entry, pay ended", "alone", law(2025, "joint", wages, 0, 1, 0), {**people, "t": {"age": age, "employment_income": {"2024": 300, "2025": 0}}}, JOINT)
    for n in NEIGHBOURS:
        add("joint 27,000, dependent 19, child of 16 without an entry", n, -6028, {"a": {"age": 45, "employment_income": 27000, "is_tax_unit_head": True}, "o": {"age": 19, "is_tax_unit_dependent": True}, "t": {"age": 16}}, JOINT)
    for wages in (15000, 20000, 27000, 40000, 150000):
        for age in (16, 17):
            for baby in (True, False):
                people = {"a": {"age": 21, "employment_income": wages}, "t": {"age": age, "employment_income": {"2024": 6000, "2025": 0}}}
                if baby:
                    people["b"] = {"age": 1, "is_tax_unit_dependent": True}
                add(f"together {wages:,}, spouse of {age} whose pay ended{', baby' if baby else ''}", "alone" if baby else "head+dependent", law(2025, "joint", wages, baby, grown=False), people, TOGETHER)
    for wages in (15000, 27000, 60000, 150000):
        for age, now in ((16, 0), (16, 0.01), (16, -100), (17, 0), (17, 0.01), (18, 0)):
            people = {"a": {"age": 40, "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": age, "employment_income": {"2024": 300, "2025": now}}}
            add(f"parent {wages:,}, supported child of {age}, 300 last year, {now} now", "alone", law(2025, "head", wages, age < 17, age >= 17, 1), people, {})
        add(f"parent {wages:,}, child of 16 on own savings, 300 last year, 0 now", "alone", law(2025, "single", wages, 0, 0, 1), {"a": {"age": 40, "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": 16, "employment_income": {"2024": 300, "2025": 0}}}, {})
        for share, claimed in ((0.01, 0), (0.49, 0), (0.5, 0), (0.51, 1)):
            add(f"{wages:,}, unrelated child of 12, share of support {share}", "alone", law(2025, "single", wages, 0, claimed, 0), {"a": {"age": 40, "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": 12, "is_related_to_head_or_spouse": False, "share_of_care_and_support_costs_paid_by_tax_filer": share}}, {})
        add(f"{wages:,}, child of 12 claimed elsewhere who didn't live there", "alone", law(2025, "single", wages), {"a": {"age": 40, "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "t": {"age": 12, "claimed_as_dependent_on_another_return": True, "eitc_child_lived_with_taxpayer_more_than_half_year": False}}, {})
        for n in ("alone", "head+dependent", "head+spouse+dependent"):
            add(f"couple {wages:,}, joint return entered, child of 16 whose pay ended", n, law(2025, "joint", wages, 1), {"a": {"age": 40, "employment_income": wages, "is_tax_unit_head": True, "is_tax_unit_dependent": False}, "b": {"age": 38, "is_tax_unit_spouse": True}, "t": {"age": 16, "employment_income": {"2024": 300, "2025": 0}}}, JOINT)
        add(f"parent {wages:,}, child of 12 without an entry", "head+dependent", law(2025, "head", wages, 1), {"a": {"age": 40, "employment_income": wages}, "t": {"age": 12}}, {})
    head = {"is_tax_unit_head": True, "is_tax_unit_dependent": False}
    ended = {"employment_income": {"2024": 300, "2025": 0}}
    for wages in (27000, 150000):
        add(f"joint {wages:,}, another adult of 19 without an entry, spouse of 17 without an entry whose pay ended", "alone", law(2025, "joint", wages, 0, 1, 0), {"a": {"age": 45, "employment_income": wages, **head}, "o": {"age": 19}, "t": {"age": 17, **ended}}, JOINT)
        for age in (16, 17):
            add(f"joint {wages:,}, dependent 19, child of {age} without an entry, pay ended", "alone", law(2025, "joint", wages, age < 17, 1 + (age >= 17), 1), {"a": {"age": 45, "employment_income": wages, **head}, "o": {"age": 19, "is_tax_unit_dependent": True}, "t": {"age": age, **ended}}, JOINT)
        for income in ("taxable_interest_income", "social_security_survivors"):
            add(f"{wages:,}, unrelated child of 12 who moved in during the year, 12,000 of {income}", "alone", law(2025, "single", wages), {"a": {"age": 40, "employment_income": wages, **head}, "t": {"age": 12, "is_related_to_head_or_spouse": False, "lived_with_tax_filer_all_year": False, income: 12000}}, {})
    for more in ({}, {"is_tax_unit_spouse": True}):  # 18,975 of tax, less 500 for the parent and three rebates of 1,400
        add(f"2021: joint 150,000, 21 and 17, dependent parent of 68, entries of the younger one: {more}", "alone", 14275, {"a": {"age": 21, "employment_income": 150000, **head}, "p": {"age": 68, "is_tax_unit_dependent": True}, "t": {"age": 17, **more}}, JOINT, year=2021)
    add("couple 100,000, children of 12 and 9, one entered", "alone", 3343, {"a": {"age": 40, "employment_income": 100000, "is_tax_unit_head": True}, "b": {"age": 39, "is_tax_unit_spouse": True}, "c": {"age": 12, "is_tax_unit_dependent": True}, "d": {"age": 9}}, {})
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
    print(len(H), collections.Counter(h["kind"] for h in H), "named", len(named()), "state", len(state_homes()))
    print("ordinary below 60,000:", sum(h["wages"] < 60000 for h in H if h["kind"] == "ordinary"), "ended", sum(h["ended"] for h in H if h["kind"] == "ordinary"), "joint entered", sum("filing_status" in h["unit"] for h in H if h["kind"] == "ordinary"))
    for args, right in {(2025, "joint", 27000, 1, 1, 1): -6028, (2025, "joint", 27000, 0, 2, 1): -4328, (2025, "joint", 40000, 1, 1, 1): -4505.11, (2025, "joint", 27000, 0, 1, 0): 0, (2025, "joint", 150000, 1, 1): 13198, (2025, "joint", 150000, 0, 1): 15398, (2025, "head", 150000, 1): 19238, (2025, "joint", 100000, 2): 3343,
                        (2025, "joint", 20000, 1): -6028, (2025, "head", 20000, 1, 1, 2): -8852, (2025, "head", 27000, 1): -5444.73, (2025, "single", 27000, 0, 0, 1): -2619.73, (2025, "single", 27000): 1125}.items():
        print(args, law(*args), right)
        assert abs(law(*args) - right) < 0.01
    for year, rows in EARNED.items():  # the IRS tables' last incomes with a credit
        print(year, [(round(o + m / b), round(j + m / b)) for _, m, o, j, b in rows], [round(m / a) for a, m, *_ in rows])
    print("hand amounts agree")
