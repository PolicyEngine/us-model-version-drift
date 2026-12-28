"""Made-up homes for California's Working Disabled Program and a hand rule in exact fractions, without the model. law(home) = lawful months a year."""
import random
from fractions import Fraction as Q
# SSI rate for one and two; state supplement for one, two and a minor at home; poverty line for one and two; student deduction a month and a year.
Y = {2025: (967, 1450, Q("239.94"), Q("607.83"), Q("97.27"), 15650, 21150, 2350, 9460),
     2026: (994, 1491, Q("239.94"), Q("607.83"), Q("97.27"), 15960, 21640, 2410, 9730)}
q = lambda x: Q(str(x))


def by_month(pay):
    """Twelve months of pay: an entry for the year is twelve equal parts."""
    return [q(x) for x in pay] if isinstance(pay, list) else [q(pay) / 12] * 12


def countable(earned, other):
    """$20 off other income first, the rest of it and $65 off pay, then half of the pay."""
    left = max(Q(0), 20 - other)
    return max(Q(0), other - 20) + max(Q(0), earned - left - 65) / 2


def months(h):
    """For each month: does the worker pass both tests?"""
    one, two, s1, s2, sm, p1, p2, cap, capyear = Y[h["year"]]; w = h["worker"]
    pay = by_month(w["pay"]); own = q(w.get("pension", 0)) / 12
    at_home = bool(h["parents"]); minor = w["age"] < 18 and at_home; child = minor or (at_home and w["student"] and w["age"] < 22)
    partner = by_month(h["spouse"]["pay"]) if h["spouse"] else [Q(0)] * 12; parents = [sum(x) for x in zip(*(by_month(p["pay"]) for p in h["parents"]))] if at_home else [Q(0)] * 12
    diff, used, out = two - one, Q(0), []
    for m in range(12):
        off = min(q(cap), pay[m], capyear - used) if child and w["student"] else Q(0); used += off
        spouse = max(Q(0), partner[m] - diff * h["kids"]); counts = spouse > diff        # what is left of a spouse's pay after the children's allocations
        other = own
        if minor: other += max(Q(0), countable(max(Q(0), parents[m] - diff * h["siblings"]), Q(0)) - (two if len(h["parents"]) > 1 else one))
        joint = spouse if counts else Q(0)
        a = countable(max(Q(0), pay[m] - off) + joint, other); limit = Q(5, 2) * (p2 if counts else p1) / 12
        rounded = (a + Q(1, 2)).__floor__()
        first = a < limit if child else (rounded < limit or a < limit and limit * 100 % 100 != 0)       # only an adult's worksheet rounds to the dollar
        second = countable(joint, other) < (two + s2 if counts else one + (sm if minor else s1))
        out.append(first and second)
    return out


def law(h):
    """Lawful months: from the first paid month on; under 19, a month that passes keeps the rest up to the month of the 19th birthday."""
    w, passes = h["worker"], months(h); pay = by_month(w["pay"]); ages = w.get("ages") or [w["age"]] * 12
    start = next((m for m in range(12) if pay[m] > 0), 12); n, kept = 0, False
    for m in range(start, 12):
        if kept and ages[m - 1] >= 19: kept = False          # the month before was already 19, so this is after the birthday month
        if passes[m] and ages[m] < 19: kept = True
        n += passes[m] or kept
    return n


def home(year, kind, id, age, pay, student=False, spouse=None, kids=0, parents=(), siblings=0, grandparent=False, how="wages", **more):
    return {"year": year, "kind": kind, "id": id, "worker": {"age": age, "pay": pay, "student": student, **more}, "spouse": None if spouse is None else {"age": 44, "pay": spouse},
            "kids": kids, "parents": [{"age": 47 + i, "pay": p} for i, p in enumerate(parents)], "siblings": siblings, "grandparent": grandparent, "how": how}


def adults(year, n=300):
    r = random.Random(13550 + year); out = []; money = lambda a, b: r.choice([r.randrange(a, b, 100), round(r.uniform(a, b), 2)])
    for i in range(n):
        k = r.choices(["adult alone", "one parent, one or two children", "couple", "couple with children", "parent with a grandparent at home"], [20, 30, 18, 22, 10])[0]
        more = {}
        if r.random() < .25: more["ssdi"] = r.randrange(6000, 20000, 60)
        if r.random() < .1: more["pension"] = r.randrange(120, 9000, 60)
        sp = r.choice([0, money(4000, 85000), money(20000, 70000), money(20000, 70000)]) if "couple" in k else None
        out.append(home(year, k, f"a{i}", r.randint(23, 63), money(5000, 100000), spouse=sp, kids=r.choice([1, 2]) if "child" in k or "grandparent" in k else 0, grandparent="grandparent" in k, **more))
    return out


def young(year, n=120):
    r = random.Random(23550 + year); out = []
    for i in range(n):
        age = r.choice([16, 17, 17, 18, 18, 19, 20, 21]); ps = [r.randrange(12000, 90000, 100) for _ in range(r.choice([1, 2]))]
        k = "worker of 16 or 17 in school, parents at home" if age < 18 else "student of 18, birthday not entered" if age == 18 else "student of 19 to 21, parents at home"
        out.append(home(year, k, f"y{i}", age, r.randrange(3000, 40000 if r.random() < .6 else 115000, 100), True, parents=ps, siblings=r.choice([0, 0, 1, 2])))
    return out


def unnamed(year, n=60):
    """Nobody says whose child the worker is: no count of own children, no parent ids."""
    r = random.Random(53550 + year); top = LIMITS[year][4]
    return [home(year, "worker of 16 or 17, parents not named", f"u{i}", r.choice([16, 17]), r.randrange(3000, 60000, 100) if i % 2 else r.randrange(top - 10000, top + 25000, 100), True, parents=[r.randrange(12000, 90000, 100) for _ in range(r.choice([1, 2]))], how="unnamed") for i in range(n)]


def yearly(year, n=80):
    """The year's pay of a spouse or parent stands only in ssi_earned_income."""
    r = random.Random(33550 + year); out = [home(year, "couple, spouse's pay entered only as ssi_earned_income", "named", 35, 30000, spouse=60000, how="year")]
    for i in range(n):
        if r.random() < .7: out.append(home(year, out[0]["kind"], f"e{i}", r.randint(23, 63), r.randrange(6000, 70000, 100), spouse=r.randrange(3000, 90000, 100), kids=r.choice([0, 0, 1, 2]), how="year"))
        else: out.append(home(year, "worker of 16 or 17, parent's pay entered only as ssi_earned_income", f"e{i}", r.choice([16, 17]), r.randrange(3000, 30000, 100), True, parents=[r.randrange(12000, 90000, 100) for _ in range(r.choice([1, 2]))], siblings=r.choice([0, 1]), how="year"))
    return out


def monthly(year, n=80):
    r = random.Random(43550 + year); out = []
    for i in range(n):
        low, high = r.randrange(1000, 4000, 10), r.randrange(5000, 14000, 10); g = r.randint(1, 11); pay = [low] * g + [high] * (12 - g); r.shuffle(pay)
        k = r.choice(["adult alone, pay changes", "couple, spouse's pay changes", "adult alone, first job starts during the year"])
        if k.startswith("couple"): out.append(home(year, k, f"m{i}", 40, [2500] * 12, spouse=pay, kids=r.choice([0, 1]), how="month"))
        elif "first" in k: s = r.randint(2, 12); out.append(home(year, k, f"m{i}", 25, [0] * (s - 1) + [low] * (13 - s), how="month"))
        else: out.append(home(year, k, f"m{i}", 40, pay, how="month"))
    for i in range(24):      # six or seven good months, with a good and a bad January
        g, first = 6 + i % 2, i % 4 < 2; low, high = r.randrange(1000, 3500, 10), r.randrange(8000, 14000, 10); rest = [low] * (g - first) + [high] * (12 - g - (not first)); r.shuffle(rest); pay = [low if first else high] + rest
        out.append(home(year, "six or seven good months", f"s{i}", 40, [2500] * 12, spouse=pay, how="month") if i % 3 == 0 else home(year, "six or seven good months", f"s{i}", 40, pay, how="month"))
    return out


LIMITS = {2025: (60000, 78000, 85000, 88729.99, 88730, 95000, 107469.99, 107470, 112000), 2026: (60000, 79000, 85000, 90549.99, 90550, 95000, 109739.99, 109740, 115000)}
turning = lambda old, m: [old] * (m - 1) + [old + 1] * (13 - m)


def birthdays(year):
    """Monthly ages entered: 19th birthday in each month at nine amounts of pay; the 18th and the 20th as the year on either side; nobody's birthday (13)."""
    out = [home(year, f"student who turns 19 in {'January to May' if m < 6 else 'June' if m == 6 else 'July to December'}" if m < 13 else "student who stays 18", f"b{m}-{w}", 18, w, True, parents=[21600], ages=turning(18, m)) for m in range(1, 14) for w in LIMITS[year]]
    return out + [home(year, f"student who turns {old + 1}", f"b{old}-{m}", old, 95000, True, parents=[21600], ages=turning(old, m)) for old in (17, 19) for m in range(1, 13)]


def blank(year): return [home(year, "student of 18, birthday not entered", f"n{w}", 18, w, True, parents=[21600]) for w in LIMITS[year]] + [home(year, "student of 19, birthday not entered", f"o{w}", 19, w, True, parents=[21600]) for w in LIMITS[year]]


# ---- Pay that changes from month to month. "pay" is the true pay; "wages" what is entered for the year if it isn't the sum; "blank" the months left out of the monthly entries.
def uneven(year, n=550, ages=False):
    """Drawn workers with uneven months. Every amount adds up to the year's wages; a paid January is $0.51 or more ($2 or more if the total is rounded)."""
    r = random.Random((73550 if ages else 63550) + year); out = []
    def pay(whole):
        lo, hi = r.randrange(300, 5000, 10), r.randrange(5000, 14000, 10); g = r.randint(0, 11); rest = [lo] * g + [hi] * (11 - g); r.shuffle(rest)
        if r.random() < .3: rest = [round(x * r.uniform(.7, 1.3), 2) for x in rest]
        if r.random() < .15: k = r.randint(1, 10); rest = [0] * k + rest[k:]
        small = r.choice([1, 2, 5, 11.99, 12, 12.01, 20]) if not whole else r.choice([2, 5, 11.99, 12, 12.01, 20])
        return [r.choices([0, small, lo, hi], [25, 30, 25, 20])[0]] + rest
    for i in range(n):
        whole = r.random() < .15; age = r.choice([16, 17, 18, 18]) if ages or r.random() < .35 else r.randint(19, 64); mine = pay(whole); more = {}
        if whole: more["wages"] = float(Q(sum(q(x) for x in mine) + Q(1, 2)).__floor__())
        if ages: b = r.randint(1, 13); more["ages"] = turning(age, b) if age == 18 else [age] * 12
        if age < 19: h = home(year, "worker of 16 to 18, pay changes", f"v{i}", age, mine, r.random() < .5, parents=[r.choice([0, r.randrange(12000, 60000, 100), pay(False)])], siblings=r.choice([0, 0, 1]), how="month", **more)
        elif r.random() < .4: h = home(year, "couple, pay of both changes", f"v{i}", age, mine, spouse=pay(False), kids=r.choice([0, 0, 1]), how="month", **more)
        else: h = home(year, "adult alone, pay changes from month to month", f"v{i}", age, mine, how="month", **more)
        out.append(h)
    return out


def uneven_ages(year): return uneven(year, 100, True)


def limits(year):
    """January's pay at the limits and a cent on either side, for the workers of 17 and 35 of the household note."""
    top = 7000; out = []
    for j in (0, .49, .5, .51, 1, 11.99, 12, 12.01):
        out.append(home(year, f"worker of 17 out of school, January pay {'0' if not j else 'up to 50 cents' if j <= .5 else 'above 50 cents'}", f"l17-{j}", 17, [j] + [top] * 11, False, parents=[0], how="month"))
        out.append(home(year, f"worker of 35, January pay {'0' if not j else 'up to 50 cents' if j <= .5 else 'above 50 cents'}", f"l35-{j}", 35, [j] + [2000] * 6 + [9000] * 5, how="month"))
    return out


def zero(year, n=60):
    """The spouse's pay is entered as zero for the year, the worker's by month."""
    r = random.Random(83550 + year); out = []
    for i in range(n):
        g = 7 if i % 3 else r.randint(4, 10); lo, hi = r.randrange(500, 5000, 10), r.randrange(8000, 14000, 10); rest = [lo] * (g - 1) + [hi] * (12 - g); r.shuffle(rest)
        out.append(home(year, "worker paid by month, spouse's pay entered as zero for the year", f"z{i}", r.randint(23, 63), [lo] + rest, spouse=0, how="zero"))
    return out


def once(year, n=60):
    """monthly_age entered once for the year."""
    r = random.Random(93550 + year); out = []
    for i in range(n):
        age = [16, 17, 18, 19][i % 4] if i < 24 else r.randint(20, 64); g = r.randint(1, 11); lo, hi = r.randrange(500, 5000, 10), r.randrange(8000, 14000, 10)
        out.append(home(year, "monthly age entered once for the year, " + ("16 to 18" if age < 19 else "19 to 64"), f"o{i}", age, [lo] * g + [hi] * (12 - g), False, how="month", once=True))
    return out


def no_year(year, n=30):
    """Monthly ages of 16 to 18, no age for the year (the model then takes 40)."""
    r = random.Random(94550 + year); out = []
    for i in range(n):
        g = r.randint(1, 11); lo, hi = r.randrange(500, 5000, 10), r.randrange(8000, 14000, 10); age = r.choice([16, 17, 18])
        out.append(home(year, "monthly ages without an age for the year", f"q{i}", age, [lo] * g + [hi] * (12 - g), False, how="month", ages=[age] * 12, no_year=True))
    return out


def partial(year, n=60):
    """Entries that don't add up. blank: only the last months are entered, the rest of the wages came before. rate: a job that starts late, with a whole year's pay entered as wages."""
    r = random.Random(95550 + year); out = []
    for i in range(n):
        if i % 2:
            k = r.randint(2, 8); lo, hi = r.randrange(500, 5000, 10), r.randrange(5000, 12000, 10); pay = [lo] * (12 - k) + [hi] * k
            out.append(home(year, "only the last months entered by month", f"p{i}", r.randint(23, 63), pay, how="month", blank=12 - k))
        else:
            s = r.randint(3, 11); m = r.randrange(800, 5000, 10)
            out.append(home(year, "first job during the year, twelve months of pay entered as wages", f"p{i}", r.randint(23, 63), [0] * (s - 1) + [m] * (13 - s), how="month", wages=12 * m))
    return out


def rounded(year, n=40):
    """Months entered in whole dollars, January unpaid; the year's wages exact for one half, in whole dollars too for the other."""
    r = random.Random(96550 + year); out = []
    for i in range(n):
        s = r.randint(2, 8); m = round(r.uniform(1500, 5000), 2); true = [0] * (s - 1) + [m] * (13 - s)
        total = sum(q(x) for x in true); total = (total + Q(1, 2)).__floor__() if i % 2 else total
        out.append(home(year, "January unpaid, months rounded to whole dollars, wages " + ("too" if i % 2 else "in cents"), f"r{i}", r.randint(19, 63), true, how="month", rounded=True, wages=float(total)))
    return out



if __name__ == "__main__":
    A = lambda name, got, want: print("ok " if got == want else "WRONG", name, got, want)
    H = lambda *a, **k: law(home(2026, "", "", *a, **k)); S = dict(student=True, parents=[21600])
    A("parent 30,000", H(45, 30000, kids=2), 12); A("80,807.99", H(45, 80807.99), 12); A("80,808", H(45, 80808), 0)
    A("couple 30/20", H(45, 30000, spouse=20000), 12); A("couple 30/60", H(45, 30000, spouse=60000), 0); A("couple 30/51", H(35, 30000, spouse=51000), 12)
    A("17, 60,000, parent 48,600", H(17, 60000, True, parents=[48600]), 12); A("17, 6,000, parent 53,000", H(17, 6000, True, parents=[53000]), 0)
    A("student 21 80,812 in 2025", law(home(2025, "", "", 21, 80812, True, parents=[20000])), 4); A("student 20 80,819.99", H(20, 80819.99, **S), 12); A("student 20 80,820", H(20, 80820, **S), 5)
    for m, want in ((1, 4), (2, 4), (5, 5), (6, 6), (7, 7), (12, 12), (13, 12)): A(f"95,000, 19 in month {m}", H(18, 95000, ages=turning(18, m), **S), want)
    A("90,000 in December", H(35, [0] * 11 + [90000]), 0); A("2,000 from August", H(35, [0] * 7 + [2000] * 5), 5); A("ten good months of a spouse", H(45, [2500] * 12, spouse=[14000] * 2 + [3200] * 10), 10)
    A("109,739.99", H(18, 109739.99, **S), 12); A("109,740", H(18, 109740, **S), 0)
    A("2025 107,469.99", law(home(2025, "", "", 18, 107469.99, True, parents=[21600])), 12); A("2025 107,470", law(home(2025, "", "", 18, 107470, True, parents=[21600])), 0)
    A("17, $1 in January", H(17, [1] + [7000] * 11, parents=[0]), 12); A("17, unpaid January", H(17, [0] + [7000] * 11, parents=[0]), 0); A("35, seven months", H(35, [1] + [2000] * 6 + [9000] * 5), 7)
    A("40, three months", H(40, [2000] * 3 + [9000] * 9), 3); A("35, spouse without pay", H(35, [2000] * 7 + [9000] * 5, spouse=0), 7); A("40, November and December", H(40, [2000] * 10 + [9000] * 2), 10)
    for y in (2025, 2026): print(y, [len(f(y)) for f in (adults, young, unnamed, yearly, monthly, birthdays, blank, uneven, uneven_ages, limits, zero, once, no_year, partial, rounded)])
