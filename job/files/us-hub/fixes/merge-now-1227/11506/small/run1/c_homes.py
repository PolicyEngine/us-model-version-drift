"""Made-up South Carolina homes: ordinary ones first. Every child has true weekly hours and a true weekly price; the entries show them in different ways."""
import random


def kid(age, daily, days, price, protective=False):
    return dict(age=age, daily=daily, days=days, hours=daily * days, price=price, protective=protective, e={}, own=False)


def enter(r, k, way):
    """What the home types about one child's schedule."""
    d, n = k["daily"], k["days"]
    if way == "weekly hours":
        k["e"] = {"childcare_hours_per_week": k["hours"]}
    elif way == "days a week":
        k["e"] = {"childcare_hours_per_day": d, "childcare_days_per_week": n}
    elif way == "days a month, four weeks":
        k["e"] = {"childcare_hours_per_day": d, "childcare_attending_days_per_month": 4 * n}
    elif way == "days a month, average":
        k["e"] = {"childcare_hours_per_day": d, "childcare_attending_days_per_month": int(n * 52 / 12 + 0.5)}
    elif way == "days a month, attended":
        k["e"] = {"childcare_hours_per_day": d, "childcare_attending_days_per_month": max(int(n * 52 / 12 + 0.5) - r.choice([1, 2]), 1)}
    elif way == "days a month, no fixed week":
        m = r.randint(2, 22); k["hours"] = d * m * 12 / 52
        k["e"] = {"childcare_hours_per_day": d, "childcare_attending_days_per_month": m}
    elif way == "days only":
        k["e"] = {"childcare_days_per_week": n}


def young(r):
    daily = r.choice([4, 5, 6, 7, 8, 8, 8, 9, 9, 10]); days = r.choice([2, 3, 3, 4, 5, 5, 5, 5, 5])
    h = daily * days
    return kid(r.randint(0, 4), daily, days, r.randrange(80, 301, 5) if h >= 25 else r.randrange(50, 181, 5))


def pupil(r):
    return kid(r.randint(6, 12), r.choice([2, 2, 2.5, 3, 3, 4]), r.choice([2, 3, 4, 5, 5, 5, 5]), r.randrange(30, 111, 5))


KINDS = ("one young child", "one young child", "one pupil", "young child and pupil", "young child and pupil", "two young children", "two young children", "three children")
WAYS = ["weekly hours"] * 8 + ["days a week"] * 6 + ["days a month, four weeks", "days a month, average", "days a month, attended", "days a month, no fixed week"] + ["days only", "nothing"]
BILLS = ["family"] * 13 + ["each child"] * 4 + ["both"] * 3


def make(r, n, year, group="ordinary"):
    kind, way, bill = KINDS[n % len(KINDS)], r.choice(WAYS), r.choice(BILLS)
    kids = {"one young child": lambda: [young(r)], "one pupil": lambda: [pupil(r)], "young child and pupil": lambda: [young(r), pupil(r)], "two young children": lambda: [young(r), young(r)], "three children": lambda: [young(r), young(r), pupil(r)]}[kind]()
    two = r.random() < 0.45
    size = len(kids) + 1 + two
    top = {2: 56000, 3: 69000, 4: 82000, 5: 94000}[size]
    income = r.randrange(9000, top, 250) + 7
    parents = [(income, r.choice([20, 25, 30, 35, 40, 40]))]
    if two:
        a = income * r.choice([4, 5, 6]) // 10; parents = [(a, r.choice([20, 30, 40])), (income - a, r.choice([15, 20, 30, 40]))]
    home = dict(group=group, kind=kind, way=way, bill=bill, year=year, geo=r.choice(["URBAN", "RURAL"]), parents=parents, kids=kids, tanf=False)
    if group == "special":
        k = ("in TANF", "protective services", "brother or sister of 14", "one child without hours", "parent below 15 hours", "one child's bill only")[n % 6]
        home["kind"] = k
        if k == "in TANF":
            home["tanf"] = True; home["parents"] = [(r.randrange(2000, 9000, 250), 20)]
        elif k == "protective services":
            kids[0]["protective"] = True
        elif k == "brother or sister of 14":
            home["kids"] = kids = [young(r), kid(14, 4, 5, r.randrange(30, 111, 5))]; home["parents"] = parents[:1]
        elif k == "one child without hours":
            home["kids"] = kids = [young(r), pupil(r), young(r)]; home["parents"] = parents[:1]
        elif k == "parent below 15 hours":
            home["parents"] = [(parents[0][0], 8)]
        elif k == "one child's bill only":
            home["kids"] = kids = [young(r), pupil(r)]; home["parents"] = parents[:1]
        if len(home["kids"]) + 1 >= 3 and k != "in TANF":
            home["parents"] = [(min(home["parents"][0][0], 60007), home["parents"][0][1])]
    for i, k in enumerate(home["kids"]):
        w = way
        if home["kind"] == "one child without hours":
            w = "days only" if i == 2 else "weekly hours" if way == "days only" or way == "nothing" else way
        enter(r, k, w)
        k["own"] = i == 0 if home["kind"] == "one child's bill only" else bill != "family"
    if home["kind"] == "one child's bill only":
        home["bill"] = "both"
    return home


def grid():
    out = []
    for geo in ("URBAN", "RURAL"):
        for x in range(80, 301, 10):
            for y in range(30, 111, 10):
                a, b = kid(4, 8, 5, x), kid(8, 2, 5, y)
                a["e"], b["e"] = {"childcare_hours_per_week": 40}, {"childcare_hours_per_week": 10}
                out.append(dict(group="grid", kind=f"{geo.lower()} price pair", way="weekly hours", bill="family", year=2026, geo=geo, parents=[(21000, 30), (21000, 30)], kids=[a, b], tanf=False))
    return out


def one(entries, year=2026, income=24000, age=1, price=None, bill=12000, own=None, parents=None, kids=None, name=""):
    k = kid(age, 0, 0, (bill or 0) / 52); k["e"] = entries
    if own is not None:
        k["own"], k["price"] = True, own / 52
    return dict(group="limit", kind=name, way="", bill="each child" if bill is None else "family", year=year, geo="URBAN", parents=parents or [(income, 20)], kids=kids or [k], tanf=False, total=bill)


def limits():
    W, D, N, M = "childcare_hours_per_week", "childcare_hours_per_day", "childcare_days_per_week", "childcare_attending_days_per_month"
    out = [one({W: h}, name=f"{h} weekly hours") for h in (10, 14, 14.49, 14.5, 14.99, 15, 15.01, 16, 24.99, 25, 40)]
    out += [one({D: d, N: n}, name=f"{d} hours on {n} days a week") for d, n in ((3, 5), (2.99, 5), (5, 3), (4.99, 3), (7, 2), (7.5, 2), (5, 5), (4.99, 5), (2, 5))]
    out += [one({D: d, M: m}, name=f"{d} hours on {m} days a month") for d, m in ((3, 20), (2.99, 20), (3, 19), (3, 21), (3, 22), (2.9, 23), (7, 10), (6.5, 10), (6.49, 10), (7.5, 10), (3.5, 19), (8, 2), (8, 1), (8, 8), (8, 7), (7.5, 8), (7.49, 8), (4, 16), (3.75, 16), (3.74, 16), (4, 15), (5, 20), (4.99, 20), (5, 19), (8, 12), (8, 13), (8, 20), (8, 17))]
    out += [one({N: 5}, name="5 days a week, no hours"), one({M: 20}, name="20 days a month, no hours"), one({}, name="nothing about care")]

    def two(name, income, a, b, bill, parents):
        ks = []
        for age, hours, cost, own in (a, b):
            k = kid(age, 0, 0, cost / 52); k["e"], k["own"], k["hours"] = {W: hours}, own, hours; ks.append(k)
        return one({}, income=income, bill=bill, kids=ks, parents=parents, name=name)
    p = lambda total, n: [(total / n, 20)] * n
    out += [
        two("couple 42,000, 40 and 10 hours, a bill for each", 0, (4, 40, 9000, True), (8, 10, 2400, True), 11400, p(42000, 2)),
        two("couple 42,000, 40 and 10 hours, one family bill of 11,400", 0, (4, 40, 9000, False), (8, 10, 2400, False), 11400, p(42000, 2)),
        two("parent 42,000, 30 and 10 hours, a bill for each", 0, (3, 30, 9600, True), (1, 10, 3600, True), 13200, p(42000, 1)),
        two("parent 42,000, 30 and 10 hours, one family bill of 13,200", 0, (3, 30, 9600, False), (1, 10, 3600, False), 13200, p(42000, 1)),
        two("parent 24,000, 40 and 40 hours, a bill for each", 0, (4, 40, 14400, True), (1, 40, 4800, True), 19200, p(24000, 1)),
        two("parent 24,000, 40 and 40 hours, one family bill of 19,200", 0, (4, 40, 14400, False), (1, 40, 4800, False), 19200, p(24000, 1)),
        two("couple 60,000, 40 and 40 hours, one family bill of 20,000", 0, (1, 40, 10500, False), (4, 40, 9500, False), 20000, p(60000, 2)),
        one({W: 30}, bill=None, own=6000, name="30 hours, 6,000 entered only for the child"),
        one({W: 30}, income=40000, age=4, bill=9600, name="parent 40,000, child of 4, 30 hours, bill of 9,600"),
        one({W: 40}, own=0, name="40 hours, the child's own bill typed as 0"),
    ]
    return out


def all_homes():
    r = random.Random(11506); out = []
    for n in range(720):
        out.append(make(r, n // 2, 2025 + n % 2))
    for n in range(240):
        out.append(make(r, n // 2, 2025 + n % 2, "special"))
    out += grid()
    for i, h in enumerate(out):
        h["id"] = i
    return out
