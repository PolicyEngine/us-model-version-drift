"""Made-up homes for Massachusetts child care aid, 2025 and 2026, and the amounts worked out by hand. Nothing here imports the model.

The rule: M.G.L. c. 15D s. 2(e) (no fee up to the guideline, the scale applies above it, at most 7% of total income), the state's parent fee
tables of October 2024, 2025 and 2026, its income limits and its daily rates for care in centers. Money is exact (fractions), a year's amount
for income and a month's amount for support, fees and aid.
"""
import math
import random
from fractions import Fraction as F

YEARS = (2025, 2026)
GUIDE = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}  # first person, each further one
WIDTH = {2024: (218, 268, 317, 367, 417, 412, 408, 404, 400, 396, 391), 2025: (231, 283, 336, 389, 442, 438, 434, 430, 426, 422, 418),
         2026: (240, 294, 349, 403, 458, 454, 450, 446, 442, 438, 434)}  # two to twelve people
HIGH = {2024: (7595, 9382, 11169, 12956, 14743, 15078, 15413, 15748, 16083, 16419, 16754), 2025: (7994, 9874, 11755, 13636, 15517, 15869, 16222, 16575, 16927, 17280, 17633),
        2026: (8273, 10219, 12166, 14112, 16059, 16424, 16789, 17153, 17518, 17883, 18248)}
HALF = {2024: (4468, 5519, 6570, 7621, 8672, 8870, 9067, 9264, 9461, 9658, 9855), 2025: (4702, 5808, 6915, 8021, 9128, 9335, 9542, 9750, 9957, 10165, 10372)}
RATE = {"BERKSHIRE_COUNTY_MA": {"infant": ("105", "105.53"), "toddler": ("82.5", "82.91"), "preschool": ("58.09", "58.78")},
        "SUFFOLK_COUNTY_MA": {"infant": ("121.31", "121.92"), "toddler": ("110.09", "110.64"), "preschool": ("81.33", "81.74")}}  # until and from July 2025
table_year = lambda y, m: y if m >= 10 else y - 1
whole = lambda x: math.floor(x + F(1, 2))
guide = lambda n, t: F(GUIDE[t][0] + GUIDE[t][1] * (n - 1), 12)


def adult(role="parent", wages=0, business=0, dividends=0, alimony_in=0, child_support_in=0, child_support=0, alimony=0, age=35):
    """role: parent, spouse (married to the parent), partner (the other parent, unmarried), roommate, grandparent. support paid: dollars a month."""
    return dict(role=role, wages=F(wages), business=F(business), dividends=F(dividends), alimony_in=F(alimony_in), child_support_in=F(child_support_in),
                child_support=F(child_support), alimony=F(alimony), age=age)


def home(year, kind, adults, kids, price=1200, county="BERKSHIRE_COUNTY_MA", older=0, enrolled=False, homeless=False, tafdc=False, total=None, state="MA", note=""):
    """kids: ages of the children in care; older: children of 8 to 12 who aren't in care; total: the family's monthly countable income, entered directly."""
    return dict(year=year, kind=kind, adults=adults, kids=list(kids), price=F(price), county=county, older=older, enrolled=enrolled, homeless=homeless, tafdc=tafdc,
                total=None if total is None else F(total), state=state, note=note)


PARENT = ("parent", "spouse", "partner")
parents = lambda h: [a for a in h["adults"] if a["role"] in PARENT]
size = lambda h: len(parents(h)) + len(h["kids"]) + h["older"]
income = lambda a: a["wages"] + a["business"] + a["dividends"] + a["alimony_in"]
paid = lambda h: sum((a["child_support"] + a["alimony"] for a in parents(h)), F(0))
before = lambda h: sum((income(a) for a in parents(h)), F(0)) / 12


def after(h): return h["total"] if h["total"] is not None else max(before(h) - paid(h), F(0))


def total_income(h):
    """Total income before support paid. A family total that stands alone is taken as it is; with support entered beside it, the support comes back on."""
    return after(h) if h["total"] is not None and not paid(h) else (h["total"] + paid(h) if h["total"] is not None else before(h))


def chart(i, n, y, m, old=False):
    """The chart's fee for the youngest child. old: main's chart, with the widths of October 2025 in October 2026 and the guideline of twelve for larger families."""
    t = table_year(y, m); k = min(max(n, 2), 12)
    own, anchor = guide(min(n, 12) if old else n, t), whole(guide(min(n, 12), t))
    if i <= own: return F(0)
    level = min(28, 1 + math.ceil(max(F(0), i - anchor) / WIDTH[min(t, 2025) if old else t][k - 2]))
    if level == 1: return F(0)
    rate = F(156, 1000) if level == 28 else F(400 + 45 * (level - 2), 10000)
    return max(F(0), i - whole(own)) * rate


def month(h, m, mode):
    """(fee, aid) of the month. mode: main (no limit), earlier (7% of income after support paid), law (7% of income before it)."""
    y, n, i = h["year"], size(h), after(h)
    if h["state"] != "MA": return F(0), F(0)
    kind = lambda a: "infant" if a * 12 < 15 else "toddler" if a * 12 < 33 else "preschool"
    rates = [20 * F(RATE[h["county"]][kind(a)][(y, m) >= (2025, 7)]) for a in sorted(h["kids"])]
    fee = sum((min(chart(i, n, y, m, mode == "main") * (F(1), F(1, 2), F(1, 4))[min(k, 2)], r) for k, r in enumerate(rates)), F(0))
    base = {"main": None, "earlier": i, "law": total_income(h)}[mode]
    if base is not None and base > 0: fee = min(fee, base * 7 / 100)
    if h["homeless"] or h["tafdc"]: fee = F(0)
    t = table_year(y, m); k = min(max(n, 2), 12) - 2
    limit = HIGH[t][k] if y == 2026 or h["enrolled"] else HALF[t][k]
    if not (h["homeless"] or h["tafdc"] or i <= limit): return fee, F(0)
    return fee, max(min(h["price"] * len(h["kids"]), sum(rates)) - fee, F(0))


def ordinary(year, count, seed):
    """Families with a child in paid care, as common as in the note: one parent and one child 35%, one parent and two 20%, a couple with one 15%, with two 20%, more children 10%."""
    r = random.Random(f"{seed}{year}"); out = []
    while len(out) < count:
        x = r.random()
        couple, k = (False, 1) if x < .35 else (False, 2) if x < .55 else (True, 1) if x < .70 else (True, 2) if x < .90 else (r.random() < .5, 3)
        money = r.randrange(15000, 140001, 100); share = r.choice((F(1), F(1), F(7, 10), F(1, 2))) if couple else F(1)
        first = whole(money * share)
        a = [adult(wages=first)]
        if r.random() < .08: a[0]["wages"], a[0]["business"] = F(0), F(first)
        if r.random() < .05: a[0]["dividends"] = F(r.randrange(100, 3000, 100))
        if not couple and r.random() < .30: a[0]["child_support_in"] = F(12 * r.choice((200, 400, 500, 800)))
        if not couple and r.random() < .02: a[0]["alimony_in"] = F(12 * r.choice((300, 600, 1000)))
        if couple: a.append(adult("partner" if r.random() < .25 else "spouse", wages=money - first))
        y = r.random()
        if y < .03: r.choice(a)["child_support"] = F(r.choice((200, 300, 500, 800)))
        elif y < .04: r.choice(a)["alimony"] = F(r.choice((300, 500, 1000)))
        z = r.random()
        if z < .05: a.append(adult("grandparent", age=62, wages=r.choice((0, 0, 18000))))
        elif z < .10 and not couple: a.append(adult("roommate", wages=r.choice((0, 30000, 45000))))
        out.append(home(year, "ordinary", a, [r.choice((1, 2, 3, 3, 4, 4)) for _ in range(k)], r.choice((900, 1200, 1200, 1500, 2000)), r.choice(tuple(RATE)),
                        older=int(r.random() < .2), enrolled=year == 2025 and r.random() < .3, homeless=r.random() < .02, tafdc=r.random() < .03))
    return out


def payers(year, count, seed):
    """By design: homes in which a parent pays child support, alimony or both, with incomes at which the limit can matter."""
    r = random.Random(f"{seed}{year}p"); out = []
    for i in range(count):
        couple, k = r.random() < .4, r.choice((1, 1, 1, 2, 2, 3))
        money = r.randrange(50000, 130001, 500); first = whole(money * r.choice((F(1), F(3, 5), F(1, 2)))) if couple else money
        a = [adult(wages=first)] + ([adult("spouse" if r.random() < .7 else "partner", wages=money - first)] if couple else [])
        s = r.choice((100, 200, 300, 500, 500, 800, 1000, 1500, 2500)); who = r.choice(a)
        if i % 5 == 4: who["child_support"], who["alimony"] = F(s), F(300)
        else: who["child_support" if i % 5 in (0, 1) else "alimony"] = F(s)
        out.append(home(year, "pays support", a, [r.choice((3, 4)) for _ in range(k)], 1200, enrolled=year == 2025))
    return out


def steps():
    """One parent, one child of 3, $1,200 a month in Berkshire County, 2026: wages in steps of $1,000, child support of three sizes."""
    return [home(2026, f"steps {s}", [adult(wages=w, child_support=s)], [3]) for s in (200, 500, 1000) for w in range(55000, 110001, 1000)]


def named():
    one = lambda w, **k: home(2026, "named", [adult(wages=w, **k)], [3])
    return [("$83,000, pays $1,000 a month of child support", one(83000, child_support=1000), (8314.35, 9137.20, 8314.35)),
            ("the same with alimony", one(83000, alimony=1000), (8314.35, 9137.20, 8314.35)),
            ("$90,000, pays $500 a month of child support", one(90000, child_support=500), (5388.56, 8227.20, 7807.20)),
            ("$74,000, pays $500 a month of child support", one(74000, child_support=500), (8874.11, 9347.20, 8927.20)),
            ("$90,000, pays nothing", one(90000), (3936.05, 7807.20, 7807.20)),
            ("$48,000, pays $500 a month", one(48000, child_support=500), None),
            ("$108,000, pays $1,500 a month", one(108000, child_support=1500), None),
            ("couple, $96,000 and a business loss of $12,000", home(2026, "named", [adult(wages=96000), adult("spouse", business=-12000)], [3]), None),
            ("the same, pays $500 a month", home(2026, "named", [adult(wages=96000, child_support=500), adult("spouse", business=-12000)], [3]), None),
            ("the parent with the loss pays $500", home(2026, "named", [adult(wages=96000), adult("spouse", business=-12000, child_support=500)], [3]), None),
            ("$90,000, a roommate with $45,000 pays $500", home(2026, "named", [adult(wages=90000), adult("roommate", wages=45000, child_support=500)], [3]), None),
            ("$90,000, a grandmother with $18,000 pays alimony of $500", home(2026, "named", [adult(wages=90000), adult("grandparent", age=62, wages=18000, alimony=500)], [3]), None),
            ("$9,000, pays $1,000 a month: nothing is left", one(9000, child_support=1000), None),
            ("couple, two children, $120,000, each pays $400", home(2026, "named", [adult(wages=70000, child_support=400), adult("spouse", wages=50000, alimony=400)], [3, 4]), None),
            ("the $90,000 home with $500, homeless", home(2026, "named", [adult(wages=90000, child_support=500)], [3], homeless=True), None),
            ("the $90,000 home with $500, TAFDC", home(2026, "named", [adult(wages=90000, child_support=500)], [3], tafdc=True), None),
            ("13 people, $150,000, pays $1,000 a month", home(2026, "named", [adult(wages=150000, child_support=1000), adult("spouse")], [3, 4], older=9), None),
            ("the $90,000 home with $500 in New York", home(2026, "named", [adult(wages=90000, child_support=500)], [3], state="NY"), None),
            ("$90,000, pays $500 and receives $500", one(90000, child_support=500, child_support_in=6000), None)]


def limits():
    """The limit itself and one cent of monthly income on either side. With support: the limit moves with the income before support."""
    out = []; c = F(1, 100)
    for label, y, incomes, s, kids in (("limit starts, nobody pays", 2026, (5228,), 0, [3]), ("limit starts, two children", 2026, (5051,), 0, [3, 4]),
                                       ("limit starts, pays $1,000", 2026, (6921,), 1000, [3]), ("income limit, pays $1,000", 2026, (8994,), 1000, [3]),
                                       ("income limit, nobody pays", 2026, (7994,), 0, [3])):
        for i in incomes:
            for d in (-c, 0, c): out.append((f"{label}, {float(i + d):,.2f} a month", home(y, "limits", [adult(wages=(i + d) * 12, child_support=s)], kids)))
    for s in (F(0), c, F(1)): out.append((f"$90,000, pays {float(s):.2f} a month", home(2026, "limits", [adult(wages=90000, child_support=s)], [3])))
    return out


def entered_total():
    """The family's monthly countable income entered directly."""
    one = lambda t, note, **k: home(2026, "total entered", [adult(**k)], [3], total=t, note=note)
    out = [one(t, "alone") for t in (1500, 3000, 5228, 6000, 7000, 7500, 7994)]
    out += [one(F(w, 12), "wages say the same", wages=w) for w in (48000, 72000, 84000, 90000)]
    out += [one(F(w, 12) - s, "after support, wages and support entered", wages=w, child_support=s) for w, s in ((90000, 500), (84000, 500), (83000, 1000), (96000, 1000))]
    out += [one(t, "lower than the wages, no support entered", wages=w) for t, w in ((6000, 90000), (5500, 84000), (7000, 96000))]
    return out


def neighbour(i, year):
    """A second household that comes first in the calculation."""
    return (home(year, "neighbour", [adult(wages=140000, child_support=2000), adult("spouse", wages=20000, alimony=700)], [3, 4]),
            home(year, "neighbour", [adult(wages=70000, child_support=900)], [2], state="NY"),
            home(year, "neighbour", [adult(wages=0, business=-30000)], [4]),
            home(year, "neighbour", [adult(wages=130000, alimony=500), adult("spouse")], [1, 3], older=10))[i % 4]


def sets():
    out = {}
    for y in YEARS: out[f"ordinary {y}"] = ordinary(y, 400, "o")
    for y in YEARS: out[f"payers {y}"] = payers(y, 200, "o")
    out["steps 2026"] = steps(); out["named 2026"] = [h for _, h, *_ in named()]; out["limits 2026"] = [h for _, h in limits()]; out["total entered 2026"] = entered_total()
    return out


if __name__ == "__main__":
    yearly = lambda h, mode: round(float(sum(month(h, m, mode)[1] for m in range(1, 13))), 2)
    for name, h, want in named():
        got = tuple(yearly(h, x) for x in ("main", "earlier", "law")); print(name, got, "" if want is None else "as in the note" if all(abs(a - b) < .006 for a, b in zip(got, want)) else f"DIFFERS {want}")
    for name, h in limits(): print(name, [tuple(round(float(x), 3) for x in month(h, 1, mode)) for mode in ("main", "earlier", "law")])
    for y in YEARS:
        rows = ordinary(y, 400, "o"); print(y, "ordinary, pays", sum(paid(h) > 0 for h in rows), "aid by law > 0", sum(yearly(h, "law") > 0 for h in rows))
        rows = payers(y, 200, "o"); print(y, "payers with aid", sum(yearly(h, "law") > 0 for h in rows), "earlier not law", sum(abs(yearly(h, "earlier") - yearly(h, "law")) > .01 for h in rows))
