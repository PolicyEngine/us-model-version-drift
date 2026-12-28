"""Made-up Illinois families for the child care count, 2025 and 2026, ordinary ones first. Money in whole cents a year."""
import json, pathlib, random, struct
T = json.loads((pathlib.Path(__file__).resolve().parent / "tables.json").read_text())
NEW = {2025: {2: 3966, 3: 4997, 4: 6028, 5: 7059, 6: 8091, 7: 9122, 8: 10153, 9: 11184, 10: 12216},   # chart of July 2025
       2026: {2: 4058, 3: 5123, 4: 6188, 5: 7253, 6: 8318, 7: 9383, 8: 10448, 9: 11513, 10: 12578}}   # 23 Ill. Adm. Code 2060.230(c)(5)
STAY = {2025: {2: 5883, 3: 7267, 4: 8651, 5: 10036, 6: 11420, 7: 11679, 8: 11939, 9: 12198, 10: 12458},
        2026: {2: 6172, 3: 7624, 4: 9077, 5: 10529, 6: 11981, 7: 12253, 8: 12526, 9: 12798, 10: 13070}}  # (c)(7)
WAGE = "employment_income"


def adult(age, **money):
    return {"age": age, "role": "adult", **money}


def kid(age, hours=8, charge=2_160_000, **money):
    return {"age": age, "role": "kid", "hours": hours, "charge": charge if hours else 0, **money}


def family(size, parents, school=False):
    """Children in care: a baby in full-day care, or two school children in part-day care."""
    n = size - parents
    if school:
        return [kid(6 + i % 7, 4, 840_000) if i < 2 else kid(6 + i % 7, 0) for i in range(n)]
    return [kid(1)] + [kid(3 + i, 0) for i in range(n - 1)]


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def split(rng, total, parts):
    if parts == 1:
        return [total]
    first = rng.randrange(total // 5, total * 4 // 5)
    return [first, total - first]


def all_homes():
    rng, homes = random.Random(13238), []

    def add(kind, year, people, enrolled=False, unit=None, **more):
        homes.append({"id": len(homes), "kind": kind, "year": year, "people": people, "enrolled": enrolled, "unit": unit or {}, **more})

    # 1. Ordinary: one or two parents, one to four children, wages in whole dollars or in cents, anywhere up to a little above the limits.
    for _ in range(400):
        parents = rng.choice([1, 1, 2])
        size = parents + rng.choice([1, 1, 2, 2, 3, 4])
        enrolled = rng.random() < 0.5
        top = (STAY if enrolled else NEW)[2026][size] * 1200
        total = int(top * rng.uniform(0.2, 1.1))
        wages = split(rng, total, 2 if parents == 2 else 1)
        style = rng.random()
        if style < 0.4:
            wages = [w // 100 * 100 for w in wages]
        elif style < 0.7:   # an hourly wage in steps of 25 cents for 2,080 hours
            wages = [round(w / 208_000 * 4) * 52_000 or 52_000 for w in wages]
        kids, left = [], size - parents
        for i in range(left):
            age = rng.choice([0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14])
            in_care = age < 13 and (i == 0 or rng.random() < 0.4)
            kids.append(kid(age, (4 if age >= 6 else rng.choice([4, 8, 8, 8])) if in_care else 0, rng.choice([600_000, 960_000, 1_300_000, 1_800_000, 2_160_000])))
        if not any(k["hours"] for k in kids):
            kids[0] = kid(rng.choice([1, 2, 3, 4]))
        people = [adult(28 + i * 2 + size, **{WAGE: w}) for i, w in enumerate(wages)] + kids
        for year in (2025, 2026):
            add("ordinary", year, people, enrolled)

    # 2. A cent a year below, at and a cent above the limits and the copayment steps.
    def steps(sched, size, enrolled):
        rows = [r[0] for r in T[str(sched)]["bands"][str(size)]][1:]
        top = (STAY if enrolled else NEW)[sched][size]
        return [r for r in rows if r <= top]

    for year, sched in ((2025, 2025), (2026, 2025), (2026, 2026)):
        for size in range(2, 11):
            aims = [("limit, new", NEW[sched][size], False), ("limit, enrolled", STAY[sched][size], True)]
            aims += [("copayment step", rng.choice(steps(sched, size, e)), e) for e in (False, False, True)]
            for kind, dollars, enrolled in aims:
                parents = 1 if size == 2 else 2
                base = split(rng, dollars * 1200, parents)
                for cent in (-1, 0, 1):
                    wages = [base[0], *([base[1] + cent] if parents == 2 else [])]
                    if parents == 1:
                        wages = [base[0] + cent]
                    school = kind == "copayment step" and size >= 4 and rng.random() < 0.3
                    add(kind, year, [adult(34 + i * 2, **{WAGE: w}) for i, w in enumerate(wages)] + family(size, parents, school), enrolled)
    # the federal ceiling for eleven and thirteen people: the last cent and two cents more
    for year, last in ((2025, {11: 15_260_893, 13: 15_883_786}), (2026, {11: 16_011_093, 13: 16_664_607})):
        for size, cents in last.items():
            for extra in (0, 2):
                add("federal ceiling", year, [adult(40, **{WAGE: cents // 2 + extra}), adult(41, **{WAGE: cents - cents // 2})] + family(size, 2))

    # 3. Other income at the limit: two pensions, interest, dividends, a small business, rent, unemployment pay, child support paid, a teenager's wages.
    for year, sched in ((2025, 2025), (2026, 2026)):
        for n in range(24):
            size = rng.choice([3, 4, 4, 5, 6])
            enrolled = rng.random() < 0.4
            top = (STAY if enrolled else NEW)[sched][size] * 1200
            wage = rng.randrange(500_000, 2_400_000)
            first = rng.randrange((top - wage) // 2, top - wage - 100_000)
            second = top - wage - first
            names = [("taxable_private_pension_income", "taxable_public_pension_income"), ("taxable_private_pension_income", "tax_exempt_private_pension_income"),
                     ("taxable_interest_income", "tax_exempt_interest_income"), ("qualified_dividend_income", "non_qualified_dividend_income")][n % 4]
            for cent in (-1, 0, 1):
                add("two pensions" if n % 4 < 2 else "interest or dividends", year,
                    [adult(62, **{WAGE: wage + cent, names[0]: first, names[1]: second})] + family(size, 1), enrolled)
        for n in range(12):
            size, kind = rng.choice([3, 4, 5]), ["self_employment_income", "rental_income", "unemployment_compensation", "child_support_expense"][n % 4]
            top = NEW[sched][size] * 1200
            other = rng.randrange(300_000, 2_000_000)
            for cent in (-1, 0, 1):
                wage = top + other + cent if kind == "child_support_expense" else top - other + cent
                add("other income", year, [adult(38, **{WAGE: wage, kind: other})] + family(size, 1))
        for n in range(6):   # a dependent child of 16 with a job: those wages don't count
            size = rng.choice([4, 5]); top = NEW[sched][size] * 1200
            people = [adult(38, **{WAGE: top + n % 3 - 1})] + family(size, 1); people[-1] = kid(16, 0, **{WAGE: rng.randrange(100_000, 900_000)})
            add("teenager with a job", year, people)

    # 4. One wage above $131,072, where two cents can share a stored number.
        for n in range(12):
            size = rng.choice([7, 8, 9, 10]); top = STAY[sched][size] * 1200
            high = rng.randrange(13_110_000, min(top - 100_000, 13_900_000))
            for cent in (-1, 0, 1):
                add("wage above $131,072", year, [adult(40, **{WAGE: high}), adult(41, **{WAGE: top - high + cent})] + family(size, 2), True)

    # 5. Totals that are entered: a pension total, alone or a cent above its parts, and a month of countable income.
        for n in range(8):
            size = rng.choice([3, 4]); top = NEW[sched][size] * 1200; wage = rng.randrange(500_000, 1_500_000)
            for cent in (-1, 0, 1):
                parts = {"taxable_private_pension_income": top - wage - 1} if n % 2 else {}
                add("entered pension total", year, [adult(62, **{WAGE: wage + cent, "pension_income": top - wage, **parts})] + family(size, 1))
        for size in (3, 4):
            for cent in (-1, 0, 1):
                add("entered month", year, [adult(35, **{WAGE: 3_000_000}), adult(36, **{WAGE: 2_000_000})] + family(size, 2), unit={"month_cents": NEW[sched][size] * 100 + cent})

    # 6. A partner who is no parent of the children and files alone. By law the partner isn't in the family.
        for n in range(8):
            top = NEW[sched][4] * 1200; other = rng.randrange(900_000, 2_600_000)
            total = top if n < 4 else int(top * rng.uniform(0.5, 0.95))
            people = [adult(35, **{WAGE: total - other}), adult(36, partner=True, **{WAGE: other}), kid(1), kid(2, 0)]
            add("partner who is no parent, at the limit" if n < 4 else "partner who is no parent", year, people)

    # 7. Two wages at a copayment step or a limit (or a cent off) that a sum of 32-bit months reads on the wrong side, found by arithmetic alone.
    rng = random.Random(132380)
    for year, sched in ((2025, 2025), (2026, 2025), (2026, 2026)):
        for size in range(3, 11):
            for enrolled in (False, True):
                rows = steps(sched, size, enrolled)
                for dollars, over in [(r, False) for r in rng.sample(rows, 2)] + [((STAY if enrolled else NEW)[sched][size], True)]:
                    for _ in range(4000):
                        total = dollars * 1200 + rng.choice((-1, 0, 1)); wages = split(rng, total, 2); month = f32(sum(f32(f32(w / 100) / 12) for w in wages))
                        if max(wages) < 13_107_200 and ((month > dollars) != (total > dollars * 1200) if over else (month >= dollars) != (total >= dollars * 1200)):
                            add("misread by a 32-bit month, " + ("limit" if over else "copayment step"), year, [adult(34, **{WAGE: wages[0]}), adult(36, **{WAGE: wages[1]})] + family(size, 2), enrolled)
                            break
    # 8. A parent who works in child care: a copayment of $1 at most. Ordinary wages, then the limit for new families.
    for year in (2025, 2026):
        for n in range(8):
            size = rng.choice([2, 3, 4, 5]); add("parent who works in child care", year, [adult(33, worker=True, **{WAGE: int(NEW[year][size] * 1200 * rng.uniform(0.3, 0.98))})] + family(size, 1))
        for size in (3, 4, 6):
            base = split(rng, NEW[year][size] * 1200, 2)
            for cent in (-1, 0, 1):
                add("parent who works in child care, at the limit", year, [adult(33, worker=True, **{WAGE: base[0]}), adult(35, **{WAGE: base[1] + cent})] + family(size, 2))
    # 9. The two-wage families of the description's table, and their neighbors by a cent.
    for year, size, enrolled, wages in ((2025, 4, False, (5_433_360, 1_800_240)), (2026, 4, False, (5_433_360, 1_800_240)), (2025, 4, False, (5_433_360, 1_800_241)), (2025, 3, True, (6_932_460, 1_787_940)),
                                        (2026, 3, True, (7_232_760, 1_916_040)), (2026, 4, False, (5_544_360, 1_881_240)), (2026, 6, False, (7_616_940, 2_364_660)), (2026, 6, False, (7_616_940, 2_364_661)),
                                        (2026, 4, False, (5_760_540, 1_500_660)), (2026, 6, False, (2_560_315, 6_756_484)), (2026, 7, True, (13_110_490, 1_593_110))):
        add("table of the description", year, [adult(34, **{WAGE: wages[0]}), adult(36, **{WAGE: wages[1]})] + family(size, 2), enrolled)
    return homes


def neighbours(year):
    """Households to put before another one."""
    return [{"id": -1, "kind": "one parent", "year": year, "people": [adult(30, **{WAGE: 3_100_000}), kid(2), kid(7, 4, 840_000)], "enrolled": False, "unit": {}},
            {"id": -2, "kind": "enrolled, far above", "year": year, "people": [adult(45, **{WAGE: 15_000_001}), adult(44, **{WAGE: 3}), kid(1), kid(5, 0)], "enrolled": True, "unit": {}},
            {"id": -3, "kind": "enters a pension total", "year": year, "people": [adult(63, **{WAGE: 900_000, "pension_income": 2_000_000}), kid(1), kid(9, 0)], "enrolled": False, "unit": {}},
            {"id": -4, "kind": "enters months of income", "year": year, "people": [adult(33, **{WAGE: 900_000}), kid(1)], "enrolled": False, "unit": {"month_cents": 250_000}}]


if __name__ == "__main__":
    import collections
    homes = all_homes(); print(len(homes), collections.Counter(h["kind"] for h in homes), collections.Counter(h["year"] for h in homes))
