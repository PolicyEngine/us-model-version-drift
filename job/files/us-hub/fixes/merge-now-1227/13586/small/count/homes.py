"""Made-up families and a hand rule for Arizona's cash aid and the five programs that ask about it. Imports nothing from the model.

Cash aid, a month: 36% of the 1992 poverty level ($6,810 and $2,380 for each further person) over 12, 37% less without housing costs
(A.R.S. 46-207), in full for a child who applies alone (R6-12-705(A)(4), (5)); income off; whole dollars; under $10 nothing is paid and the
family stays eligible (R6-12-705(C)). A child alone: only the child's income sets the grant, the relative's family passes 130% of the poverty
guideline, no such test for a kinship foster child (A.R.S. 46-292(P) to (R)).
Who counts a grant that isn't paid: SNAP's student rule for a parent in the grant; SNAP for the household only if ALL members are in the grant
(7 CFR 273.2(j)(2)(i)(A), (iv)); WIC, Head Start, school meals and Arizona's energy aid for the family. The value of a WIC package and of a Head
Start place isn't law; the comparison passes in the amount that a very poor family gets."""
import math, random

FPL = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
fpl = lambda y, n: FPL[y][0] + FPL[y][1] * (n - 1)
FY = {2025: ([292, 536, 768, 975, 1158, 1390], 204, 217, 712, 314), 2026: ([298, 546, 785, 994, 1183, 1421], 209, 223, 744, 323), 2027: ([306, 562, 808, 1023, 1217, 1463], 217, 229, 769, 323)}
MEALS = {2025: (4.43 + 2.37, 4.03 + 2.07, .42 + .39), 2026: (4.60 + 2.46, 4.20 + 2.16, .44 + .40)}
SMI4 = {2025: 64789, 2026: 64789}
SHARE = {1: .52, 2: .68, 3: .84, 4: 1.0, 5: 1.16, 6: 1.32}
down = lambda x: math.floor(x + 1e-7)
STATES = ("NH", "AR", "NV", "TX", "CA", "PA")


def home(year, kind, **k):
    """adults: (age, wages, pension, retirement, student); kids: ages; all amounts a year."""
    h = dict(year=year, kind=kind, state="AZ", adults=[], kids=[], mark=None, support=0, rent=7200, power=0, snap=True, tanf=True)
    h.update(k); return h


def grant(h):
    """Lawful cash of the year, whether the family is eligible, before the $10 rule."""
    n = len(h["adults"]) + len(h["kids"]); marked = h["mark"] is not None
    size = len(h["kids"]) if marked else n
    std = (6810 + 2380 * (size - 1)) * .36 / 12
    if not marked and not h["rent"]: std *= .63
    if marked: income = h["support"] / 12
    else: income = sum(max(a[1] / 12 - 90, 0) * .7 + (a[2] + a[3]) / 12 for a in h["adults"]) + h["support"] / 12
    gross = sum(a[1] + a[2] + a[3] for a in h["adults"]) + h["support"]
    if h["mark"] == "applicant" and gross > 1.3 * fpl(h["year"], n) + .005: return 0, False
    if income > std + 1e-6 or not h["tanf"]: return 0, False
    award = down(std - income)
    return (award * 12 if award >= 10 else 0), True


def law(h, value):
    """Lawful amounts by program. value: (year, 'wic' or 'place', age) -> amount."""
    y, n = h["year"], len(h["adults"]) + len(h["kids"]); cash, eligible = grant(h)
    wages = sum(a[1] for a in h["adults"]); other = sum(a[2] + a[3] for a in h["adults"]) + h["support"]; gross = wages + other
    covers_adults = eligible and h["mark"] is None
    out = [a for a in h["adults"] if a[4] and a[0] < 50 and not covers_adults
           and not (any(k < 6 for k in h["kids"]) or (len(h["adults"]) == 1 and any(k < 12 for k in h["kids"])))]
    # SNAP
    snap = 0; old = any(a[0] >= 60 for a in h["adults"])
    if h["snap"]:
        w, o = wages - sum(a[1] for a in out), other - sum(a[2] + a[3] for a in out); m = n - len(out)
        for month in range(1, 13):
            fy = y + (month >= 10); most, std, std4, cap, sua = FY[fy]; e, u = w / 12, (o + cash) / 12
            limit = (2 if (y, month) >= (2026, 3) else 1.85) * fpl(fy - 1, m) / 12
            left = max(e * .8 + u - (std4 if m == 4 else std), 0)
            shelter = max(h["rent"] / 12 + (sua if h["power"] else 0) - left / 2, 0)
            net = max(left - (shelter if old else min(shelter, cap)), 0)
            whole = covers_adults and not out
            if not (whole or e + u <= math.ceil(limit) or (old and net <= fpl(fy - 1, m) / 12)): continue
            a = most[m - 1] - math.ceil(.3 * round(net) - 1e-9)
            least = 23 if fy == 2025 else 24 if fy == 2026 else 25
            snap += max(a, least if m <= 2 else 0)
    r = {"tanf": cash, "snap": snap}
    aid = eligible or snap > 0
    r["wic"] = sum(value(y, "wic", k) for k in h["kids"] if k < 5) if aid or gross + cash <= 1.85 * fpl(y, n) else 0
    r["place"] = sum(value(y, "place", k) for k in h["kids"] if k < 5) if aid or gross + cash <= fpl(y, n) else 0
    free, cut, paid = MEALS[y]; school = sum(5 <= k < 18 for k in h["kids"]); ratio = (gross + cash) / fpl(y, n)
    r["meals"] = round(school * 180 * (free - paid if aid or ratio <= 1.3 else cut - paid if ratio <= 1.85 else 0), 2)
    top = max(math.floor(SMI4[y] * SHARE[n] / 12), math.floor(1.5 * fpl(y - 1, n) / 12)) * 12
    r["energy"] = 0
    if h["power"] and (aid or gross + cash <= top):
        x = (gross + cash) / top; b = h["power"] / (gross + cash) if gross + cash else 9
        points = 5 - sum(x > t for t in (.2, .4, .6, .8, 1)) + sum(b > t for t in (.05, .1, .15, .2, .25, .3)) + old + any(k < 7 for k in h["kids"])
        r["energy"] = 160 if points < 5 else 320 if points < 9 else 480 if points < 13 else 640
    return r


def draw(kind, y, r):
    kids = lambda most, ages=(2, 4, 8, 12, 14): sorted(r.sample(ages, r.randint(1, most)))
    rent = 0 if r.random() < .25 else 1200 * r.randint(5, 14); power = 1200 * r.randint(1, 2) if r.random() < .5 else 0
    more = dict(rent=rent, power=power, snap=r.random() > .1, tanf=r.random() > .1)
    support = r.choice((0, 0, 0, 12 * r.randint(20, 320)))
    if kind == "parents":
        two = r.random() < .33; w = 0 if r.random() < .35 else 12 * r.randint(100, 2500)
        return home(y, kind, adults=[(r.randint(22, 45), w, 0, 0, 0)] + ([(r.randint(22, 45), 0, 0, 0, 0)] if two else []), kids=kids(3), support=support if not two else 0, **more)
    if kind == "grandparent": return home(y, kind, mark="applicant", adults=[(r.randint(56, 74), 0, 0, 12 * r.choice((0, 800, 1100, 1400)), 0)], kids=kids(2), support=support, **more)
    if kind == "grandparent, no mark": return home(y, kind, adults=[(r.randint(56, 74), 0, 0, 12 * r.choice((0, 150, 800, 1100, 1400)), 0)], kids=kids(2), support=support, **more)
    if kind == "aunt": return home(y, kind, mark="applicant", adults=[(r.randint(26, 55), 12 * r.choice((0, r.randint(400, 3400))), 0, 0, 0)], kids=kids(2), support=support, **more)
    if kind == "kinship foster": return home(y, kind, mark="foster", adults=[(r.randint(30, 60), 12 * r.randint(0, 9000), 0, 0, 0)], kids=kids(2), support=support, **more)
    if kind == "student": return home(y, kind, adults=[(r.randint(24, 45), 0, 12 * r.choice((0, r.randint(50, 500))), 0, 1)], kids=kids(2, (4, 8, 12, 13, 14)), support=0, **more)


def window(kind, y, r):
    """The same families with an income that leaves $0 to $12 a month."""
    h = draw(kind, y, r); h["tanf"] = True; h["kind"] = kind + ", $0 to $12 left"
    size = len(h["kids"]) if h["mark"] else len(h["adults"]) + len(h["kids"])
    std = (6810 + 2380 * (size - 1)) * .36 / 12 * (1 if h["mark"] or h["rent"] else .63); left = r.randint(5, 1195) / 100
    if h["mark"]: h["support"] = round((std - left) * 12, 2)
    else:
        a = list(h["adults"][0]); h["support"] = 0; a[1] = a[2] = a[3] = 0
        if kind == "parents": a[1] = round(((std - left) / .7 + 90) * 12, 2)
        else: a[2] = round((std - left) * 12, 2)
        h["adults"][0] = tuple(a)
    return h


def elsewhere(state, y, r):
    kind = r.choice(("parents", "parents", "grandparent, no mark", "student", "grandparent", "kinship foster"))
    h = window(kind, y, r) if r.random() < .3 else draw(kind, y, r); h["state"] = state; h["mark"] = None if r.random() < .7 else h["mark"]
    if state == "NH" and r.random() < .5:   # New Hampshire's own window: half of the wages come off $1,082 for two people
        h = home(y, "New Hampshire, under $10 left", state="NH", adults=[(r.randint(24, 45), round(24 * (1082 - r.randint(5, 1195) / 100), 2), 0, 0, r.choice((0, 1)))], kids=[r.choice((4, 8, 13))], rent=9600, power=1200, snap=r.random() > .3)
    return h


def sets():
    r = random.Random(1228); S = {}
    for y in (2025, 2026):
        S[f"{y} ordinary"] = [draw(k, y, r) for k, n in (("parents", 150), ("grandparent", 80), ("grandparent, no mark", 30), ("aunt", 60), ("kinship foster", 40), ("student", 40)) for _ in range(n)]
        S[f"{y} small grants"] = [window(k, y, r) for k, n in (("parents", 15), ("grandparent", 20), ("aunt", 20), ("kinship foster", 20), ("student", 20), ("grandparent, no mark", 10)) for _ in range(n)]
        S[f"{y} other states"] = [elsewhere(s, y, r) for s in STATES for _ in range(40)]
    return S


def named():
    """what, home, expected total of the listed programs on main, at the earlier commit and by law (None = not worked out before)."""
    a = lambda age, wages=0, pension=0, ss=0, student=0: (age, wages, pension, ss, student)
    y = 2026
    return [
        ("aunt, $25,000, niece of 4, $199 of support, no SNAP: Head Start", home(y, "", mark="applicant", adults=[a(45, 25000)], kids=[4], support=2388, snap=False), "place", 17580.63, 0),
        ("kinship foster child of 4, $90,000, power bill, no SNAP: all", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2388, power=1800, snap=False), "linked", 18469.54, 0),
        ("student parent, child of 12, pension of $270: SNAP", home(y, "", adults=[a(30, 0, 3240, 0, 1)], kids=[12]), "snap", 6600, 3600),
        ("student parent, child of 13, pension of $270: SNAP", home(y, "", adults=[a(30, 0, 3240, 0, 1)], kids=[13]), "snap", 6600, 3600),
        ("kinship foster child of 8, $90,000, power bill, SNAP: all", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[8], support=2388, power=1800), "linked", 1570.60, 0),
        ("the same without a power bill", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[8], support=2388), "linked", 1410.60, 0),
        ("the same with a power bill, no SNAP", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[8], support=2388, power=1800, snap=False), "linked", 1279.60, 0),
        ("student aunt, niece of 12 alone, $199 of support: SNAP", home(y, "", mark="applicant", adults=[a(30, 0, 0, 0, 1)], kids=[12], support=2388), "snap", None, None),
        ("grandmother, $14,400 of Social Security, grandchild of 8, no rent: cash", home(y, "", mark="applicant", adults=[a(66, 0, 0, 14400)], kids=[8], rent=0), "tanf", 1536, 2448),
        ("the same without income", home(y, "", mark="applicant", adults=[a(66)], kids=[8], rent=0), "tanf", 1536, 2448),
        ("the same with two grandchildren", home(y, "", mark="applicant", adults=[a(66)], kids=[4, 8], rent=0), "tanf", 2076, 3300),
        ("aunt, niece with $150 of support, no rent: cash", home(y, "", mark="applicant", adults=[a(45)], kids=[8], support=1800, rent=0), "tanf", 0, 648),
        ("parent, child of 8, no income: cash", home(y, "", adults=[a(35)], kids=[8]), "tanf", 3308.40, 3308.40),
        ("niece, $194.30 of support a month: cash and Head Start", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2331.60, snap=False), "all", None, None),
        ("niece, $194.31 of support a month", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2331.72, snap=False), "all", None, None),
        ("niece, $194.29 of support a month", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2331.48, snap=False), "all", None, None),
        ("niece, $204.29 of support a month", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2451.48, snap=False), "all", None, None),
        ("niece, $204.30 of support a month, $0 left", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2451.60, snap=False), "all", None, None),
        ("niece, $204.31 of support a month", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2451.72, snap=False), "all", None, None),
        ("the family declines the aid", home(y, "", mark="foster", adults=[a(45, 90000)], kids=[4], support=2388, power=1800, snap=False, tanf=False), "all", 0, 0),
    ]
