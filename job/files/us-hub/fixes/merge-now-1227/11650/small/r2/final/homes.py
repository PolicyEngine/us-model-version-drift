"""Made-up Oklahoma families for 2025 and 2026 and what the rules give them, month by month, worked out here without the model.

Rules used: OAC 340:10-3-33 with Instructions to Staff 3 ($240 off the wages from 30 hours a week, or from 20 hours with a child under six; else $120; half of the rest; then
care costs up to $200 a month for a child under two and $175 for an older one). OAC 340:10-3-31.1 (a recipient whose wages would end the grant keeps them for up to three months in
a row, once in twelve months, if the members together earn at most $2,064 a month). Appendix C-1, Schedule IX: grants, and need standards times 1.85 as the gross limit.
No payment under $10. A grandparent beside the parent isn't in the case.
"""
import random

GRANT = {2: 225, 3: 292, 4: 361, 5: 422, 6: 483, 7: 544, 8: 598, 9: 650}
NEED = {2: 499, 3: 645, 4: 798, 5: 933, 6: 1068, 7: 1203, 8: 1323, 9: 1436}
YEARS = (2025, 2026)


def worker(age, before=None, now=None, hours=20, own=False, months=None):
    """before, now: the year's wages as entered (None = left blank). months: {(year offset, month): amount} entered as well."""
    return {"age": age, "wages": {k: v for k, v in ((-1, before), (0, now)) if v is not None}, "hours": hours, "own": own, "months": months or {}, "grand": False, "told": False}


def family(kind, year, adults, kids, tanf, block, bill=0, bill_on="unit", support=0, how="receives", **more):
    return {"kind": kind, "year": year, "adults": adults, "kids": kids, "tanf": tuple(tanf), "block": block, "bill": bill, "bill_on": bill_on, "support": support, "how": how, **more}


def wages_in(a, k, m):
    """A person's wages in a month. Entries by month decide if they add up to the year; else the year is spread evenly over the months that aren't entered."""
    if (k, m) in a["months"]: return a["months"][k, m]
    return a["wages"].get(k, 0) / 12


def month(h, k, m, free=False):
    """(payment, whether the ordinary rules leave nothing, earnings of the members)"""
    members = [a for a in h["adults"] if not a["grand"]]
    n = len(members) + len(h["kids"])
    young = min(h["kids"]) < 6
    rest = earned = 0.0
    for a in members:
        w = wages_in(a, k, m)
        earned += w
        if w > 0: rest += max(w - (240 if a["hours"] >= 30 or (a["hours"] >= 20 and young) else 120), 0)
    care = 0 if h.get("subsidized") else min(h["bill"] / 12, sum(200 if c < 2 else 175 for c in h["kids"]))      # Oklahoma pays the subsidized bills in full
    other = h["support"] / 12
    counts = max(rest / 2 - care, 0) + other
    ends = counts >= GRANT[n] - 1e-9
    if round(earned + other, 2) >= round(NEED[n] * 1.85, 2): return 0.0, ends, earned
    pay = GRANT[n] - (other if free else counts)
    return (pay if round(pay, 2) >= 10 else 0.0), ends, earned


def law(h):
    """The year's TANF by the rules, and whether the entries leave it open."""
    start, total, unclear = -99, 0.0, False
    line = [(k, m) for k in (-1, 0) for m in range(1, 13)]
    for i, (k, m) in enumerate(line):
        pay, ends, earned = month(h, k, m)
        if ends and earned > 0 and earned <= 2064 and k in h["tanf"]:
            new = i == 0 or not month(h, *line[i - 1])[1]        # wages that didn't end the grant the month before end it now
            told = i > 0 and line[i - 1][0] in h["tanf"]         # and the family got TANF then
            if new and i - start >= 12:
                if told or i == 0: start = i                     # wages from the first month on: the three months lie in the year before
                elif k == 0: unclear = True
        if k == 0: total += month(h, k, m, free=True)[0] if i - start < 3 and k in h["tanf"] and earned > 0 else pay
    return round(total, 2), unclear


def drawn(year):
    r, out = random.Random(28120 + year), []
    wage = lambda lo, hi: 60 * r.randrange(lo // 5, hi // 5 + 1)  # noqa: E731  a year's wages, a multiple of $5 a month
    hours = lambda: r.choice((r.randint(5, 19), r.randint(20, 29), r.randint(20, 29), r.randint(30, 40)))  # noqa: E731
    def kids(n=None):
        n = n or r.choices((1, 2, 3), (55, 30, 15))[0]
        return sorted(r.randint(0, 5) if r.random() < .4 else r.randint(6, 16) for _ in range(n))
    for _ in range(220):                                         # ordinary poor families: one entry of wages, for the year itself
        x, tanf = r.random(), (0,) if r.random() < .25 else ()
        if r.random() < .04: tanf = (-1, 0)
        earner = lambda: worker(r.randint(19, 42), None, wage(100, 1300) if r.random() < .62 else None, hours(), own=r.random() < .07)  # noqa: E731
        if x < .66: h = family("one parent", year, [earner()], kids(), tanf, "ordinary")
        elif x < .88: h = family("couple", year, [earner(), earner() if r.random() < .4 else worker(r.randint(19, 42), hours=0)], kids(), tanf, "ordinary")
        elif x < .95:
            old = {**worker(r.randint(55, 75), hours=0), "grand": True, "told": r.random() < .5}
            h = family("grandparent beside the parent, " + ("entered as outside" if old["told"] else "not entered"), year, [earner(), old], kids(), tanf, "ordinary")
        else: h = family("seven people with care costs", year, [worker(r.randint(28, 44), None, wage(1600, 2200), 40)], sorted(r.randint(1, 12) for _ in range(6)), tanf, "ordinary", bill=12 * r.randrange(250, 600, 25), bill_on=r.choice(("unit", "net")))
        if r.random() < .1 and not h["bill"]: h["support"] = 120 * r.randrange(4, 21)
        out.append(h)
    for _ in range(90):                                          # families that get TANF and work
        out.append(family("gets TANF and works", year, [worker(r.randint(19, 42), None, wage(100, 920), hours())], kids(), (0,), "at work", how="enrolled" if r.random() < .15 else "receives"))
    for _ in range(130):                                         # families with TANF in both years, or wages that began
        x, now, ks = r.random(), wage(420, 920), kids(r.choice((1, 1, 1, 2)))
        a = lambda before: worker(r.randint(19, 42), before, now, hours(), own=r.random() < .08)  # noqa: E731
        both = (-1, 0)
        how = "enrolled" if r.random() < .2 else "receives"
        if x < .34: h = family("the same wages in both years", year, [a(now)], ks, both, "both years", how=how)
        elif x < .44: h = family("other wages the year before", year, [a(wage(100, 920))], ks, both, "both years", how=how)
        elif x < .58: h = family("$0 entered for the year before", year, [a(0)], ks, both, "both years", how=how)
        elif x < .72: h = family("wages of the year before left blank", year, [a(None)], ks, both, "both years", how=how)
        elif x < .80: h = family("TANF for this year only", year, [a(r.choice((0, None)))], ks, (0,), "both years", how=how)
        elif x < .87: h = family("care costs, wages of the year before left blank", year, [a(None)], ks, both, "both years", bill=12 * r.randrange(25, 601, 25), bill_on=r.choice(("unit", "child")), support=r.choice((0, 0, 1200)))
        elif x < .90: h = family("subsidized care, wages of the year before left blank", year, [a(None)], [r.randint(2, 5)], both, "both years", bill=12 * r.randrange(100, 326, 25), subsidized=True)
        else:
            first, pay = r.randint(2, 6), 5 * r.randrange(100, 181)
            months = {(0, m): 0 if m < first else pay for m in range(1, 13)}
            h = family("a start during the year, by month and for the year", year, [worker(r.randint(19, 42), None, pay * (13 - first), hours(), months=months)], ks, (0,), "both years")
        out.append(h)
    return out


def named(year):
    out, W, both = [], worker, (-1, 0)
    def add(text, adults, kids, tanf=both, **more): out.append(family(text, year, adults, kids, tanf, "named", **more))
    from3 = {(0, m): 0 if m < 3 else 900 for m in range(1, 13)}
    add("child 8, $10,800 in both years", [W(35, 10800, 10800)], [8])
    add("child 8, $10,800 in both years, own business", [W(35, 10800, 10800, own=True)], [8])
    add("child 8, $10,800 now, year before blank", [W(35, None, 10800)], [8])
    add("child 8, $10,800 now, $0 before", [W(35, 0, 10800)], [8])
    add("child 8, $10,800 now, $0 before, is_tanf_enrolled", [W(35, 0, 10800)], [8], how="enrolled")
    add("child 8, $10,800 now, TANF for this year only", [W(35, None, 10800)], [8], (0,))
    add("child 8, $3,600 before, $10,800 now", [W(35, 3600, 10800)], [8])
    add("child 8, $10,800 now, care $2,100", [W(35, None, 10800)], [8], bill=2100)
    add("child 8, $10,800 now, care $600", [W(35, None, 10800)], [8], bill=600)
    add("child 8, $10,800 now, care $2,100 entered on the child", [W(35, None, 10800)], [8], bill=2100, bill_on="child")
    add("child 8, $9,000 now at 18 hours, child support $1,200, care $4,800", [W(35, None, 9000, 18)], [8], bill=4800, support=1200)
    add("the same, care entered on the child", [W(35, None, 9000, 18)], [8], bill=4800, support=1200, bill_on="child")
    add("the same, care $2,280", [W(35, None, 9000, 18)], [8], bill=2280, support=1200)
    add("child 3, $10,800 now, subsidized care $2,400", [W(35, None, 10800)], [3], bill=2400, subsidized=True)
    add("child 3, $10,800 now, the same care without a subsidy", [W(35, None, 10800)], [3], bill=2400)
    add("child 8, $900 from March, months and year entered", [W(35, None, 9000, months=from3)], [8], (0,))
    add("the same, the year $11.99 above the months", [W(35, None, 9011.99, months=from3)], [8], (0,))
    add("the same, the year $12.00 above the months", [W(35, None, 9012, months=from3)], [8], (0,))
    add("child 8, $833 from March and $8,333 for the year", [W(35, None, 8333, months={(0, m): 0 if m < 3 else 833 for m in range(1, 13)})], [8], (0,))
    add("child 2, $7,200, 22 hours", [W(28, None, 7200, 22)], [2], (0,))
    add("child 3, $6,000, 25 hours", [W(30, None, 6000, 25)], [3], (0,))
    add("child 3, $6,000, 19.99 hours", [W(30, None, 6000, 19.99)], [3], (0,))
    add("child 3, $6,000, 20 hours", [W(30, None, 6000, 20)], [3], (0,))
    add("child 5, $6,000, 25 hours", [W(30, None, 6000, 25)], [5], (0,))
    add("child 6, $6,000, 25 hours", [W(30, None, 6000, 25)], [6], (0,))
    add("child 3, $6,000, 25 hours, no TANF entered", [W(30, None, 6000, 25)], [3], ())
    add("child 3, $6,000, 25 hours, TANF for the year before only", [W(30, None, 6000, 25)], [3], (-1,))
    add("child 7, 18 hours, $6,839.88 now", [W(25, None, 6839.88, 18)], [7])
    add("child 7, 18 hours, $6,840 now", [W(25, None, 6840, 18)], [7])
    add("child 7, 18 hours, $6,840.12 now", [W(25, None, 6840.12, 18)], [7])
    add("couple, child 4, $4,800 each at 20 hours", [W(30, None, 4800, 20), W(28, None, 4800, 20)], [4], (0,))
    add("child 8, no wages", [W(30, hours=0)], [8], (0,))
    return out


def all_homes():
    homes = [h for y in YEARS for h in (*named(y), *drawn(y))]
    for i, h in enumerate(homes):
        h["id"] = i
        h["law"], h["unclear"] = law(h)
    return homes


# Second households, each a parent of 30 with a child of 8 who works 40 hours. What each one enters:
NEIGHBOURS = {
    "wages and TANF for both years": {},
    "December's wages by month": {"dec": True},
    "every month of last year's wages": {"last": True},
    "January's wages by month": {"jan": True},
    "is_tanf_enrolled by month": {"enrolled": True},
    "childcare_expenses": {"net": True},
    "the charge for a child's care": {"charge": True},
    "monthly_age of the child": {"age": True},
    "TANF for last year only": {"last_tanf": True},
    "employment_income and weekly_hours_worked": {"public": True},
    "January's other income by month": {"other": True},
}

if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter((h["block"], h["year"]) for h in H), sum(h["unclear"] for h in H))
    for h in H:
        if h["block"] == "named" and h["year"] == 2026: print(h["law"], "open" if h["unclear"] else "", h["kind"])
