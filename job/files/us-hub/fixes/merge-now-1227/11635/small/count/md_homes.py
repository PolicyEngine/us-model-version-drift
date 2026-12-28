"""Made-up Maryland families for #11635 and their lawful cash aid, worked out from the regulation and the manual without the model. Money in cents."""
import random
from fractions import Fraction

GRANT = {2025: [0, 339, 596, 753, 902, 1046, 1149, 1292], 2026: [0, 348, 612, 773, 926, 1074, 1180, 1327]}
WHOLE = lambda cents: cents // 100 * 100  # noqa: E731


def person(age, **more):
    return {"age": age, "undocumented": False, "ssi": False, "wage": 0, "business": 0, "pension": 0, "received": 0, "paid": 0, "pregnant": False, "student": False, "hours": 0, "incapable": False, "adult_care": 0, **more}


def home(kind, year, people, enrolled=True, care=0, label="", unclear=""):
    return {"kind": kind, "year": year, "people": people, "enrolled": enrolled, "care": care, "label": label, "unclear": unclear}


def amount(h, law=True):
    """The year's cash aid. law=True drops the cents of a pension (manual 903.3); law=False keeps them, as main and both commits do."""
    P = h["people"].values()
    income = WHOLE if law else (lambda cents: cents)
    unit = [p for p in P if not p["undocumented"] and not p["ssi"]]
    n = len(unit)
    if not n:
        return 0
    child = lambda p: p["age"] < 18 or (p["age"] == 18 and p["student"])  # noqa: E731
    if not (any(child(p) and not p["undocumented"] for p in P) or any(p["pregnant"] for p in P)):  # manual 302.2
        return 0
    grant = GRANT[h["year"]][n] * 100
    per_child = 20000 if max(p["hours"] for p in P) >= 100 else 10000
    cared = sum(p["age"] < 18 for p in unit) + sum(p["incapable"] and p["age"] >= 18 for p in P)
    care = min(h["care"] + sum(p["adult_care"] for p in P), per_child * cared)

    def countable(off_wages):
        earner = lambda p: not p["ssi"] and p["age"] >= 18  # noqa: E731
        after = [(p, (p["wage"] * 4 * (1 - off_wages) + p["business"] * 4 * Fraction(1, 2)) if earner(p) else Fraction(0)) for p in P]
        total = sum(a for _, a in after)
        left = max(total - care, 0) / total if total else 0
        inside, shared = Fraction(0), Fraction(0)
        for p, a in after:
            if p["ssi"]:  # older error, the same on main: support received for a child in the unit doesn't count when a parent on SSI holds the entry
                if law and p["age"] >= 18 and any(child(k) for k in unit):
                    inside += income(p["received"])
                continue
            if not p["undocumented"]:
                inside += a * left + income(p["pension"]) + income(p["received"])
            elif p["age"] >= 18 or p.get("parent"):  # the support belongs to the children
                inside += income(p["received"])
                shared += max(a * left + income(p["pension"]) - WHOLE(p["paid"]), 0)
            else:
                shared += max(a * left + income(p["pension"]) + income(p["received"]) - WHOLE(p["paid"]), 0)
        paid = sum(WHOLE(p["paid"]) for p in unit)
        return max(inside + shared * n / (n + 1) - paid, 0)

    if countable(Fraction(2, 5) if h["enrolled"] else Fraction(1, 5)) >= grant:  # manual 903.3 B and 904.3
        return 0
    month = grant - WHOLE(int(countable(Fraction(2, 5))))
    return 12 * month // 100 if month >= 1000 else 0


def drawn(rng, year):
    """One ordinary family by the shares in the household note; each entry is drawn by itself."""
    adults = [person(35)] + ([person(33)] if rng.random() < 0.45 else [])
    kids = [person(rng.randint(0, 17)) for _ in range(rng.choice([1, 1, 2, 2, 2, 3, 3, 4]))]
    r, unclear = rng.random(), ""
    if r < 0.15:
        rng.choice(adults)["undocumented"] = True
    elif r < 0.20:
        adults = [person(35, undocumented=True), person(33, undocumented=True)]
    if len(kids) > 1 and rng.random() < 0.03:
        kids[0]["undocumented"] = True
    elif rng.random() < 0.01:
        for k in kids:
            k["undocumented"] = True
    if rng.random() < 0.06:
        a = rng.choice(adults)
        a["ssi"] = not a["undocumented"]
    if rng.random() < 0.06:
        k = rng.choice(kids)
        k["ssi"] = not k["undocumented"]
    cents = lambda low, high: rng.randint(low, high) * 100 + (rng.randint(1, 99) if rng.random() < 0.2 else 0)  # noqa: E731
    if rng.random() < 0.15:
        rng.choice(adults)["paid"] = cents(25, 700)
    care = 0
    if rng.random() < 0.5:
        a = rng.choice(adults)
        a["wage"], a["hours"] = rng.randint(50, 450) * 100, rng.choice([60, 80, 99, 100, 120, 160])
        if rng.random() < 0.15:
            care = min(rng.randint(40, 400), a["wage"] * 24 // 1000) * 100
    if rng.random() < 0.05:
        rng.choice(adults)["business"] = rng.randint(40, 300) * 100
    if rng.random() < 0.2:
        rng.choice(adults)["pension"] = cents(50, 900)
    if rng.random() < 0.1:
        able = [k for k in kids if not k["ssi"]]
        who = able[0] if able and rng.random() < 0.3 else adults[0]
        who["received"] = cents(50, 800)
        if who["undocumented"] and who["age"] < 18:
            unclear = "an undocumented child's own support"
    people = {**{f"adult{i}": a for i, a in enumerate(adults)}, **{f"child{i}": k for i, k in enumerate(kids)}}
    earners = [p for p in adults if p["wage"] or p["business"]]
    if care and len({p["undocumented"] for p in earners}) > 1:
        unclear = "whose work the care allows"
    if any(k["undocumented"] for k in kids) and not any(not k["undocumented"] and not k["ssi"] for k in kids) and any(k["ssi"] for k in kids):
        unclear = "an undocumented child beside a child on SSI only"
    return home("random", year, people, rng.random() < 0.5, care, unclear=unclear)


def kinds(rng, year, each):
    H = []
    for _ in range(each):  # support received, entered on the undocumented parent
        parent = person(35, undocumented=True, received=rng.randint(100, 1000) * 100, paid=rng.choice([0, 0, rng.randint(50, 500) * 100]), pension=rng.choice([0, 0, rng.randint(50, 500) * 100]), wage=rng.choice([0, 0, rng.randint(50, 250) * 100]))
        H.append(home("support received on an undocumented parent", year, {"adult0": parent, **{f"child{i}": person(rng.randint(0, 17)) for i in range(rng.randint(1, 3))}}, rng.random() < 0.5))
    for _ in range(each):  # no child but undocumented ones
        parent = person(35, paid=rng.choice([0, rng.randint(50, 700) * 100]), pension=rng.choice([0, rng.randint(50, 900) * 100]), wage=rng.choice([0, rng.randint(50, 450) * 100]))
        people = {"adult0": parent, **{f"child{i}": person(rng.randint(0, 17), undocumented=True) for i in range(rng.randint(1, 2))}}
        if rng.random() < 0.3:
            people["adult1"] = person(33, wage=rng.choice([0, rng.randint(50, 200) * 100]))
        H.append(home("every child undocumented", year, people, rng.random() < 0.5))
    for _ in range(each):  # cents of support paid, near the first test's limit
        wage = rng.randint(180, 330)
        limit = Fraction(wage * 4 * 4, 5) - GRANT[year][2]
        paid = max(int(limit) + rng.choice([-1, 0, 0, 1, 1, 2]), 1) * 100 + rng.choice([0, 1, 1, 50, 99])
        H.append(home("cents of support paid", year, {"adult0": person(35, wage=wage * 100, paid=paid), "child0": person(6)}, False))
    for _ in range(each):  # care costs with a child outside the unit
        outside = rng.choice([{"ssi": True}, {"undocumented": True}])
        parent = person(35, undocumented=rng.random() < 0.4, wage=rng.randint(200, 420) * 100, hours=rng.choice([60, 99, 100, 140]), paid=rng.choice([0, 0, rng.randint(50, 300) * 100]))
        people = {"adult0": parent, "child0": person(5, **outside), **{f"child{i}": person(rng.randint(1, 12)) for i in range(1, rng.randint(2, 3))}}
        H.append(home("care costs with a child outside the unit", year, people, rng.random() < 0.7, rng.randint(50, 480) * 100))
    for i in range(each // 2):  # aid that has to stay: an unborn child, a child on SSI, a citizen child
        adults = {"adult0": person(35, undocumented=i % 2 == 0), "adult1": person(33, pension=rng.choice([0, rng.randint(50, 300) * 100]))}
        if i % 3 == 0:
            adults[rng.choice(["adult0", "adult1"])]["pregnant"] = True
            more = {} if i % 4 else {"child0": person(4, undocumented=True)}
        elif i % 3 == 1:
            more = {"child0": person(rng.randint(1, 17), ssi=True)}
        else:
            more = {"child0": person(4, undocumented=True), "child1": person(rng.randint(1, 17))}
        H.append(home("a child or pregnancy that keeps the aid", year, {**adults, **more}))
    return H


def named():
    """label, home; the amounts on main and at ce6e8cfb8e as the texts give them stand in EXPECTED."""
    U = {"undocumented": True}
    k = lambda *a, **m: {f"child{i}": person(5 + i) for i in range(a[0])}  # noqa: E731
    one, two = k(1), k(2)
    H, expected = [], {}

    def add(label, people, main=None, old=None, enrolled=True, care=0, unclear=""):
        H.append(home("named", 2026, people, enrolled, care, label, unclear))
        expected[label] = (main, old)

    P = lambda age=35, **m: {"adult0": person(age, **m)}  # noqa: E731
    add("undocumented parent of two receives $773 a month", {**P(**U, received=77300), **two}, 0, 1164)
    add("the same support entered on a child", {**P(**U), "child0": person(5, received=77300), "child1": person(8)}, 0, 0)
    add("receives $800, pays $300", {**P(**U, received=80000, paid=30000), **two}, 0, 3348)
    add("receives $750, pays $300", {**P(**U, received=75000, paid=30000), **two}, 276, 3744)
    add("undocumented parent of one receives $600", {**P(**U, received=60000), **one}, 144, 576)
    add("only child undocumented, $350 a week, pays $647", {**P(wage=35000, paid=64700), "child0": person(5, **U)}, 0, 1860)
    add("only child undocumented, $800 pension, pays $600", {**P(pension=80000, paid=60000), "child0": person(5, **U)}, 0, 1776)
    add("only child undocumented, no income", {**P(), "child0": person(5, **U)}, 7344, 4176)
    add("only child undocumented, two citizen parents, $130 a week and pays $200, $300 pension", {**P(wage=13000, paid=20000), "adult1": person(33, pension=30000), "child0": person(5, **U)}, 1932, 2400)
    add("one cent of support, $603 pension", {**P(pension=60300, paid=1), **one}, 0, 120)
    add("applicant, $200 a week, pays $28.01", {**P(wage=20000, paid=2801), **one}, 0, 1932, False)
    add("undocumented parent, $340 a week, one of two children on SSI, $200 of care, 99 hours", {**P(**U, wage=34000, hours=99), "child0": person(5, ssi=True), "child1": person(8)}, 0, 480, True, 20000)
    add("the same with $320 a week", {**P(**U, wage=32000, hours=99), "child0": person(5, ssi=True), "child1": person(8)}, 528, 768, True, 20000)
    add("citizen parent, $300 a week, one of two children undocumented, pays $200, $200 of care", {**P(wage=30000, hours=99, paid=20000), "child0": person(5, **U), "child1": person(8)}, 3036, 3504, True, 20000)
    add("applicant, $200 a week, pays $100", {**P(wage=20000, paid=10000), **one}, 0, 2784, False)
    add("two undocumented parents without income, one child", {**P(**U), "adult1": person(33, **U), **one}, 9276, 4176)
    add("undocumented parent, $300 pension, one child", {**P(**U, pension=30000), **one}, 3744, 2376)
    add("undocumented parent on assistance, $200 a week, one child", {**P(**U, wage=20000), **one}, 1584, 1296)
    add("undocumented parent on assistance, $200 a week, two children, one on SSI", {**P(**U, wage=20000), "child0": person(5, ssi=True), "child1": person(8)}, 1584, 1296)
    add("citizen parent on SSI, undocumented parent with a $300 pension, one child", {**P(ssi=True), "adult1": person(33, **U, pension=30000), **one}, 3744, 2376)
    add("undocumented parent without income, only child on SSI", {**P(**U), "child0": person(5, ssi=True)}, 4176, 0)
    add("undocumented relative with a $300 pension", {**P(), "relative": person(34, **U, pension=30000), **one}, 5676, 4944, unclear="a relative's income: 4,944 or 7,344")
    add("undocumented child with $150 of survivor benefits", {**P(), "child0": person(5, **U, pension=15000), "child1": person(8)}, 7476, 6144, unclear="a child's own benefits: 6,144 or 7,344")
    add("citizen parent $100 a week, undocumented parent $200 a week, $120 of care, 100 hours, one child", {**P(wage=10000, hours=100), "adult1": person(33, **U, wage=20000, hours=100), **one}, 2076, 1752, care=12000, unclear="whose work the care allows: 2,064 or 1,584")
    add("applicant, $151 a week, $228.90 pension, pays $100.50", {**P(wage=15100, pension=22890, paid=10050), **one}, 0, 1464, False)
    add("two undocumented parents, one child: one receives $200, the other pays $100 and has a $300 pension", {**P(**U, received=20000), "adult1": person(33, **U, pension=30000, paid=10000), **one})
    add("undocumented parent receives $100 and the child $150", {**P(**U, received=10000), "child0": person(5, received=15000)})
    add("older error: parent on SSI receives $300, two children", {**P(ssi=True, received=30000), **two}, 7344, 7344)
    add("undocumented parent receives $200 and has a $296 pension: the grant exactly", {**P(**U, received=20000, pension=29600), **one})
    add("older error: applicant, $151 a week, $128.90 pension", {**P(wage=15100, pension=12890), **one}, 0, 0, False)
    add("first family of the table: $400 pension, pays $300", {**P(pension=40000, paid=30000), **one}, 2544, 6144)
    add("undocumented parent without income, one child", {**P(**U), **one}, 7344, 4176)
    add("undocumented parent applies, $200 a week, one child", {**P(**U, wage=20000), **one}, 0, 1296, False)
    add("undocumented parent on assistance, $300 a week, two children", {**P(**U, wage=30000), **two}, 636, 1584)
    for c in (61199, 61200, 61201):
        add(f"limit: pension ${c / 100:.2f}, parent and child", {**P(pension=c), **one}, 0, 0)
    for c in (2700, 2799, 2800, 2801, 2899, 2900, 2901):
        add(f"limit: applicant, $200 a week, pays ${c / 100:.2f}", {**P(wage=20000, paid=c), **one}, enrolled=False)
    for c in (1, 99, 100, 101):
        add(f"limit: $603 pension, pays ${c / 100:.2f}", {**P(pension=60300, paid=c), **one})
    for c in (33799, 33800, 33801, 33900, 34799, 34800, 34801):
        add(f"limit: undocumented parent of one receives ${c / 100:.2f}", {**P(**U, received=c), **one})
    for c in (10799, 10800, 10801):
        add(f"limit: undocumented applicant, $150 a week, one child, receives ${c / 100:.2f}", {**P(**U, wage=15000, received=c), **one}, enrolled=False)
    for hours in (99, 99.99, 100, 101):
        add(f"limit: $340 a week, one of two children on SSI, $200 of care, {hours} hours", {**P(**U, wage=34000, hours=hours), "child0": person(5, ssi=True), "child1": person(8)}, care=20000)
    for c in (9999, 10000, 10001):
        add(f"limit: $320 a week, one of two children on SSI, ${c / 100:.2f} of care", {**P(**U, wage=32000, hours=99), "child0": person(5, ssi=True), "child1": person(8)}, care=c)
    for age, student in ((17, False), (18, False), (18, True), (19, True)):
        add(f"limit: a citizen sibling of {age}{' in secondary school' if student else ''} beside an undocumented child", {**P(), "child0": person(5, **U), "sibling": person(age, student=student)})
    add("undocumented child, the citizen parent is pregnant", {**P(pregnant=True), "child0": person(5, **U)})
    add("undocumented pregnant parent and citizen parent, no child yet", {**P(**U, pregnant=True), "adult1": person(33)})
    add("citizen parent, only child on SSI", {**P(), "child0": person(5, ssi=True)})
    add("only child on SSI, $130 a week, $100 of care", {**P(wage=13000, hours=99), "child0": person(5, ssi=True)}, 1632, 1632, care=10000)
    add("undocumented child beside a child on SSI, citizen parent", {**P(), "child0": person(5, **U), "child1": person(8, ssi=True)}, unclear="an undocumented child beside a child on SSI only")
    add("everybody undocumented", {**P(**U), "child0": person(5, **U)}, 0, 0)
    add("undocumented child receives $485, beside a citizen child", {**P(), "child0": person(5, **U, received=48500), "child1": person(8)}, 3456, 3468, unclear="an undocumented child's own support")
    add("care for an incapacitated adult on SSI, $200 a week", {**P(wage=20000, hours=99), "elder": person(60, ssi=True, incapable=True, adult_care=10000), "child0": person(8)})
    return H, expected


def all_homes():
    H = []
    for year in (2025, 2026):
        rng = random.Random(f"11635-{year}")
        H += [drawn(rng, year) for _ in range(600)] + kinds(rng, year, 60)
    H += named()[0]
    for i, h in enumerate(H):
        h["id"] = i
    return H


if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter(h["kind"] for h in H), "unclear", sum(bool(h["unclear"]) for h in H))
    for h in named()[0]:
        print(amount(h), "|", h["label"], "|", named()[1][h["label"]])
