"""New made-up New Mexico returns with their lawful amounts, worked out apart from the model. One thousand filers of 17 to 30, widowed in the year or never married, who claim a sibling, a half sibling or a child with or without a spouse; and five more kinds around the income condition."""
import random

from homes import CREDIT, NEW, OLD, RELATIVE, STD, gains_deduction

SPAN = {("SINGLE", 0): (0, 5500, 11000, 16000, 210000), ("SINGLE", 1): (0, 5500, 16500, 33500, 66500, 210000), ("JOINT", 0): (0, 8000, 16000, 24000, 315000), ("JOINT", 1): (0, 8000, 25000, 50000, 100000, 315000)}
HEAD = {2023: 20800, 2024: 21900, 2025: 23625, 2026: 24150}


def owed(year, status, agi, deduction, dependents, children):
    """Income tax less the child income tax credit. No other credit reaches an income above 76,000."""
    std = HEAD[year] if status == "HEAD_OF_HOUSEHOLD" else STD[year][status]
    more = 0 if status == "SINGLE" else 4000 * max(dependents - 1, 0)  # joint returns and heads of household
    base = max(agi - std - more - deduction, 0)
    starts = SPAN["SINGLE" if status == "SINGLE" else "JOINT", int(year >= 2025)]
    rates = NEW if year >= 2025 else OLD
    tax = sum(r * max(min(base, e) - s, 0) for r, s, e in zip(rates, starts, (*starts[1:], float("inf"))))
    return tax - CREDIT[year][sum(agi > x for x in (25000, 50000, 75000, 100000, 200000, 350000))] * children


def someone(age, wages=0, gains=0, **more):
    return {"age": age, "employment_income": wages, "long_term_capital_gains": gains, **more}


def drawn(seed=20261230):
    rng = random.Random(seed)
    R = lambda low, high, step=100: rng.randrange(low, high + 1, step)
    chance = lambda p: rng.random() < p
    out = []

    def add(kind, year, status, filers, dependents, couple, children):
        """filers and dependents are entries. couple: two of these people who share a marital unit."""
        agi = sum(p["employment_income"] + p["long_term_capital_gains"] for p in filers)
        off = gains_deduction(year, sum(p["long_term_capital_gains"] for p in filers))
        people = [*filers, *dependents]; rng.shuffle(people)
        at = lambda p: next(i for i, q in enumerate(people) if q is p)
        out.append(dict(kind=kind, year=year, people=people, couples=[[at(p) for p in couple]] if couple else [], law=[(off, owed(year, status, agi, off, len(dependents), children) if agi > 76000 else None)], status=status, agi=[agi], units=[list(range(len(people)))], more={}))

    for i in range(1000):
        year = (2023, 2024, 2025, 2026)[i % 4]; limit = RELATIVE[year]
        age = rng.randint(17, 30); widowed = chance(0.6)
        status = "JOINT" if widowed else rng.choice(("HEAD_OF_HOUSEHOLD", "HEAD_OF_HOUSEHOLD", "SINGLE"))
        other = max(17, age + rng.randint(-3, 25)) if widowed else 0  # how old the spouse was who died: a fact that no entry shows
        filer = someone(age, R(77000, 160000), R(0, 40000) if chance(0.6) else 0)
        relation = rng.choice(("sibling", "half sibling", "child")); married = chance(0.6); oldest = max(age, other)
        if relation == "child":  # an own, adopted or stepchild
            top = max(oldest - 14, 1); low = 15 if married and top >= 15 else 0; married &= top >= 15
            years = rng.randint(low, min(top, 24))
        else:
            years = rng.randint(15 if married else 5, 40)
        disabled = chance(0.15); student = 19 <= years <= 23 and chance(0.5)
        young = years < oldest and (years < 19 or student)
        qualifying = young or disabled  # a qualifying child: no limit on income
        # Gains are the own property of the one who has them. Wages of a couple are half the other's.
        gains = rng.choice((0, R(limit, 60000), R(limit, 60000), R(100, limit - 100))) if qualifying else rng.choice((0, R(100, limit - 100)))
        relative = someone(years, 0, gains, **(dict(is_permanently_and_totally_disabled=True) if disabled else {}), **(dict(is_full_time_student=True) if student else {}))
        dependents = [relative]; couple = None
        if married:
            wages = rng.choice((0, 0, R(100, limit - 100), R(limit, 2 * limit - 200)))
            if not qualifying and gains + wages / 2 >= limit: wages = 0
            spouse = someone(rng.randint(max(15, years - 5), 62) if chance(0.7) else rng.randint(15, 24), wages, 0)
            dependents.append(spouse); couple = dependents[:2]
        add(f"{'widowed in the year' if widowed else 'never married'}, claims a {relation}{' and the spouse' if married else ''}", year, status, [filer], dependents, couple, int(qualifying))
    assert len(out) == 1000
    for i in range(112):
        year = (2023, 2024, 2025, 2026)[i % 4]; limit = RELATIVE[year]
        wages, own = R(77000, 150000), R(0, 40000) if chance(0.6) else 0
        age = rng.randint(15, 17)
        add("S1 filer of 15 to 17 whose older spouse died, sibling of 17 with gains above the exemption amount, the sibling's spouse of 35 to 60", year, "JOINT", [someone(age, wages, own)], d := [someone(17, 0, R(limit, 60000)), someone(rng.randint(35, 60))], d, 1)
        age = rng.randint(15, 18)
        add("S2 filer of 15 to 18 whose spouse died, parent of 35 to 60 who earns one to two times the exemption amount, the parent's spouse of 15 to 17", year, "JOINT", [someone(age, wages, own)], d := [someone(rng.randint(35, 60), R(limit, 2 * limit - 100)), someone(rng.randint(15, 17))], d, 0)
        age = rng.randint(16, 18)
        add("S3 filer of 16 to 18 whose spouse died, disabled sibling of 30 to 60 with much income, the sibling's spouse of 17", year, "JOINT", [someone(age, wages, own)], d := [someone(rng.randint(30, 60), 0, R(2 * limit, 60000), is_permanently_and_totally_disabled=True), someone(17)], d, 1)
        a = rng.randint(30, 60); child = someone(rng.randint(10, 18), 0, rng.choice((0, R(100, 9000)))); mine = rng.choice((0, wages))
        add("S4 a couple of 30 to 60 and 15 to 17 files, the older earns one to two times the exemption amount, child of 10 to 18", year, "JOINT", c := [someone(a, R(limit, 2 * limit - 100)), someone(rng.randint(15, 17), mine, R(0, 20000))], [child], c, 1)
        add("S5 the same couple, the older earns at least twice the exemption amount", year, "JOINT", c := [someone(a, R(2 * limit, 150000)), someone(rng.randint(15, 17), mine, R(0, 20000))], [dict(child)], c, 1)
    return out
