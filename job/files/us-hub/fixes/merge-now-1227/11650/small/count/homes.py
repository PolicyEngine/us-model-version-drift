"""Made-up Oklahoma families with TANF entries and wages, and what the rules give them, worked out here without the model.

Rules: OAC 340:10-3-33 with Instructions to Staff 3 ($240 from 30 hours, or from 20 hours with a child under six, for applicants and recipients; else $120;
then half of the rest; then care costs), OAC 340:10-3-31.1 (a recipient whose wages would end the grant keeps them for three months, once in twelve months,
up to $2,064 a month together), Appendix C-1, Schedule IX (standards and gross limits), no payment under $10.
"""
import random

STANDARD = {2: 225, 3: 292, 4: 361, 5: 422, 6: 483, 7: 544, 8: 598, 9: 650}
GROSS = {2: 923.15, 3: 1193.25, 4: 1476.30, 5: 1726.05, 6: 1975.80, 7: 2225.55, 8: 2447.55, 9: 2656.60}
YEARS = (2025, 2026)


def adult(age, wages=None, hours=0, own=False, **more):
    """wages: {year offset: amount a year}; -1 is the year before. own: self-employment."""
    return {"age": age, "wages": {} if wages is None else wages if isinstance(wages, dict) else {0: wages}, "hours": hours, "own": own, "pension": 0, "outside": False, "role": "parent", **more}


def home(kind, year, adults, kids, tanf=(), support=0, care=0, block="named", how="receives", **more):
    """tanf: year offsets for which the family entered TANF as true."""
    return {"kind": kind, "year": year, "adults": adults, "kids": kids, "tanf": tuple(tanf), "support": support, "care": care, "block": block, "how": how, "unsure": False, **more}


def grant(h, offset, free=False):
    """One month's payment in the year at this offset; free: the three months. Also whether the ordinary rules leave nothing to pay."""
    inside = [a for a in h["adults"] if not a["outside"] and a["role"] != "grandparent at home"]
    size = len(inside) + len(h["kids"])
    young = min(h["kids"]) < 6
    wages = [(a["wages"].get(offset, 0) / 12, a["hours"]) for a in inside]
    rest = sum(max(w - (240 if t >= 30 or (t >= 20 and young) else 120), 0) for w, t in wages if w > 0)
    care = min(h["care"] / 12, sum(200 if k < 2 else 175 for k in h["kids"]))
    other = h["support"] / 12 + sum(a["pension"] / 12 for a in inside)
    ordinary = max(rest / 2 - care, 0) + other
    gross = sum(w for w, _ in wages) + other
    ends = ordinary >= STANDARD[size]
    if round(gross, 2) >= GROSS[size]:
        return 0.0, ends, gross - other
    pay = STANDARD[size] - (other if free else ordinary)
    return (pay if round(pay, 2) >= 10 else 0.0), ends, gross - other


def law(h):
    """The year's payment by the rules, and whether the entries leave it open."""
    pay, ends, earned = grant(h, 0)
    works = earned > 0
    before = -1 in h["tanf"]
    now = 0 in h["tanf"]
    three = False
    unsure = False
    if now and works and ends and earned <= 2064:
        if before:
            _, ended, had = grant(h, -1)
            used = had > 0 and ended      # the wages of the year before would already have used the three months
            three = not used
            unsure = used
        else:
            unsure = True                 # nobody said whether the family got TANF in December
    if three:
        return 3 * grant(h, 0, free=True)[0] + 9 * pay, unsure
    return 12 * pay, unsure


def draw_wage(r, low=100, high=900):
    return 12 * 5 * r.randrange(low // 5, high // 5 + 1)


def draw_hours(r):
    x = r.random()
    return r.randint(20, 29) if x < .25 else r.randint(30, 40) if x < .70 else r.randint(5, 19)


def draw_kids(r, n=None):
    n = n or r.choices((1, 2, 3), (50, 35, 15))[0]
    youngest = r.randint(0, 5) if r.random() < .45 else r.randint(6, 16)
    return [youngest] + [r.randint(youngest, 16) for _ in range(n - 1)]


def drawn(year):
    r, out = random.Random(1165000 + year), []
    for _ in range(400):                  # ordinary poor families
        x, tanf, before = r.random(), (0,) if r.random() < .25 else (), r.random() < .03
        working = r.random() < .65
        top = 1400 if r.random() < .1 else 900
        def earner(age, **more):
            w = {0: draw_wage(r, 100, top)} if working else {}
            if before: w[-1] = r.choice((0, draw_wage(r)))
            return adult(age, w, draw_hours(r) if working else 0, own=r.random() < .08, **more)
        if before and tanf and r.random() < .5: tanf = (-1, 0)
        if x < .62: h = home("one parent", year, [earner(r.randint(20, 40))], draw_kids(r), tanf)
        elif x < .84:
            second = earner(r.randint(20, 40)) if r.random() < .4 else adult(r.randint(20, 40))
            h = home("couple", year, [earner(r.randint(20, 40)), second], draw_kids(r), tanf)
        elif x < .92:
            told = r.random() < .5
            h = home("grandparent at home, " + ("entered as outside" if told else "not entered"), year, [earner(r.randint(20, 40)), adult(r.randint(55, 75), role="grandparent at home", outside=told, pension=r.choice((0, 0, 9600)))], draw_kids(r), tanf)
        elif x < .97: h = home("grandparent alone with a grandchild", year, [earner(r.randint(48, 62))], [r.randint(1, 15)], tanf)
        else:
            kids = sorted(r.randint(1, 12) for _ in range(6))
            h = home("seven people with care costs", year, [adult(r.randint(28, 44), {0: draw_wage(r, 1500, 2200)}, 40)], kids, tanf, care=12 * 25 * r.randrange(12, 25))
        if r.random() < .1 and not h["care"]: h["support"] = 12 * 10 * r.randrange(5, 21)
        out.append({**h, "block": "ordinary"})
    for _ in range(150):                  # recipients at work
        kids = draw_kids(r)
        if r.random() < .7: h = home("recipient at work, one parent", year, [adult(r.randint(20, 40), draw_wage(r), draw_hours(r))], kids, (0,))
        else: h = home("recipients at work, couple", year, [adult(r.randint(20, 40), draw_wage(r), draw_hours(r)), adult(r.randint(20, 40), draw_wage(r) if r.random() < .5 else None, draw_hours(r))], kids, (0,))
        out.append({**h, "block": "recipients at work"})
    for _ in range(150):                  # families in which somebody may have started a job
        x, w, kids = r.random(), draw_wage(r, 400, 1180), draw_kids(r, r.choice((1, 1, 2)))
        if x < .35: kind, wages, tanf = "TANF both years, no wages entered as 0 for the year before", {-1: 0, 0: w}, (-1, 0)
        elif x < .65: kind, wages, tanf = "TANF both years, wages for the year before blank", {0: w}, (-1, 0)
        elif x < .78: kind, wages, tanf = "TANF this year only, year before blank", {0: w}, (0,)
        elif x < .83: kind, wages, tanf = "TANF this year only, wages 0 the year before", {-1: 0, 0: w}, (0,)
        elif x < .94: kind, wages, tanf = "TANF both years, wages the year before too", {-1: draw_wage(r, 100, 900), 0: w}, (-1, 0)
        else: kind, wages, tanf = "TANF both years, wages two years before, year before blank", {-2: draw_wage(r, 300, 900), 0: w}, (-1, 0)
        people = [adult(r.randint(20, 40), wages, draw_hours(r), own=r.random() < .1)]
        if r.random() < .2: people.append(adult(r.randint(20, 40)))
        out.append(home(kind, year, people, kids, tanf, block="job starts", how="enrolled" if r.random() < .3 else "receives"))
    return out


def named(year):
    """(main, earlier commit, new commit) worked out by hand stand in `hand`; the law stands in law()."""
    A, out = adult, []
    def add(text, hand, adults, kids, tanf=(0,), **more): out.append(home(text, year, adults, kids, tanf, hand=hand, **more))
    six = lambda w=6000, t=25, **more: [A(30, w, t, **more)]  # noqa: E731
    add("parent, child of 8, no wages", (2700, 2700, 2700), [A(30)], [8])
    add("parent, children of 8 and 10, no wages", (3504, 3504, 3504), [A(30)], [8, 10])
    for t, now in ((19, 420), (19.99, 420), (20, 1140), (20.01, 1140), (25, 1140), (29.99, 1140)): add(f"child of 3, $6,000, {t} hours", (420, now, now), six(t=t), [3])
    add("child of 3, $6,000, 30 hours", (1140, 1140, 1140), six(t=30), [3])
    add("child of 3, $6,000, 25 hours, applicant", (420, 420, 420), six(), [3], ())
    add("child of 5, $6,000, 25 hours", (420, 1140, 1140), six(), [5])
    add("child of 6, $6,000, 25 hours", (420, 420, 420), six(), [6])
    add("child of 3, $8,040, 25 hours", (0, 120, 120), six(8040), [3])
    add("child of 3, $8,040.24, 25 hours", (0, 0, 0), six(8040.24), [3])
    add("children of 3 and 7, $9,600, 25 hours", (0, 144, 144), six(9600), [3, 7])
    add("children of 3 and 7, $9,648, 25 hours", (0, 120, 120), six(9648), [3, 7])
    add("children of 3 and 7, $9,648.24, 25 hours", (0, 0, 0), six(9648.24), [3, 7])
    add("couple, child of 4, $8,400, 25 hours", (0, 744, 744), [A(30, 8400, 25), A(28)], [4])
    add("couple, child of 4, $4,800 each, 20 hours", (144, 1584, 1584), [A(30, 4800, 20), A(28, 4800, 20)], [4])
    add("child of 3, $6,000, 25 hours, grandparent not entered as outside", (1224, 1944, 1944), [*six(), A(60, role="grandparent at home")], [3])
    add("child of 3, $6,000, 25 hours, grandparent entered as outside", (420, 1140, 1140), [*six(), A(60, role="grandparent at home", outside=True)], [3])
    add("grandparent of 60, grandchild of 4, $6,000, 25 hours", (420, 1140, 1140), [A(60, 6000, 25)], [4])
    add("child of 3, $6,000, 25 hours, $1,200 of support", (0, 540, 540), six(), [3], support=1200)
    many = [3, 4, 5, 7, 8, 9]
    add("six children, $25,200, care $6,300", (0, 1668, 1668), [A(40, 25200, 40)], many, care=6300)
    add("six children, $24,768, care $6,300", (1884, 1884, 1884), [A(40, 24768, 40)], many, care=6300)
    add("six children, $24,768.12, care $6,300", (0, 1884, 1884), [A(40, 24768.12, 40)], many, care=6300)
    add("six children, $26,706.48, care $6,300", (0, 914.76, 914.76), [A(40, 26706.48, 40)], many, care=6300)
    add("six children, $26,706.60, care $6,300", (0, 0, 0), [A(40, 26706.60, 40)], many, care=6300)
    add("six children, $25,200, no care", (0, 0, 0), [A(40, 25200, 40)], many)
    for how in ("receives", "enrolled"):
        both = (-1, 0)
        add(f"job start: child of 8, $10,800, 20 hours, 0 the year before ({how})", (0, 675, 675), [A(35, {-1: 0, 0: 10800}, 20)], [8], both, how=how)
        add(f"job start: the same, the year before blank ({how})", (0, 0, 675), [A(35, 10800, 20)], [8], both, how=how)
        add(f"job start: the same, TANF for this year only ({how})", (0, 0, 0), [A(35, 10800, 20)], [8], how=how)
        add(f"job start: the same, 0 the year before, TANF for this year only ({how})", (0, 0, 0), [A(35, {-1: 0, 0: 10800}, 20)], [8], how=how)
        add(f"wages of $10,800 in both years ({how})", (0, 0, 0), [A(35, {-1: 10800, 0: 10800}, 20)], [8], both, how=how)
        add(f"wages of $10,800 two years before and now, year before blank ({how})", (0, 0, 675), [A(35, {-2: 10800, 0: 10800}, 20)], [8], both, how=how)
    add("job start: own business, year before blank", (0, 0, 675), [A(35, 10800, 20, own=True)], [8], (-1, 0))
    add("job start: couple, one had wages the year before, the other starts", (0, 1083, 1083), [A(35, {-1: 3600, 0: 3600}, 10), A(33, {0: 13200}, 20)], [8, 9], (-1, 0))
    add("job start: couple, the first steady at $3,600, the second starts at $9,600", (0, 876, 876), [A(35, {-1: 3600, 0: 3600}, 10), A(33, {-1: 0, 0: 9600}, 20)], [8], (-1, 0))
    return out


def all_homes():
    homes = [h for year in YEARS for h in (*named(year), *drawn(year))]
    for i, h in enumerate(homes):
        h["id"] = i
        h["law"], h["unsure"] = law(h)
        h["law"] = round(h["law"], 2)
    return homes


def neighbour(year, how, kind, care=0):
    """A second household that enters wages, own-business income and TANF for the year and both years before."""
    if kind == "steady": person = adult(30, {-2: 6000, -1: 6000, 0: 6000}, 40)
    else: person = adult(35, {-2: 0, -1: 0, 0: 10800}, 20)
    return home("neighbour", year, [person], [8], (-2, -1, 0), how=how, both_sources=True, care=care)


if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter((h["block"], h["year"]) for h in H))
    for h in H:
        if h["block"] == "named" and h["year"] == 2026: print(h["kind"], h["hand"], h["law"], "open" if h["unsure"] else "")
    print(collections.Counter(h["unsure"] for h in H))
