"""The homes of the count: the 1,000 random and 69 chosen homes of the first count, unchanged, and behind them the homes of the new repairs.
Kind "random" = the first 1,000. Kind "drawn" = random homes of the repairs (a: the bill entered again for the paying parent; b: a business loss; c: nobody says who raises the child). Everything else has a name and an amount worked out by hand ("want" = what the new commit should give).
The facts come first, then the entries; the lawful amount comes from nc_rule.py."""
import random

import nc_homes
import nc_rule

R = random.Random(28121069)
WAKE, B = "WAKE_COUNTY_NC", "pre_subsidy_childcare_expenses"
COUNTIES = (WAKE, WAKE, "DURHAM_COUNTY_NC", "ROBESON_COUNTY_NC")


def make(kind, group, note, year, adults, kids, bill="unit", county=WAKE, tax=None, unsure=False, want=None, away=False, ids=False, spm=None):
    """tax: groups of names, one per return; without it everybody is on one return. Adults on one return are a couple unless one is entered as a dependent."""
    h = nc_homes.home(kind, year, adults, kids, bill, county, 1, ids, note, unsure, spm, want)
    for n in range(len(kids)):
        if away:
            h["people"][f"kid{n}"].update(person_id=50 + n, parent_1_id=99)
    if away:
        for n in range(len(adults)):
            h["people"][f"adult{n}"].setdefault("person_id", n + 1)
    h.update(tax=tax, group=group)
    return h


def pay(low=800, high=4600):
    return 12 * R.randrange(low, high, 50)


def children(low=0, high=12, most=3):
    n = R.choices((1, 2, 3), (55, 33, 12))[0]
    kids = [dict(age=a, cost=nc_homes.R.random() and cost(a)) for a in sorted((R.randrange(low, high + 1) for _ in range(min(n, most))))]
    if R.random() < 0.2:
        kids.append(dict(age=R.randrange(13, 18), cost=0))
    if not any(k["cost"] for k in kids):
        kids[0]["cost"] = 400
    return kids


def cost(age):
    if age < 6:
        return R.randrange(500, 1801, 50)
    return 0 if age > 12 or R.random() < 0.3 else R.randrange(100, 701, 25)


def drawn(year):
    out = []
    grown = lambda **k: dict(age=R.randrange(22, 48), **k)  # noqa: E731
    add = lambda group, note, adults, kids, **k: out.append(make("drawn", group, note, year, adults, kids, county=R.choice(COUNTIES), **k))  # noqa: E731
    # a. A working home whose bill stands on the family and again on the parent who pays it.
    for _ in range(35):
        kids, couple = children(), R.random() < 0.4
        total = round(12 * sum(k["cost"] for k in kids), 2)
        way = "part" if R.random() < 0.15 and kids[0]["cost"] else "unit"
        if way == "part":
            kids[0]["own"] = True
        adults = [grown(wages=pay(600, 3000), extra={B: total}), *([grown(wages=pay(400, 2600))] if couple else [])]
        add("a", "the family's bill also on the parent who pays, " + ("couple" if couple else "one parent"), adults, kids, bill=way)
    # b. A business loss. The business has receipts in most homes; without receipts there is no work (chapter 7 V.B.1).
    for _ in range(40):
        loss = -R.randrange(200, 30_001, 100)
        receipts = 0 if R.random() < 0.12 else R.randrange(500, 6001, 100)
        owner = grown(business=loss, receipts=receipts)
        told = R.random() < 0.1
        if told:
            owner["extra"] = {"nc_scca_self_employment_gross_receipts": {f"{year}-{m:02d}": receipts for m in range(1, 13)}}
        draw = R.random()
        if draw < 0.5:
            add("b", "business loss, one parent", [owner], children(), unsure=not told)
        elif draw < 0.7:
            add("b", "business loss beside a parent with wages", [owner, grown(wages=pay(1200, 3600))], children(), unsure=not told)
        elif draw < 0.85:
            add("b", "business loss beside an idle, able parent", [owner, grown()], children(), unsure=not told)
        else:
            owner["wages"] = pay(600, 2400)
            add("b", "business loss beside wages of one's own", [owner], children(), unsure=not told)
    # c. One return: an older filer, an adult whom the filer claims, and young children. No ids in most homes.
    for _ in range(45):
        child = R.randrange(0, 8)
        gap = R.choices((16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26), (4, 6, 9, 11, 12, 12, 11, 10, 9, 8, 8))[0]
        mother = max(child + gap, 18)
        older = mother + R.randrange(19, 36)
        works, idle = R.random() < 0.75, R.random() < 0.6
        claimed = dict(age=mother, extra={"is_tax_unit_dependent": True}, **(dict(wages=pay(300, 2400)) if works else {}))
        filer = dict(age=older, role="guest", **({"willing": R.random() < 0.3} if idle else dict(wages=pay(1000, 3200))))
        kids = [dict(age=child, cost=cost(child))]
        named = R.random() < 0.15
        h = make("drawn", "c", ("idle" if idle else "working") + " grandparent claims a " + ("working" if works else "idle") + " parent and the child" + (", parent id" if named else ""), year, [filer, claimed], kids, county=R.choice(COUNTIES), unsure=not named)
        if named:
            h["people"]["adult0"]["person_id"], h["people"]["adult1"]["person_id"], h["people"]["kid0"]["person_id"] = 1, 2, 3
            h["people"]["kid0"]["parent_1_id"] = 2
        out.append(h)
    for _ in range(12):  # the grandparent has the child, and the claimed adult is an aunt or uncle
        child, adult = R.randrange(0, 10), R.randrange(18, 28)
        idle = R.random() < 0.6
        older = dict(age=adult + R.randrange(20, 34), role="custodian", **(dict(unable=R.random() < 0.3) if idle else dict(wages=pay(1000, 3200))))
        add("c", ("idle" if idle else "working") + " grandparent has the child, claims a working aunt or uncle", [older, dict(age=adult, wages=pay(300, 2400), role="guest", extra={"is_tax_unit_dependent": True})], [dict(age=child, cost=cost(child) or 300)], unsure=True)
    for _ in range(30):  # a parent, a grown child who works, and young brothers and sisters
        grown_child = R.randrange(18, 24)
        gap = R.choices((*range(6, 18), 18, 19, 20), (*[8] * 12, 2, 1, 1))[0]
        child = max(0, min(grown_child - gap, 12))
        idle = R.random() < 0.6
        parent = dict(age=grown_child + R.randrange(19, 30), **({} if idle else dict(wages=pay(1000, 3200))))
        add("c", ("idle" if idle else "working") + " parent, a grown child who works, a young child", [parent, dict(age=grown_child, wages=pay(200, 2000), role="guest", extra={"is_tax_unit_dependent": True})], [dict(age=child, cost=cost(child) or 300)])
    # c. A child whom nobody at home claims.
    for _ in range(38):
        one, works = R.random() < 0.65, R.random() < 0.75
        kids = children(0, 12, 2)
        carers = [dict(age=R.randrange(24, 66), role="custodian", **(dict(wages=pay()) if works else dict(unable=R.random() < 0.2)))]
        if not one:
            carers.append(dict(age=carers[0]["age"], role="custodian", **(dict(wages=pay(800, 3000)) if R.random() < 0.6 else {})))
        away = R.random() < 0.2
        h = make("drawn", "c", ("one relative, " if one else "two relatives, ") + ("at work" if all("wages" in a for a in carers) else "one at work" if any("wages" in a for a in carers) else "none at work") + ", nobody claims the child", year, carers, kids, county=R.choice(COUNTIES), unsure=not one or not works, away=away,
                 tax=[[f"adult{i}" for i in range(len(carers))], *[[f"kid{i}"] for i in range(len(kids))]])
        out.append(h)
    return out


def named():
    out = []
    A = lambda wages=0, age=30, **k: dict(age=age, wages=wages, **k)  # noqa: E731
    K = lambda age, cost, **k: dict(age=age, cost=cost, **k)  # noqa: E731
    DEP = {"is_tax_unit_dependent": True}
    receipts = lambda v: {"nc_scca_self_employment_gross_receipts": {f"2026-{m:02d}": v for m in range(1, 13)}}  # noqa: E731

    def add(group, note, adults, kids, want, **k):
        out.append(make("named", group, note, 2026, adults, kids, want=want, **k))

    P = lambda **x: A(30_000, extra=x)  # noqa: E731
    add("a", "family bill, and the same $12,000 on the parent who pays", [P(**{B: 12_000})], [K(3, 1000)], 9_000)
    add("a", "the same, and 0 entered for the child", [P(**{B: 12_000})], [K(3, 1000, extra={B: 0})], 9_000)
    add("a", "the same, children 3 and 7, own bill of $6,000 for the child of 3", [P(**{B: 12_000})], [K(3, 500, own=True), K(7, 500)], 8_460, bill="part")
    add("a", "the same, children 3 and 15", [P(**{B: 12_000})], [K(3, 1000), K(15, 0)], 9_000)
    add("a", "one cent on the parent who pays", [P(**{B: 0.01})], [K(3, 1000)], 9_000)
    add("a", "0 on the parent who pays", [P(**{B: 0})], [K(3, 1000)], 9_000)
    add("a", "$12,000 on a paying parent of 18", [A(10_000, age=18, extra={B: 12_000})], [K(1, 1000)], 11_004)
    add("a", "$12,000 on a paying parent of 17: counts as a child's bill", [A(10_000, age=17, extra={B: 12_000})], [K(1, 1000)], 0, unsure=True)
    for v, want in ((-5_000, 12_000), (-0.01, 12_000), (0, 0), (0.01, 12_000)):
        add("b", f"self-employment income of ${v:,}, receipts of $1,000 a month not entered", [dict(age=30, business=v, **(dict(receipts=1000) if v else {}))], [K(3, 1000)], want)
    add("b", "loss of $5,000, no receipts, nothing entered", [dict(age=30, business=-5_000, receipts=0)], [K(3, 1000)], 12_000, unsure=True)
    for v, want in ((0, 0), (0.01, 12_000), (500, 12_000)):
        add("b", f"loss of $5,000, receipts of ${v} a month entered", [dict(age=30, business=-5_000, receipts=v, extra=receipts(v))], [K(3, 1000)], want)
    add("b", "loss of $5,000 beside an idle, able parent", [dict(age=30, business=-5_000, receipts=1000), A()], [K(3, 1000)], 0)
    add("b", "loss of $5,000 beside a parent with $30,000", [dict(age=30, business=-5_000, receipts=1000), A(30_000)], [K(3, 1000)], 9_504)
    G = lambda **k: dict(age=55, role="guest", **k)  # noqa: E731
    M = lambda age=22, wages=20_000, **x: dict(age=age, wages=wages, extra={**DEP, **x})  # noqa: E731
    add("c", "grandmother of 55, idle, not able or not willing, claims mother of 22 with $20,000 and child of 2", [G(), M()], [K(2, 1000)], 9_996)
    add("c", "the same, the grandmother can and will look after the child", [G(willing=True), M()], [K(2, 1000)], 9_996, unsure=True)
    add("c", "the same, the mother doesn't work", [G(), M(wages=0)], [K(2, 1000)], 0)
    for gap, want in ((17, 0), (18, 9_996), (19, 9_996)):
        add("c", f"the same, the mother was {gap} at the birth", [G(), M(age=gap + 2)], [K(2, 1000)], want, unsure=gap < 18)
    add("c", "the same, 17 at the birth, own child entered for the mother", [G(), M(age=19, own_children_in_household=1)], [K(2, 1000)], 9_996)
    add("c", "the same, the grandmother works with $20,000", [G(wages=20_000), M()], [K(2, 1000)], 8_004)
    add("c", "grandmother has the child, aunt of 22 at work, both claimed by her", [dict(age=55, role="custodian"), dict(M(), role="guest")], [K(2, 1000)], 9_996, unsure=True)
    add("c", "the same, the grandmother entered as responsible", [dict(age=55, role="custodian", extra={"nc_scca_is_responsible_adult": True}), dict(M(), role="guest")], [K(2, 1000)], 0)
    add("c", "mother of 42 idle, son of 19 with $8,000, child of 8", [A(age=42), dict(M(age=19, wages=8_000), role="guest")], [K(8, 400)], 0)
    alone = dict(tax=[["adult0"], ["kid0"]])
    add("c", "aunt with $30,000, nobody claims the child", [A(30_000, role="custodian")], [K(3, 1000)], 9_000, **alone)
    add("c", "aunt without work, nobody claims the child", [A(role="custodian")], [K(3, 1000)], 0, **alone)
    for age, want in ((17, 0), (18, 9_000)):
        add("c", f"brother of {age} with $30,000 alone with a child of 3 whom nobody claims", [A(30_000, age=age, role="custodian")], [K(3, 1000)], want, unsure=age < 18, **alone)
    add("c", "aunt with $30,000 and idle uncle, nobody claims the child", [A(30_000, role="custodian"), A(role="custodian")], [K(3, 1000)], 0, tax=[["adult0", "adult1"], ["kid0"]])
    add("c", "aunt with $30,000, and an idle, able grandmother on her own return, nobody claims the child", [A(30_000, role="custodian"), A(age=60, role="guest")], [K(3, 1000)], 9_000, tax=[["adult0"], ["adult1"], ["kid0"]])
    add("c", "aunt with $15,000 of Social Security disability benefits, unable, nobody claims the child", [A(age=60, role="custodian", other=15_000, source="social_security_disability", unable=True)], [K(3, 1000)], 10_500, unsure=True, **alone)
    add("c", "grandmother of 67 without income, unable, nobody claims the child", [A(age=67, role="custodian", unable=True)], [K(3, 1000)], 0, unsure=True, **alone)
    add("c", "the same, the county's finding entered", [A(age=67, role="custodian", unable=True, extra={"nc_scca_adult_incapacity": True})], [K(3, 1000)], 12_000, **alone)
    add("c", "mother idle, claims the child; father with $30,000 on his own return, no ids", [A(), A(30_000)], [K(3, 1000)], 0, tax=[["adult0", "kid0"], ["adult1"]])
    return out


def neighbours(year):
    A = lambda wages=0, **k: dict(age=33, wages=wages, **k)  # noqa: E731
    K = lambda age, cost, **k: dict(age=age, cost=cost, **k)  # noqa: E731
    new = lambda note, adults, kids, **k: make(note, "x", note, year, adults, kids, **k)  # noqa: E731
    return [
        *nc_homes.neighbours(year),
        new("bill on the paying parent", [A(24_000, extra={B: 9_600})], [K(4, 800)]),
        new("three generations", [dict(age=60, role="guest"), dict(age=25, wages=15_000, extra={"is_tax_unit_dependent": True})], [K(3, 900)]),
        new("aunt entered as responsible, a loss", [dict(age=40, role="custodian", business=-3_000, receipts=900, extra={"nc_scca_is_responsible_adult": True})], [K(3, 900)], tax=[["adult0"], ["kid0"]]),
    ]


def all_homes():
    R.seed(28121069)
    first = nc_homes.all_homes()
    differ = []
    for h in first:
        law = nc_rule.year(h)
        if abs(law - h["law"]) > 0.005:
            differ.append((h["law"], law, h["kind"], h["note"]))
        h.update(law=law, tax=None, group="first")
    all_homes.differ = differ
    homes = [*first, *(x for y in (2026, 2025) for x in drawn(y)), *named()]
    for i, h in enumerate(homes):
        h["id"] = i
        if h["group"] != "first":
            h["law"] = nc_rule.year(h)
    return homes


if __name__ == "__main__":
    import collections

    homes = all_homes()
    print(collections.Counter(h["kind"] if h["kind"] in ("random", "drawn", "named") else "chosen" for h in homes), "| two rules differ on the first homes:", len(all_homes.differ), all_homes.differ[:10])
    for (group, note), n in sorted(collections.Counter((h["group"], h["note"]) for h in homes if h["kind"] == "drawn").items()):
        print(group, n, note)
    for h in homes:
        if h["kind"] == "named":
            print(h["id"], h["law"], h["want"], h["note"], "| can't tell" if h["unsure"] else "")
