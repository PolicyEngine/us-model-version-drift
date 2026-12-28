"""Made-up Vermont homes: facts, entries, and the lawful grant of each. Nothing here reads the model."""
import random

import vt_law as L

R = random.Random(11615202612)
MONTHS = range(1, 13)
NEW, OLD = "vt_reach_up_parent_share_status", "vt_reach_up_receives_parent_share"
OTHERS = ["WASHINGTON", "RUTLAND", "WINDSOR", "FRANKLIN", "BENNINGTON", "ADDISON", "CALEDONIA", "ORLEANS", "WINDHAM", "LAMOILLE"]


def home(kind, year, kids, wages=(0,), rent=308, pension=0, support=0, interest=0, place="WASHINGTON", note="", form=None, facts=None, student=False, savings=0, unsure=False, state="VT"):
    """Rent and support by the month, wages, pension and interest by the year. support: a number, or twelve; the year's sum is entered.
    form: how the parent share is entered (months, received, january, year, default, year+march); facts: the months in which it comes, if support doesn't say it."""
    support = [support] * 12 if not isinstance(support, (list, tuple)) else list(support)
    h = dict(kind=kind, year=year, kids=list(kids), wages=list(wages), rent=rent, pension=round(pension, 2), interest=round(interest, 2), support=support, place=place, chittenden=place == "CHITTENDEN",
             note=note, form=form, facts=facts, student=student, savings=savings, unsure=unsure, state=state)
    people = {}
    for n, w in enumerate(wages):
        p = {"age": 35 if n == 0 else 33, "immigration_status": "CITIZEN"}
        if w:
            p["employment_income"] = w
        if n == 0:
            p["pre_subsidy_rent"] = round(rent * 12, 2)
            for name, value in (("taxable_pension_income", h["pension"]), ("taxable_interest_income", h["interest"]), ("child_support_received", round(sum(support), 2)), ("bank_account_assets", savings)):
                if value:
                    p[name] = value
            if student:
                p["is_full_time_college_student"] = True
        people[f"adult{n}"] = p
    for n, age in enumerate(kids):
        people[f"kid{n}"] = {"age": age, "immigration_status": "CITIZEN"}
    h["people"] = people
    h["law"] = L.year(h) if state == "VT" else 0.0
    return h


def entry(h, known):
    """The home's entry about the parent share, under the name that this version of the model has."""
    if not h["form"] or h["state"] != "VT":
        return {}
    y, facts = h["year"], h["facts"] or [s > 100 for s in h["support"]]
    key = lambda m: f"{y}-{m:02d}"  # noqa: E731
    word = (lambda x: "RECEIVES" if x else "DOES_NOT_RECEIVE") if known(NEW) else bool
    name = NEW if known(NEW) else OLD
    if not known(name):
        return {}
    if h["form"] == "months":
        return {name: {key(m): word(facts[m - 1]) for m in MONTHS}}
    if h["form"] == "received":
        return {name: {key(m): word(True) for m in MONTHS if facts[m - 1]}}
    if h["form"] == "january":
        return {name: {key(1): word(facts[0])}}
    if h["form"] == "year":
        return {name: {str(y): word(facts[0])}}
    if h["form"] == "default":
        return {name: {str(y): "NOT_STATED"}} if name == NEW else {}
    if h["form"] == "year+march":
        return {name: {str(y): "NOT_STATED" if name == NEW else False, key(3): word(True)}}
    raise ValueError(h["form"])


def shape():
    """An ordinary family: who lives there, where, the rent."""
    couple = R.random() < 0.3
    kids = [R.choice((0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16)) for _ in range(R.choices((1, 2, 3, 4), (45, 35, 15, 5))[0])]
    place = "CHITTENDEN" if R.random() < 0.25 else R.choice(OTHERS)
    rent = R.choice([0, *range(150, 1500, 25)]) if R.random() < 0.8 else R.randrange(150, 900)
    return couple, kids, place, rent


def draw(year):
    couple, kids, place, rent = shape()
    note = R.choices(("nothing entered", "each month entered", "months received entered", "one entry for the year", "the website's default entered"), (82, 7, 4, 4, 3))[0]
    wages = [R.choice([0, 0, *range(1200, 24000, 300)])] + ([R.choice([0, 0, 0, *range(1200, 15000, 600)])] if couple else [])
    pension = 12 * R.choice([0, 0, 0, 0, 0, 0, *range(40, 700, 15)]) if R.random() < 0.5 else 0
    interest = 12 * R.choice((2, 5, 11.4, 25)) if R.random() < 0.05 else 0
    support, form = 0, None
    if note == "nothing entered":
        support = R.choice((40, 50, 75, 90, 100, 101, 120, 150, 200, 235.5, 300, 400)) if R.random() < 0.35 else 0
    elif note == "the website's default entered":
        support, form = R.choice((0, 50, 100, 101, 150, 250)), "default"
    elif note == "one entry for the year":
        support, form = R.choice((101, 110, 150, 250)), "year"
    else:
        got, low = R.randrange(1, 12), R.choice((0, 0, 40, 100))
        high = R.choice((101, 104, 110, 125, 160))
        months = set(R.sample(list(MONTHS), got))
        support, form = [high if m in months else low for m in MONTHS], "months" if note == "each month entered" else "received"
    return home("random", year, kids, wages, rent, pension, support, interest, place, note, form, student=R.random() < 0.08 and min(kids) >= 12, savings=R.choice((0, 0, 0, 500, 3500, 5000)) if R.random() < 0.3 else 0)


def near(year):
    """A family whose difference lies between $0 and $13, so that the minimum decides."""
    couple, kids, place, rent = shape()
    size, chittenden = 1 + couple + len(kids), place == "CHITTENDEN"
    note = R.choices(("near $10: no support", "near $10: support", "near $10: support, each month entered", "near $10: support, one entry for the year"), (40, 35, 15, 10))[0]
    support = 0 if note == "near $10: no support" else R.choice((60, 100, 101, 110, 150, 200))
    form = "months" if "each month" in note else "year" if "one entry" in note else None
    if form == "year":
        support = max(support, 101)
    base = home("near", year, kids, [0, 0] if couple else [0], rent, 0, support, 0, place, note, form)
    gap = L.D(R.choice(("0.40", "0.99", "2.50", "4", "7.25", "9", "9.50", "9.99", "10", "10.01", "10.75", "11", "12.60")))
    pension = L.cents(L.standard(size, rent, chittenden) - gap - max(L.D(str(support)) - 100, 0))
    if pension <= 0:
        return near(year)
    return home("near", year, kids, base["wages"], rent, float(pension * 12), support, 0, place, note, form, student=R.random() < 0.25 and min(kids) >= 12)


def named():
    out = []
    add = lambda name, *a, **k: out.append(home(name, *a, **k))  # noqa: E731
    one = [13]
    for y in (2025, 2026):
        add("$101 support, $610 pension, nothing entered", y, one, support=101, pension=7320)
        add("the same, the website's default entered", y, one, support=101, pension=7320, form="default")
    add("$611 pension, no support", 2026, one, pension=7332)
    varied = lambda months, high=101: [high if m in months else 0 for m in MONTHS]  # noqa: E731
    all_year = [True] * 12
    add("$611 pension, a parent share every month, entered for each month", 2026, one, pension=7332, form="months", facts=all_year)
    add("$611 pension, a parent share every month, entered for the year", 2026, one, pension=7332, form="year", facts=all_year)
    add("$611 pension, a parent share in January only, entered for January", 2026, one, pension=7332, form="january", facts=[True] + [False] * 11)
    add("$611 pension, a parent share in March only, every month entered", 2026, one, pension=7332, form="months", facts=[m == 3 for m in MONTHS])
    add("$101 support, $610 pension, no parent share in January, entered for January", 2026, one, support=101, pension=7320, form="january", facts=[False] + [True] * 11)
    add("$101 support, $610 pension, no parent share all year, entered for the year", 2026, one, support=101, pension=7320, form="year", facts=[False] * 12)
    add("$101 support, $610 pension, no parent share all year, entered for each month", 2026, one, support=101, pension=7320, form="months", facts=[False] * 12)
    add("$611 pension, a parent share in March only, a year's entry and March", 2026, one, pension=7332, form="year+march", facts=[m == 3 for m in MONTHS])
    uneven = [100.01] * 11 + [99.89]
    add("$611.50 pension, support of $100.01 for 11 months and $99.89 in December, nothing entered", 2026, [8], pension=7338, support=uneven, unsure=True)
    add("the same, each month entered", 2026, [8], pension=7338, support=uneven, form="months")
    add("$611.50 pension, support of $100 every month, nothing entered", 2026, [8], pension=7338, support=100)
    add("$101 support in three months, $611 pension, those months entered", 2026, one, pension=7332, support=varied((2, 5, 9)), form="received")
    add("$101 support in three months, $611 pension, nothing entered", 2026, one, pension=7332, support=varied((2, 5, 9)), unsure=True)
    for y in (2025, 2026):
        for s, p in ((99.99, 611), (100, 611), (100.01, 610.99), (101, 610)):
            add(f"support ${s:,.2f} a month, difference $9", y, one, support=s, pension=round(p * 12, 2))
    for gap in ("0.99", "1", "1.01", "9.99", "10", "10.01", "20.99", "21", "21.01"):
        for support in (0, 150):
            add(f"difference ${gap}, " + ("no support" if not support else "$150 support"), 2026, one, support=support, pension=float((620 - L.D(gap) - max(support - 100, 0)) * 12))
    for w in (349.99, 350, 350.01):
        add(f"wages ${w:,.2f} a month, $610 pension", 2026, one, [round(w * 12, 2)], pension=7320)
    add("wages $750 a month, $310.01 pension", 2026, one, [9000], pension=3720.12)
    add("wages $750 a month, $299.01 pension", 2026, one, [9000], pension=3588.12)
    add("wages $13,960 a year", 2026, one, [13960])
    add("wages $13,900 a year, two children, Chittenden, rent $1,100", 2026, [4, 7], [13900], 1100, place="CHITTENDEN")
    add("couple, one earner with $12,000, one child, rent $900", 2026, [6], [12000, 0], 900)
    add("couple, two earners with $9,000 and $6,000, two children, rent $900", 2026, [6, 9], [9000, 6000], 900)
    add("no income, two children, rent $900", 2026, [3, 8], rent=900)
    add("$610.50 pension, rent $309", 2026, one, rent=309, pension=7326)
    add("$599.50 pension, rent $309", 2026, one, rent=309, pension=7194)
    add("student parent, $611 pension", 2026, one, pension=7332, student=True)
    add("student parent, $610 pension, $101 support", 2026, one, pension=7320, support=101, student=True)
    add("$83 rent, $23.52 support, $85.63 interest, $412.77 pension: exactly $10", 2026, one, rent=83, support=23.52, interest=85.63 * 12, pension=412.77 * 12)
    add("$38 rent, $91.71 support, $109.31 interest, $365.77 pension: exactly $11", 2026, one, rent=38, support=91.71, interest=109.31 * 12, pension=365.77 * 12)
    add("$83 rent, $23.52 support, $85.63 interest, $407.77 pension: exactly $15", 2026, one, rent=83, support=23.52, interest=85.63 * 12, pension=407.77 * 12)
    add("single person of 35, $400 pension", 2026, [], pension=4800)
    add("a Texas family, $611 pension", 2026, one, pension=7332, place="TRAVIS", state="TX")
    return out


def neighbours(year):
    """Five other households, each with another entry."""
    base = lambda kind, **k: home(kind, year, [8], **k)  # noqa: E731
    return [
        base("the parent share entered for each month", pension=7332, form="months", facts=[True] * 12),
        base("the parent share entered for the year", pension=7332, form="year", facts=[True] * 12),
        base("the parent share entered for January", pension=7332, form="january", facts=[True] + [False] * 11),
        base("no parent share entered for the year", support=150, pension=6732, form="year", facts=[False] * 12),
        base("a Texas family", pension=7332, place="TRAVIS", state="TX"),
    ]


def all_homes():
    homes = named() + [draw(2025 + n % 2) for n in range(800)] + [near(2025 + n % 2) for n in range(240)]
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


if __name__ == "__main__":
    import collections

    H = all_homes()
    print(len(H), collections.Counter((h["note"], h["law"] > 0) for h in H if h["kind"] in ("random", "near")))
    for h in H:
        if h["kind"] not in ("random", "near"):
            print(f"{h['law']:>10,.2f} {h['year']} {h['kind']}")
