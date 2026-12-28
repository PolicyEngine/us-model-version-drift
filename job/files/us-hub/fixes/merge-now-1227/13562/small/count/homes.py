"""Made-up homes for the before-and-after count, and the hand rule for the federal care credit. Nothing here imports the model."""
import random

YEARS = [2025, 2026, 2021, 2024]
STD = {2021: (25100, 18800), 2024: (29200, 21900), 2025: (31500, 23625), 2026: (32200, 24150)}
JOINT = {2021: (19900, 81050, 172750, 329850, 418850, 628300), 2024: (23200, 94300, 201050, 383900, 487450, 731200),
         2025: (23850, 96950, 206700, 394600, 501050, 751600), 2026: (24800, 100800, 211400, 403550, 512450, 768700)}
HOH = {2021: (14200, 54200, 86350, 164900, 209400, 523600), 2024: (16550, 63100, 100500, 191950, 243700, 609350),
       2025: (17000, 64850, 103350, 197300, 250500, 626350), 2026: (17700, 67450, 105700, 201750, 256200, 640600)}
RATES = (0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37)
WAGE_BASE = {2021: 142800, 2024: 168600, 2025: 176100, 2026: 184500}
PLAN_CAP = {2021: 10500, 2024: 5000, 2025: 5000, 2026: 7500}
CARE_CAP = {2021: 8000, 2024: 3000, 2025: 3000, 2026: 3000}


def tax(income, year, joint):
    total, low = 0.0, 0.0
    for edge, rate in zip((*(JOINT if joint else HOH)[year], float("inf")), RATES):
        if income > low:
            total += (min(income, edge) - low) * rate
        low = edge
    return total


def steps(amount, size):
    return -(-max(0, round(amount, 2)) // size)


def rate(agi, year, joint):
    if year == 2021:
        return max(0, max(0.2, 0.5 - 0.01 * steps(agi - 125000, 2000)) - 0.01 * steps(agi - 400000, 2000))
    if year < 2026:
        return max(0.2, 0.35 - 0.01 * steps(agi - 15000, 2000))
    first = max(0.35, 0.5 - 0.01 * steps(agi - 15000, 2000))
    return max(0.2, first - 0.01 * steps(agi - (150000 if joint else 75000), 4000 if joint else 2000))


def limit(earned, students, children):
    """26 USC 21(d): the lower earner; one spouse who studies counts with at least $3,000 or $6,000."""
    if len(earned) == 1:
        return earned[0]
    floor = 0 if not children else 3000 if children == 1 else 6000
    best = min(earned)
    for i in (0, 1):
        if students[i]:
            best = max(best, min(max(earned[i], floor), earned[1 - i]))
    return best


def law(home, year):
    """The credit by 26 USC 21, 32(c)(2), 129 and 164(f), worked out from the home's facts. The care bill is the real one, whatever was entered."""
    adults, n, bill = home["adults"], len(home["kids"]), home["care"]
    joint = len(adults) == 2
    net, half, qbi = [], [], 0.0
    for a in adults:
        cash, business = a["wages"] - a["benefits"], a["farm"] + a["partner"]
        base = business * (1 - 0.5 * 0.153)
        base = base if base >= 400 else 0
        se = 0.029 * base + 0.124 * min(base, max(0, WAGE_BASE[year] - cash))
        half.append(se / 2)
        net.append(cash + business - se / 2)
        qbi += business - se / 2
    benefits = [a["benefits"] for a in adults]
    students = [a["student"] for a in adults]
    out = max(0, min(sum(benefits), bill if n else 0, PLAN_CAP[year], limit([max(0, x) for x in net], students, n)))
    left = sum(benefits) - out
    taxable = [left * b / sum(benefits) if sum(benefits) else 0 for b in benefits]
    earned = [max(0, x + t) for x, t in zip(net, taxable)]
    cap = CARE_CAP[year] * min(n, 2)
    expenses = max(0, min(bill - out, cap - out, limit(earned, students, n))) if n else 0
    agi = sum(net) + sum(taxable)
    share = rate(agi, year, joint)
    potential = expenses * share
    before_qbi = max(0, agi - STD[year][0 if joint else 1])
    active = sum(a["farm"] + a["partner"] for a in adults)
    deduction = max(0, min(0.2 * max(0, qbi), 0.2 * before_qbi))
    if year >= 2026 and qbi >= 1000 and active >= 1000:
        deduction = min(before_qbi, max(400, deduction))
    owed = tax(before_qbi - deduction, year, joint)
    return {"exclusion": out, "limit": limit(earned, students, n), "potential": potential, "credit": potential if year == 2021 else min(potential, owed), "expenses": expenses, "share": share}


def adult(wages=0.0, benefits=0.0, farm=0.0, partner=0.0, student=False, **entered):
    return {"wages": wages, "benefits": benefits, "farm": farm, "partner": partner, "student": student, "entered": entered}


def home(kind, adults, kids, care, q=None, state="FL"):
    return {"kind": kind, "adults": adults, "kids": kids, "care": care, "q": q, "state": state}


def dollars(r, low, high, step=100):
    return float(r.randrange(int(low), int(high) + 1, step))


def ordinary(r):
    shape = r.random()
    kids = [r.choice([1, 2, 3, 4, 5, 7, 8, 10, 11]) for _ in range(r.choice([1, 1, 2, 2, 2, 3]))]
    care = dollars(r, 1500, 9000) * (1 if len(kids) == 1 else 1.6)
    first = adult(dollars(r, 32000, 160000, 500))
    adults = [first]
    if shape >= 0.25:
        second = 0.0 if shape > 0.95 else dollars(r, 2000, 12000, 250) if r.random() < 0.1 else dollars(r, 12000, 95000, 500)
        adults.append(adult(second))
        if r.random() < 0.03:
            adults[1]["student"] = True
    else:
        first["wages"] = dollars(r, 14000, 85000, 500)
    for key in ("farm", "partner"):
        if r.random() < 0.03:
            a = r.choice(adults)
            a[key] = dollars(r, 500, 25000, 250) * (-1 if r.random() < 1 / 3 else 1)
    q, benefits = None, False
    if r.random() < 0.10:
        a = max(adults, key=lambda x: x["wages"]) if r.random() < 0.75 else min(adults, key=lambda x: x["wages"])
        if a["wages"] >= 1000:
            a["benefits"], benefits = min(a["wages"], dollars(r, 2000, 5000, 250)), True
    if benefits and r.random() < 0.5:
        q = care
    name = "ordinary, no benefits" if not benefits else "ordinary, benefits, expenses entered" if q else "ordinary, benefits, expenses blank"
    return home(name, adults, kids, care, q)


def low_earner(r):
    """The kind that the change is about: the lower earner has the benefits and small wages."""
    kids = [r.choice([1, 2, 4, 6, 8, 11]) for _ in range(r.choice([1, 2, 2, 3]))]
    care = dollars(r, 3000, 16000, 250)
    benefits = dollars(r, 1000, 7500, 250)
    wages = max(benefits, dollars(r, 2000, 20000, 250))
    low = adult(wages, benefits)
    if r.random() < 0.15:
        low["farm"] = -dollars(r, 500, 20000, 250)
    elif r.random() < 0.05:
        low["farm"] = dollars(r, 500, 9000, 250)
    if r.random() < 0.05:
        low["partner"] = -dollars(r, 500, 9000, 250)
    adults = [low] if r.random() < 0.25 else [adult(dollars(r, 35000, 140000, 500)), low]
    if len(adults) == 2 and r.random() < 0.05:
        low["student"] = True
    q = care if r.random() < 0.5 else None
    return home("low earner with benefits, expenses " + ("entered" if q else "blank"), adults, kids, care, q)


def drawn(year):
    r = random.Random(1356200 + year)
    return [ordinary(r) for _ in range(800)] + [low_earner(r) for _ in range(400)]


def named(year):
    """Homes with hand amounts in the texts, and the limits with one cent on either side."""
    two, rows = [4, 8], []
    def add(name, adults, kids, care, q): rows.append(home(name, adults, kids, care, q))
    if year == 2024:
        add("one parent, 45,000, child of 4, 6,000 of care", [adult(45000)], [4], 6000, None)
        add("couple, 80,000 and 60,000, 10,000 of care", [adult(80000), adult(60000)], two, 10000, None)
        add("the same, 5,000 of benefits, entered", [adult(80000), adult(60000, 5000)], two, 10000, 10000)
        for q in (None, 0.0, 0.01, 10000.0):
            add(f"60,000 and 7,000 with 5,000, two children, Q {q}", [adult(60000), adult(7000, 5000)], two, 10000, q)
            add(f"60,000 and 7,000 with 5,000, one child, Q {q}", [adult(60000), adult(7000, 5000)], [4], 10000, q)
        for base in (5000, 8000, 11000):
            for cent in (-0.01, 0, 0.01):
                for q in (None, 10000):
                    add(f"second wage {base + cent:.2f} with 5,000, Q {q}", [adult(60000), adult(base + cent, min(5000, base + cent))], two, 10000, q)
        add("60,000 and 20,000 with 4,000 on the higher earner, blank", [adult(60000, 4000), adult(20000)], two, 10000, None)
    if year == 2026:
        for q in (None, 0.0, 10000.0):
            add(f"60,000 and 5,000 with 2,000, Q {q}", [adult(60000), adult(5000, 2000)], two, 10000, q)
            add(f"60,000 and 8,000 with 5,000, Q {q}", [adult(60000), adult(8000, 5000)], two, 10000, q)
            add(f"60,000 and 6,000 with 5,000, Q {q}", [adult(60000), adult(6000, 5000)], two, 10000, q)
        for q in (None, 6000):
            add(f"60,000, and 24,000 with 3,000 and farm loss 21,000, Q {q}", [adult(60000), adult(24000, 3000, -21000)], two, 6000, q)
    if year == 2021:
        for q in (None, 16000.0):
            add(f"60,000 and 12,000 with 5,000, 16,000 of care, Q {q}", [adult(60000), adult(12000, 5000)], two, 16000, q)
        for q in (None, 12000.0):
            add(f"one parent, 12,000 with 5,000, 12,000 of care, Q {q}", [adult(12000, 5000)], two, 12000, q)
        for q in (None, 6000.0):
            add(f"one parent, 6,000 with 3,000, farm loss 2,000, Q {q}", [adult(6000, 3000, -2000)], two, 6000, q)
            add(f"one parent, 4,000 with 3,000, Q {q}", [adult(4000, 3000)], two, 6000, q)
        for loss in (1999.99, 2000, 2000.01):
            add(f"farm loss {loss} against 5,000 with 2,000, Q 6,000", [adult(5000, 2000, -loss)], two, 6000, 6000)
    cap = PLAN_CAP[year]
    for cent in (-0.01, 0, 0.01):
        for q in (None, 14000):
            add(f"benefits at the plan limit {cap + cent:.2f}, Q {q}", [adult(90000), adult(cap + cent + 1000, cap + cent)], two, 14000, q)
    return rows


def entered_earnings(year):
    """adjusted_earnings entered (a run of its own)."""
    r, rows = random.Random(77 + year), []
    for i in range(80):
        amount = [2500, 20000, 8000, 45000, 0][i % 5]
        farm = 0 if i % 4 == 0 else dollars(r, 100, 6000, 100) * (-1 if i % 4 == 1 else 1)
        low = adult(float(amount), 0.0, farm, adjusted_earnings=float(amount))
        adults = [low] if i % 2 else [adult(70000.0, adjusted_earnings=70000.0), low]
        rows.append(home("adjusted_earnings entered", adults, [4] if i % 3 else [4, 8], 3000.0 if i % 2 else 8000.0))
    return rows


def reported(year):
    """taxable_dependent_care_benefits_reported entered with the lawful amount (a run of its own); half without the expenses."""
    r, rows = random.Random(99 + year), []
    for i in range(80):
        h = low_earner(r)
        out = law(h, year)["exclusion"]
        low = h["adults"][-1]
        low["entered"] = {"taxable_dependent_care_benefits_reported": round(low["benefits"] - out, 2)}
        h["q"] = h["care"] if i % 2 else None
        h["kind"] = "reported taxable benefits, expenses " + ("entered" if i % 2 else "blank")
        rows.append(h)
    return rows


def extra():
    """Homes with hand amounts that need a run of their own: (title, year, variable, rows)."""
    couple = lambda second, kids, q=None, state="FL": home("", [adult(60000), second], kids, 14000 if state == "WI" else 10000, q, state)
    told = lambda x: adult(7000, 5000, taxable_dependent_care_benefits_reported=x)
    only = lambda x: adult(x, 0, 300, employment_income=0, adjusted_earnings=x)   # the wages are for the hand rule, the entry is adjusted_earnings
    return [("reported amount -0.01, 0, 0.01, 3,000 (two children), 3,000 (one child), 60,000 and 7,000 with 5,000, Q blank", 2024, "cdcc", [couple(told(x), k) for x, k in ((-0.01, [4, 8]), (0, [4, 8]), (0.01, [4, 8]), (3000, [4, 8]), (3000, [4]))]),
            ("the same with Q entered, 3,000 reported, two children and one child", 2024, "cdcc", [couple(told(3000), [4, 8], 10000), couple(told(3000), [4], 10000)]),
            ("only adjusted_earnings, 2,500 and 20,000, farm profit 300, one child, 3,000 and 8,000 of care", 2021, "cdcc", [home("", [only(2500.0)], [4], 3000, None), home("", [only(20000.0)], [4], 8000, None)]),
            ("Wisconsin, 60,000 and 12,000 with 5,000, 14,000 of care, Q blank and entered", 2024, "wi_childcare_expense_credit_potential", [couple(adult(12000, 5000), [4, 8], q, "WI") for q in (None, 14000)])]


def by_state(year):
    states = ["AR", "MN", "VA", "WI", "ID", "OR", "CO", "NY", "KY", "IA", "NE", "OK", "MA", "GA", "OH", "CA"]
    r, rows = random.Random(5 + year), []
    for i in range(640):
        h = low_earner(r) if i % 2 else ordinary(r)
        h["state"] = states[(i // 2) % 16]
        rows.append(h)
    return rows


def neighbour(i):
    """The unrelated home that stands before each home in the second pass: its entries differ from the home's."""
    if i % 3 == 0:
        return home("neighbour", [adult(52000), adult(9000, 4000)], [3, 6], 9000, 9000.0)
    if i % 3 == 1:
        return home("neighbour", [adult(30000)], [], 0, None)
    return home("neighbour", [adult(10000, 3000, -4000)], [5], 5000, None)
