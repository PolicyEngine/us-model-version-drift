"""Made-up Alaska families and a hand rule. Imports nothing from the model.

The rule, from the state's papers:
- schedules: HHS median and the first percentages before October 31, 2019 (cents kept); the schedules
  of October 31, 2019, of 2023 and of December 1, 2026 (whole dollars);
- a certification runs twelve calendar months from the month of its date (since July 2017); thirteen if the
  date is after the first of a month and not before December 1, 2026; the renewal starts on the first of a month;
- before July 2017 each month's own income counts (changes above $200 are reported);
- during a certification a raise is not worked. A fall: October 2017 to March 2018 and since August 2019 only if it
  lasts more than three months; April 2018 to July 2019 any reported fall, and it then stays until the renewal;
- a child who is 17 at the certification counts through it, its wages don't (manual of October 2017; until 2017 through the month
  of the birthday, which no entry holds);
- a date before July 2017 can't be the date of a certification that still runs from July 2017 on, if pay changes: open.
A lasting fall counts from its first month, as on main and in both commits (the state: from the month after the report)."""
import math, random

HHS = {2015: 89082, 2016: 90307, 2017: 95967, 2018: 95784, 2019: 100165, 2020: 101825}
SMI = {"2019": {2: 5676, 3: 7011.56, 4: 8347, 5: 9682.61}, "2023": {2: 5897, 3: 7285, 4: 8673, 5: 10060}, "2026": {2: 7290, 3: 9006, 4: 10721, 5: 12436}}
OLD = [.01, .09, .18, .26, .35, .43, .52, .61, .73]
NEW = [.01, .14, .26, .38, .50, .62, .74]
half = lambda x: math.floor(x + .5 + 1e-9)
idx = lambda y, m: y * 12 + m - 1
ANY_FROM, LAST_FROM, ANY_AGAIN, LAST_AGAIN = idx(2017, 7), idx(2017, 10), idx(2018, 4), idx(2019, 8)


def schedule(y, m, d=1):
    return "2026" if (y, m) >= (2026, 12) else "2023" if y >= 2023 else "2019" if (y, m, d) >= (2019, 10, 31) else "hhs"


def table(s, size, year):
    """Median, band starts, limit, whole dollars."""
    if s == "hhs":
        median = HHS[year] * (.52 + .16 * (size - 1)) / 12
        return median, [median * t for t in OLD], median * .85
    median, bands, top = SMI[s][size], NEW if s == "2026" else OLD, 1.05 if s == "2026" else .85
    return median, [half(median * t) for t in bands], half(median * top)


def copay(s, size, year, income):
    _, bands, _ = table(s, size, year)
    amount = income * sum(income >= b for b in bands) / 100
    return amount if s == "hhs" else half(amount)


def certification(date, i):
    """First month, months and day of the certification that holds month i."""
    y, m, d = date
    a = idx(y, m); length = 13 if d > 1 and (y, m) >= (2026, 12) else 12
    while i >= a + length: a, length, d = a + length, 12, 1
    return a, length, d


def law(h):
    """Yearly aid, or None where the entries don't settle it."""
    if h["date"] is None or h.get("older") == "child" and h["year"] <= 2017: return None
    total = 0
    for m in range(1, 13):
        i = idx(h["year"], m)
        date = h["renewed"] if h.get("renewed") and i >= idx(*h["renewed"][:2]) else h["date"]
        a, length, d = certification(date, i)
        if a < ANY_FROM <= i and h.get("months"): return None
        s = schedule(a // 12, a % 12 + 1, d)
        size = h["parents"] + len(h["kids"]) + (1 if h.get("older") == "child" and (a // 12 < h["year"] or h["older_age"] < 18) else 0)
        base = income(h, a); held = base
        if a < ANY_FROM: held = income(h, i)
        else:
            for t in range(a, i + 1):
                if LAST_FROM <= t < ANY_AGAIN or t >= LAST_AGAIN:
                    for b in range(max(a, t - 3), t + 1): held = min(held, max(income(h, j) for j in range(b, b + 4)))
                elif t >= ANY_FROM: held = min(held, income(h, t))
        top = table(s, size, h["year"])[2]
        now = table(schedule(h["year"], m), size, h["year"])[2] if schedule(h["year"], m) == "2026" else top
        ok = base <= top and income(h, i) <= (now if i > a else top)
        total += max(0, h["bill"] - copay(s, size, h["year"], held)) if ok else 0
    return round(total, 2)


def income(h, i):
    y, m = i // 12, i % 12 + 1
    if h.get("months"): return h["months"].get(i, h["pay"])
    return h["wages"][y - h["year"] + 1] / 12 if y <= h["year"] else h["wages"][1] / 12


def draw(year, n, seed, special):
    r = random.Random(seed); out = []
    while len(out) < n:
        parents, kids = r.choice([1, 1, 1, 2]), r.choice([[4], [4], [8], [4, 8], [4, 10], [3, 7]])
        size = parents + len(kids)
        top = table("hhs" if year < 2020 else "2019" if year < 2023 else "2023", size, year)[2]
        pay = r.randrange(1500, int(min(top, 6500)) - 150, 50)
        h = {"year": year, "parents": parents, "kids": kids, "bill": 800 if len(kids) == 1 and kids[0] < 6 else 700 if len(kids) == 1 else 1500,
             "wages": [pay * 12, int(pay * r.choice([1, 1, 1.02, 1.04, 1.1, .8, .9])) * 12], "relative": None}
        if special:                       # pay by month, with one fall of one to six months
            start, long = r.randrange(2, 9), r.choice([1, 1, 2, 2, 3, 3, 4, 5, 6])
            long = min(long, 11 - start + 1)
            low = r.choice([500, 1000, pay // 2])
            h["pay"] = pay; h["months"] = {idx(year, m): low for m in range(start, start + long)}
            h["date"] = (year, 1, 1) if r.random() < .5 else (year - 1, r.randrange(start, 13), 1)
            if h["date"][0] < year and h["date"][1] <= start + long + 1: h["date"] = (year, 1, 1)
            if year == 2015: h["date"] = (2015, 1, 1)
            if year == 2018 and h["date"][0] == 2017: h["date"] = (2017, max(h["date"][1], 7), 1)
            if year == 2017:              # a certification of January to June, or one of twelve months from July
                h["date"] = r.choice([(2017, 1, 1), (2017, 7, 1)])
                start = r.randrange(2, 6) if h["date"][1] == 1 else r.randrange(8, 11)
                h["months"] = {idx(year, m): low for m in range(start, start + min(long, (7 if h["date"][1] == 1 else 12) - start))}
        else:
            u = r.random(); day = 1 if r.random() < 2 / 3 else r.randrange(2, 28)
            m = r.randrange(1, 13)
            h["date"] = None if u < .3 else (year - 1, m, day) if u < .7 else (year - 2, m, day)
            if h["date"] and r.random() < .3 and h["date"][0] == year - 1: h["date"] = (year, 1, day)
            h["relative"] = r.choice([None, None, None, "grandparent"]) if h["date"] else None
        out.append(h)
    return out


def late_dates(year, n, seed):
    """2027 and 2028: dates since November 2026, on any day, and pay that changes at New Year or in a month."""
    r = random.Random(seed); out = []
    while len(out) < n:
        size_kids = r.choice([[4], [4, 8]]); parents = r.choice([1, 1, 2]); size = parents + len(size_kids)
        pay = r.randrange(2000, 5000, 50); after = int(pay * r.choice([1, 1.1, 1.25, .8]))
        y, m = r.choice([(2026, 11), (2026, 12), (2026, 12), (2027, r.randrange(1, 13))]) if year == 2028 else (2026, r.choice([11, 12, 12]))
        day = r.choice([1, 2, 15, 28])
        change = idx(year, r.choice([1, 1, 1, 4, 7, 10]))
        months = {i: (pay if i < change else after) for i in range(idx(year - 1, 1), idx(year + 1, 1))}
        out.append({"year": year, "parents": parents, "kids": size_kids, "bill": 800 if len(size_kids) == 1 else 1500, "pay": after, "months": months,
                    "date": (y, m, day), "relative": None})
    return out


def older_children(year, n, seed):
    """A child of 17 at the certification who turns 18, or the parent's sister with the same entries."""
    r = random.Random(seed); out = []
    for k in range(n):
        pay = r.randrange(2000, 4600, 50)
        out.append({"year": year, "parents": 1, "kids": [4], "bill": 800, "wages": [pay * 12, pay * 12], "relative": None,
                    "date": (year - 1, r.randrange(2, 12), 1), "older": "sister" if k % 5 == 4 else "child", "older_age": 18, "older_wage": r.choice([0, 0, 6000])})
    return out


def sets():
    out = {}
    for y in (2025, 2026): out[f"{y} ordinary"] = draw(y, 240, y, False)
    for y in (2025, 2026): out[f"{y} short or lasting fall"] = draw(y, 90, y + 1, True)
    for y in (2025, 2026): out[f"{y} older child"] = older_children(y, 20, y)
    for y in (2015, 2016, 2017, 2018, 2019, 2020): out[f"{y} fall"] = draw(y, 60, y, True)
    for y in (2016, 2017, 2018, 2019): out[f"{y} ordinary"] = draw(y, 40, y + 7, False)
    out["2017 older child"] = older_children(2017, 15, 17); out["2018 older child"] = older_children(2018, 20, 18)
    out["2027 date since November 2026"] = late_dates(2027, 80, 27); out["2028 date since November 2026"] = late_dates(2028, 120, 28)
    return out


def named():
    """(what, home, main, a3d67f5c60, by law)"""
    one = lambda y, date, months, pay=4000: {"year": y, "parents": 1, "kids": [4], "bill": 800, "pay": pay, "months": months, "date": date, "relative": None}
    dip = lambda y, *ms: {idx(y, m): 500 for m in ms}
    turn = {i: 4000 if i < idx(2028, 1) else 5000 for i in range(idx(2027, 1), idx(2029, 1))}
    july = {i: 4000 if i < idx(2028, 7) else 5000 for i in range(idx(2027, 1), idx(2029, 1))}
    raise27 = {i: 4000 if i < idx(2027, 1) else 5000 for i in range(idx(2026, 12), idx(2028, 1))}
    rows = [(f"$500 in February {y} alone", one(y, (y, 1, 1), dip(y, 2)), *a) for y, a in
            ((2015, (5630, 5280, 5630)), (2016, (5630, 5280, 5630)), (2018, (5630, 5280, 5280)), (2019, (6075, 5760, 9225)), (2020, (6075, 5760, 5760)), (2025, (6075, 5760, 5760)), (2026, (6075, 5760, 5760)))]
    rows += [("$500 in May 2019 alone", one(2019, (2019, 1, 1), dip(2019, 5)), 6075, 5760, 8280), ("$500 in September 2019 alone", one(2019, (2019, 1, 1), dip(2019, 9)), 6075, 5760, 5760), ("$500 in May 2018 alone", one(2018, (2018, 1, 1), dip(2018, 5)), 5630, 5280, 8080)]
    rows += [(f"date {d[0]}-{d[1]:02d}-{d[2]:02d}, raise in January 2028", one(2028, d, turn, 5000), *a) for d, a in
             (((2026, 11, 30), (4200, 7000, 7000)), ((2026, 12, 1), (6000, 7100, 7100)), ((2026, 12, 2), (6000, 7100, 6000)), ((2026, 12, 15), (6000, 7100, 6000)))]
    rows += [(f"date 2027-06-{d:02d}, raise in July 2028", one(2028, (2027, 6, d), july, 5000), *a) for d, a in ((1, (6600, 7200, 7200)), (15, (6600, 7200, 6600)))]
    rows += [(f"date 2026-12-{d:02d}, raise in January 2027", one(2027, (2026, 12, d), raise27, 5000), *a) for d, a in ((1, (7100, 7100, 7100)), (15, (7100, 7100, 7200)))]
    lim = lambda y0, y1: {"year": 2027, "parents": 1, "kids": [4], "bill": 800, "wages": [y0 * 12, y1 * 12], "relative": None}
    rows += [("limit $5,012, date of November 1, 2025", {**lim(5012, 5012), "date": (2025, 11, 1)}, 4188, 4488, 4488), ("limit $5,012.01", {**lim(5012.01, 5012.01), "date": (2025, 11, 1)}, 0, 998, 998),
             ("limit $7,655 in 2027, date of March 1, 2026", {**lim(4900, 7655), "date": (2026, 3, 1)}, 718, 3358, 3358), ("limit $7,655.01", {**lim(4900, 7655.01), "date": (2026, 3, 1)}, 0, 0, 0)]
    return rows


if __name__ == "__main__":
    for what, h, main, before, due in named(): print(what, "| by law", law(h), "" if abs(law(h) - due) < .5 else f"EXPECTED {due}")
    for k, v in sets().items(): print(k, len(v), "with a lawful amount", sum(law(h) is not None for h in v))
