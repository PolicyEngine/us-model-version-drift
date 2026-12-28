"""Made-up D.C. homes with children in care: who lives there, who is whose parent, what is entered, and the lawful subsidy. Nothing here reads the model.

The law is worked out child by child: every parent at home must work or study, unless a parent is 19 or younger; the family's income must be at most three times the poverty line; the two youngest children in care carry the copay.
"""

import random

R = random.Random(1358020261228)
LINE = {2025: (15_650, 5_500), 2026: (15_960, 5_680)}
FIRST = {155: 1.85, 175: 3.13, 195: 3.48, 215: 5.10, 225: 5.33, 255: 7.53, 275: 9.73, 295: 10.43}
SECOND = {155: 1.92, 175: 1.12, 195: 1.24, 215: 1.82, 225: 1.90, 255: 2.69, 275: 3.48, 295: 3.72}
RATIOS = (40, 60, 90, 120, 140, 155, 175, 195, 215, 225, 255, 275, 295, 330, 450)


def line(year, size):
    return LINE[year][0] + LINE[year][1] * (size - 1)


def rate(age):
    return 98.65 if age < 3 else 63.00 if age < 5 else 36.74


def person(age, wage=0, study=False, unit=0, role=None, home=0, parents=(), away=False, days=0, mate=None, ids=None, count=None):
    """parents: the names of the parents (step included) at home. away: another parent lives elsewhere. ids: the entries of the two parent IDs, by name or 'away'. count: the entered number of own children."""
    return dict(age=age, wage=wage, study=study, unit=unit, role=role, home=home, parents=list(parents), away=away, days=days, mate=mate, ids=ids, count=count)


def lawful(people, year):
    """The lawful subsidy of the home for the year, child by child."""
    total, families = 0.0, {}
    for name, c in people.items():
        if c["days"] and c["age"] < 13:
            families.setdefault(tuple(sorted(c["parents"])), []).append(name)
    for parents, kids in families.items():
        ps = [people[p] for p in parents]
        teen = any(p["age"] <= 19 for p in ps)
        active = all(p["wage"] > 0 or p["study"] for p in ps)
        own = [c for c in people.values() if c["age"] < 18 and set(c["parents"]) & set(parents)]
        ratio = sum(p["wage"] for p in ps) / line(year, len(ps) + len(own))
        if not teen and (not active or ratio > 3 + 1e-12):
            continue
        copays = [0.0] * len(kids)
        if not teen and ratio >= 1.51:
            step = min(FIRST, key=lambda k: abs(k / 100 - ratio))
            assert abs(step / 100 - ratio) < 0.051, ratio
            copays[:2] = [FIRST[step], SECOND[step]][: len(kids)]
        for name, copay in zip(sorted(kids, key=lambda k: people[k]["age"]), copays, strict=True):
            c = people[name]
            total += (rate(c["age"]) - copay) * c["days"] * 12
    return round(total, 2)


def home(kind, year, people, numbered=None, note="", unsure=False):
    numbered = any(p["ids"] for p in people.values()) if numbered is None else numbered
    return dict(kind=kind, year=year, people=people, numbered=numbered, note=note, unsure=unsure, law=lawful(people, year))


# Homes drawn at random, ordinary ones most often.
KINDS = {"lone parent": 38, "married couple": 24, "unmarried couple, two returns": 15, "grandmother, daughter and grandchild": 7, "two sisters": 4, "daughter of 17 to 19 whom the grandmother claims": 3,
         "partner claimed as a dependent": 3, "sister claimed, with a child": 2, "lodger of 18 or 19 beside a high income": 2, "two families in two units": 2}


def kid_ages(n):
    ages = []
    while len(ages) < n:
        a = R.choice((0, 1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12))
        if all(abs(a - b) > 0 for b in ages):
            ages.append(a)
    return sorted(ages)


def grown(kids):
    """An age that leaves at least 18 years to the oldest child."""
    return R.randint(max(21, max(kids) + 18), max(kids) + 34)


def wages(year, size, ratio):
    return round(line(year, size) * ratio / 100)


def entries(people):
    """Draws what is entered: parent IDs and the count of own children."""
    mode = R.choices(("none", "one", "both"), (60, 20, 20))[0]
    counts = R.choices(("nobody", "everybody", "one"), (50, 35, 15))[0]
    if mode != "none":
        away = R.random() < 0.5
        for p in people.values():
            if p["parents"] and p["age"] < 18:
                first = p["parents"][0]
                second = p["parents"][1] if len(p["parents"]) > 1 else "away" if p["away"] and away else None
                p["ids"] = (first, second if mode == "both" else None)
    own = {n: sum(n in c["parents"] for c in people.values()) for n in people}
    if counts == "everybody":
        for n, p in people.items():
            if p["age"] >= 16:
                p["count"] = own[n]
    elif counts == "one":
        n = R.choice([n for n in people if own[n]])
        people[n]["count"] = own[n]


def draw(kind, year):
    days = R.choice((8, 10, 15, 20))
    n = R.choices((1, 2, 3), (55, 34, 11))[0]
    ages = kid_ages(n)
    if kind == "lone parent":
        ratio, idle = R.choice(RATIOS), R.random() < 0.12
        p = {"mother": person(grown(ages), 0 if idle else wages(year, n + 1, ratio), idle and R.random() < 0.4, 0, "HEAD")}
        kids = {f"child{i}": person(a, unit=0, role="DEPENDENT", parents=["mother"], away=True, days=days) for i, a in enumerate(ages)}
    elif kind in ("married couple", "unmarried couple, two returns", "partner claimed as a dependent"):
        married, claimed = kind == "married couple", kind.startswith("partner")
        idle = claimed or R.random() < 0.3
        share = "all" if married or n == 1 else R.choices(("all", "youngest", "oldest"), (72, 24, 4))[0]
        ratio = R.choice(RATIOS) if share == "all" else R.choice((40, 60, 80))
        full = wages(year, n + 2 if share == "all" else 3, ratio)
        study = idle and R.random() < 0.2
        a, b = grown(ages), grown(ages)
        p = {"mother": person(a, full if idle else full - full // 3, False, 0, "HEAD", mate="father" if married else None),
             "father": person(b, 0 if idle else full // 3, study, 0 if married or claimed else 1, "SPOUSE" if married else "DEPENDENT" if claimed else "HEAD", mate="mother" if married else None)}
        his = {"all": range(n), "youngest": [0], "oldest": [n - 1]}[share]
        kids = {f"child{i}": person(x, unit=0, role="DEPENDENT", parents=["mother", "father"] if i in his else ["mother"], away=i not in his, days=days) for i, x in enumerate(ages)}
    elif kind == "grandmother, daughter and grandchild":
        ages = ages[:1] if n > 2 else ages
        mother = R.randint(max(20, max(ages) + 18), max(ages) + 24)
        idle, claimed = R.random() < 0.35, R.random() < 0.5
        p = {"grandmother": person(min(61, mother + R.randint(19, 28)), R.choice((0, 9_000, 14_000)) if not claimed else 14_000, False, 0, "HEAD"),
             "mother": person(mother, 0 if idle else 9_000, idle and R.random() < 0.2, 0 if claimed else 1, "DEPENDENT" if claimed else "HEAD", parents=["grandmother"])}
        kids = {f"child{i}": person(x, unit=0 if claimed else 1, role="DEPENDENT", parents=["mother"], away=True, days=days) for i, x in enumerate(ages)}
    elif kind == "daughter of 17 to 19 whom the grandmother claims":
        p = {"grandmother": person(R.randint(38, 55), R.choice((14_000, 30_000, 60_000, 150_000)), False, 0, "HEAD"), "mother": person(R.randint(17, 19), R.choice((0, 0, 4_000)), False, 0, "DEPENDENT", parents=["grandmother"])}
        kids = {"child0": person(R.choice((0, 1)), unit=0, role="DEPENDENT", parents=["mother"], away=True, days=days)}
    elif kind in ("two sisters", "sister claimed, with a child"):
        claimed = kind.startswith("sister claimed")
        ages = ages[:2]
        p = {"mother": person(grown(ages), 11_000, False, 0, "HEAD")}
        kids = {f"child{i}": person(x, unit=0, role="DEPENDENT", parents=["mother"], away=True, days=days) for i, x in enumerate(ages)}
        cousin = R.choice((0, 2, 4, 5, 7, 9, 11, 14))
        idle = claimed or R.random() < 0.6
        p["sister"] = person(cousin + R.randint(18, 30), 0 if idle else 11_000, False, 0 if claimed else 1, "DEPENDENT" if claimed else "HEAD")
        if claimed or R.random() < 0.6:
            kids["cousin"] = person(cousin, unit=0 if claimed else 1, role="DEPENDENT", parents=["sister"], away=True, days=days if cousin < 13 and R.random() < 0.6 else 0)
    elif kind == "lodger of 18 or 19 beside a high income":
        p = {"mother": person(grown(ages), 130_000, False, 0, "HEAD"), "lodger": person(R.choice((18, 19)), 0, False, 1, "HEAD")}
        kids = {f"child{i}": person(a, unit=0, role="DEPENDENT", parents=["mother"], away=True, days=days) for i, a in enumerate(ages[:1])}
    else:
        ages = ages[:2]
        p = {"mother": person(grown(ages), 14_000, False, 0, "HEAD"), "tenant": person(R.randint(25, 45), R.choice((0, 14_000)), False, 1, "HEAD", home=1)}
        kids = {f"child{i}": person(a, unit=0, role="DEPENDENT", parents=["mother"], away=True, days=days) for i, a in enumerate(ages)}
        kids["other"] = person(R.choice((1, 4, 7)), unit=1, role="DEPENDENT", home=1, parents=["tenant"], away=True, days=days)
    people = {**p, **kids}
    entries(people)
    return home(kind, year, people)


# The repaired kinds and their neighbors, in the shares of the Census count (thousands of homes a year). The count is always entered and the children name the working parent only.
REPAIRED = {"partner who is a parent of some of the children": 32, "adult claimed, with a child of their own in care": 4, "adult whose own child is 10 to 14 years younger": 25, "adult whose own child is 15 or more years younger, outside care": 25, "grandmother of the children": 14, "lodger of 18 or 19, the other parent named elsewhere": 8}


def draw_repaired(kind, year):
    days = R.choice((8, 10, 15, 20))
    ages = kid_ages(R.choices((1, 2, 3), (45, 38, 17))[0])
    if kind.startswith("partner"):
        ages = kid_ages(R.choices((2, 3), (70, 30))[0])
    M = ("mother", None)
    children = lambda his=(), ids=M: {f"child{i}": person(a, role="DEPENDENT", parents=["mother", "father"] if i in his else ["mother"], away=i not in his, days=days, ids=ids) for i, a in enumerate(ages)}  # noqa: E731
    mother = person(grown(ages), R.choice((9_000, 14_000, 18_000, 22_000)), role="HEAD")
    if kind.startswith("partner"):
        his = [0] if R.random() < 0.6 else [len(ages) - 1]
        if len(ages) == 3 and R.random() < 0.5:
            his = [0, 1] if his == [0] else [1, 2]
        claimed = R.random() < 0.1
        people = {"mother": mother, "father": person(grown(ages), 0 if R.random() < 0.8 else 5_000, unit=0 if claimed else 1, role="DEPENDENT" if claimed else "HEAD", count=len(his)), **children(his)}
    elif kind.startswith("adult claimed"):
        ages = ages[:2]
        cousin = R.choice((0, 1, 3, 5, 8, 10))
        people = {"mother": mother, "sister": person(cousin + R.randint(18, 30), role="DEPENDENT", count=1), **children(), "cousin": person(cousin, role="DEPENDENT", parents=["sister"], away=True, days=days)}
    elif kind.startswith("adult whose"):
        gap = R.randint(10, 14) if "10 to 14" in kind else R.randint(15, 30)
        child = R.randint(13, 17) if "10 to 14" in kind else R.randint(3, 17)
        people = {"mother": mother, "friend": person(child + gap, unit=1, role="HEAD", count=1), **children(), "own": person(child, unit=1, role="DEPENDENT", parents=["friend"])}
        people = people | ({"friend": people["friend"] | {"age": max(18, child + gap)}})
    elif kind.startswith("grandmother"):
        mother["parents"] = ["grandmother"]
        people = {"mother": mother, "grandmother": person(min(61, mother["age"] + R.randint(16, 30)), unit=1, role="HEAD", count=1), **children()}
    else:
        ages = ages[:1]
        people = {"mother": mother | {"wage": 130_000}, "lodger": person(R.choice((18, 19)), unit=1, role="HEAD"), **children((), ("mother", "away"))}
    return home("repaired: " + kind, year, people, numbered=True)


def named():
    """The homes that the repairs are about, their neighbors and the limits. Amounts by law come from the same rule."""
    out = []
    P = person
    for year in (2026, 2025):
        add = lambda kind, people, **k: out.append(home("named: " + kind, year, people, **k))  # noqa: B023, E731
        mother = lambda wage=18_000, **k: P(34, wage, role="HEAD", **k)  # noqa: E731

        def kids(father, ids, ages=(1, 8), away=True, days=10):
            return {f"child{i}": P(a, role="DEPENDENT", parents=["mother", "father"] if i in father else ["mother"], away=away and i not in father, days=days, ids=ids) for i, a in enumerate(ages)}

        M = ("mother", None)
        man = lambda count, **k: P(k.pop("age", 34), role=k.pop("role", "HEAD"), unit=k.pop("unit", 1), count=count, **k)  # noqa: E731
        for ages in ((1, 8), (3, 8), (1, 2), (6, 9)):
            add(f"father with count 1, two children {ages}, his the younger", {"mother": mother(), "father": man(1), **kids({0}, M, ages)}, unsure=True)
            add(f"father with count 1, two children {ages}, his the older", {"mother": mother(), "father": man(1), **kids({1}, M, ages)}, unsure=True)
        add("father with count 1, three children (1, 4, 8), his the youngest", {"mother": mother(), "father": man(1), **kids({0}, M, (1, 4, 8))}, unsure=True)
        add("father with count 2, three children (1, 4, 8), his the two youngest", {"mother": mother(), "father": man(2), **kids({0, 1}, M, (1, 4, 8))}, unsure=True)
        add("father with count 1, one child", {"mother": mother(), "father": man(1), **kids({0}, M, (1,))})
        add("father with count 2, both his", {"mother": mother(), "father": man(2), **kids({0, 1}, M)})
        add("father with count 1 who works", {"mother": mother(9_000), "father": man(1, wage=9_000), **kids({0}, M)})
        add("father with count 1 who studies", {"mother": mother(), "father": man(1, study=True), **kids({0}, M)})
        add("father without a count", {"mother": mother(), "father": man(None), **kids({0}, M)}, unsure=True)
        add("father with count 1, claimed by the mother, no IDs", {"mother": mother(), "father": man(1, unit=0, role="DEPENDENT"), **kids({0}, None)}, unsure=True)
        add("father with count 1 named by his child", {"mother": mother(), "father": man(1), "child0": P(1, role="DEPENDENT", parents=["mother", "father"], days=10, ids=("mother", "father")), "child1": P(8, role="DEPENDENT", parents=["mother"], away=True, days=10, ids=M)})
        add("father with count 1, his child of 8 outside care", {"mother": mother(), "father": man(1), "child0": P(1, role="DEPENDENT", parents=["mother"], days=10, ids=M), "child1": P(8, role="DEPENDENT", parents=["mother", "father"], ids=M)}, unsure=True)
        for claimed in (True, False):
            for own in ("sister", None):
                add(f"sister with a child of 5 in care, {'claimed' if claimed else 'own return'}, the child names {own or 'nobody'}", {"mother": mother(), "sister": P(29, role="DEPENDENT" if claimed else "HEAD", unit=0 if claimed else 1, count=1),
                    "toddler": P(1, role="DEPENDENT", parents=["mother"], days=10, ids=M), "cousin": P(5, role="DEPENDENT", unit=0 if claimed else 1, parents=["sister"], days=10, ids=(own, None))}, unsure=claimed and not own)
        add("sister with a child of 1 in care beside a child of 8, claimed, no IDs", {"mother": mother(), "sister": P(29, role="DEPENDENT", count=1), "child0": P(8, role="DEPENDENT", parents=["mother"], days=10), "cousin": P(1, role="DEPENDENT", parents=["sister"], days=10)}, unsure=True)
        add("friend with a child of 5 outside care beside two children", {"mother": mother(), "friend": man(1, age=29), **kids(set(), M), "own": P(5, role="DEPENDENT", unit=1, parents=["friend"])}, numbered=True)
        add("friend whose child is 14 years younger, two children (1, 2)", {"mother": mother(), "friend": man(1, age=29), **kids(set(), M, (1, 2)), "own": P(15, role="DEPENDENT", unit=1, parents=["friend"])}, unsure=True)
        add("friend whose child is 15 years younger, two children (1, 2)", {"mother": mother(), "friend": man(1, age=30), **kids(set(), M, (1, 2)), "own": P(15, role="DEPENDENT", unit=1, parents=["friend"])})
        add("friend whose child is 16 years younger, two children (1, 2)", {"mother": mother(), "friend": man(1, age=31), **kids(set(), M, (1, 2)), "own": P(15, role="DEPENDENT", unit=1, parents=["friend"])})
        for gap in (9, 10, 11):
            add(f"friend whose child of 16 is {gap} years younger, two children (1, 2)", {"mother": mother(), "friend": man(1, age=16 + gap), **kids(set(), M, (1, 2)), "own": P(16, role="DEPENDENT", unit=1, parents=["friend"])}, unsure=gap < 10)
            add(f"father with count 1 who is {gap} years older than the mother", {"mother": mother(), "father": man(1, age=34 + gap), **kids({0}, M)}, unsure=True)
        add("grandmother of 55 with count 1, the daughter's two children", {"mother": P(30, 18_000, role="HEAD", parents=["grandmother"]), "grandmother": man(1, age=55), **kids(set(), M)})
        add("brother with count 1 beside a tenant's child in care in another unit", {"mother": mother(), "brother": man(1, age=30), "toddler": P(1, role="DEPENDENT", parents=["mother"], days=10, ids=M), "tenant": P(28, 14_000, role="HEAD", unit=2, home=1), "other": P(4, role="DEPENDENT", unit=2, home=1, parents=["tenant", "brother"], days=10, ids=("tenant", None))}, unsure=True)
        add("father with count 1, a child of the mother names both of its parents at home", {"mother": mother(9_000), "ex": P(36, 9_000, role="HEAD", unit=2), "father": man(1), "child0": P(1, role="DEPENDENT", parents=["mother", "father"], days=10, ids=M), "child1": P(8, role="DEPENDENT", parents=["mother", "ex"], days=10, ids=("mother", "ex"))})
        for age, second in ((19, "away"), (18, "away"), (19, None), (20, "away")):
            add(f"lodger of {age} beside $130,000, second parent ID {second or 'blank'}", {"mother": mother(130_000), "lodger": man(None, age=age), "child0": P(1, role="DEPENDENT", parents=["mother"], away=True, days=10, ids=("mother", second))}, unsure=second is None)
        add("father of 19 beside $130,000, second parent ID blank", {"mother": mother(130_000), "father": man(None, age=19), **kids({0}, M, (1,))}, unsure=True)
        add("father of 19 beside $130,000, both IDs", {"mother": mother(130_000), "father": man(None, age=19), **kids({0}, ("mother", "father"), (1,))})
        add("lodger of 19, first parent elsewhere and second at home", {"mother": mother(130_000), "lodger": man(None, age=19), "child0": P(1, role="DEPENDENT", parents=["mother"], away=True, days=10, ids=("away", "mother"))})
        add("lodger of 19, the same ID twice", {"mother": mother(130_000), "lodger": man(None, age=19), "child0": P(1, role="DEPENDENT", parents=["mother"], away=True, days=10, ids=("mother", "mother"))}, unsure=True)
        add("stepfather with count 1 and his own return, the father's ID names somebody elsewhere", {"mother": mother(), "stepfather": man(1), "child0": P(1, role="DEPENDENT", parents=["mother", "stepfather"], away=True, days=10, ids=("mother", "away"))})
        for days in (0, 1):
            add(f"father with count 1, two children, {days} days of care", {"mother": mother(), "father": man(1), **kids({0}, M, days=days)}, unsure=True)
        for ratio, cent in ((3, 0), (3, -1), (3, 1)):
            wage = line(year, 3) * ratio + cent
            add(f"parent of 30 at three times the poverty line {cent:+d} dollar", {"mother": P(30, wage, role="HEAD"), "child0": P(1, role="DEPENDENT", parents=["mother"], days=10), "child1": P(8, role="DEPENDENT", parents=["mother"], days=10)})
    return out


def all_homes(n=1200, m=600):
    homes = [draw(R.choices(list(KINDS), KINDS.values())[0], (2025, 2026)[i % 2]) for i in range(n)]
    homes += [draw_repaired(R.choices(list(REPAIRED), REPAIRED.values())[0], (2025, 2026)[i % 2]) for i in range(m)] + named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


def neighbours(year):
    """Two other households: one with IDs and counts, one without."""
    P = person
    return [home("neighbour", year, {"mother": P(31, 16_000, role="HEAD", count=1), "father": P(33, 0, role="HEAD", unit=1, count=1), "child0": P(2, role="DEPENDENT", parents=["mother", "father"], days=10, ids=("mother", "father"))}),
            home("neighbour", year, {"mother": P(19, 0, role="HEAD"), "child0": P(1, role="DEPENDENT", parents=["mother"], days=10)})]


if __name__ == "__main__":
    import collections

    homes = all_homes()
    print(collections.Counter(h["kind"] for h in homes if not h["kind"].startswith("named")))
    for h in homes:
        if h["kind"].startswith("named") and h["year"] == 2026:
            print(h["id"], h["kind"], h["law"], "*" if h["unsure"] else "")
