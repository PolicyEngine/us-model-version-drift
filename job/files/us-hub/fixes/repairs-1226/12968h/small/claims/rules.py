"""Montana UI worked out by hand rules, in whole cents and exact fractions. Nothing here imports the model.

law(claim)            what the statute pays, week by week (MCA 39-51-2101, 2104(1)(c), 2105, 2107, 2201, 2202, 2204)
model(entries, year, version)   what the formula of a version should give for the entries: main, head (f1d156a5), new (dc9b817f), twins (a design that was dropped), held (ac80f13a) or now (this commit)
"""
import datetime as dt
from fractions import Fraction as F
from math import ceil, floor

AMOUNTS = [  # benefit years that begin on or after: minimum, maximum, average annual wage
    (dt.date(2023, 7, 1), 207, 698, F("53793.28")),
    (dt.date(2024, 7, 1), 217, 732, F("56393.42")),
    (dt.date(2025, 7, 1), 228, 767, F("59106.64")),
    (dt.date(2026, 7, 1), 239, 804, F("61987.12")),
]
WEEKS = [(F(3), 24), (F(11, 4), 22), (F(5, 2), 20), (F(9, 4), 18), (F(2), 16), (F(7, 4), 14), (F(3, 2), 12), (F(5, 4), 10), (F(1), 8)]


CAP = True  # last year's weeks must fit before January 1, at the new commit


def amounts(day):
    got = AMOUNTS[0]
    for row in AMOUNTS:
        if day >= row[0]:
            got = row
    return got[1:]


def terms(h, s, b, day):
    """(weekly amount, most the benefit year can pay, pay needed after an earlier paid year) for wages in cents; zeros if they don't qualify."""
    low, high, annual = amounts(day)
    if h <= 0:
        return 0, 0, None
    qualifies = (2 * b >= 3 * h and F(b, 100) >= F(7, 100) * annual) or F(b, 100) >= F(1, 2) * annual
    if not qualifies:
        return 0, 0, None
    weekly = max(floor(F(b, 100) * F(1, 100)), floor(F(h + s, 100) * F(19, 1000)))
    weekly = min(max(weekly, low), high)
    ratio = F(b, h)
    weeks = next(n for line, n in WEEKS if ratio >= line)
    return weekly, weekly * weeks, min(ceil(F(3, 13) * h), 600 * weekly)


def a_week(weekly, earned):
    """Pay for one week with earnings in cents: None if the week isn't a week of unemployment."""
    if earned >= 200 * weekly:
        return None
    over = max(earned // 100 - weekly // 4, 0)
    return max(F(weekly) - F(over, 2), F(0))


def law(c):
    """Follow the claim week by week. Returns {year: benefit}, {year: weeks after the test is met}, the year of the waiting week, facts."""
    weekly, most, need = terms(c["h"], c["s"], c["b"], c["start"])
    pay, left, served = c["pay_at_filing"], F(most), None
    paid, counted = {}, {}
    for year, kind, amount, number in c["events"]:
        paid.setdefault(year, F(0)); counted.setdefault(year, 0)
        if kind == "work":
            pay += amount
            continue
        for _ in range(number):
            meets = weekly > 0 and (not c["paid_before"] or pay >= need)
            if meets:
                counted[year] += 1
                worth = a_week(weekly, amount)
                if worth is not None:
                    if served is None:
                        served = year
                    else:
                        now = min(worth, left)
                        paid[year] += now
                        left -= now
            pay += amount
    return paid, counted, served


def model(e, year, version):
    """e: {year: entries}. Entries: h, s, b, weeks, earned, day, was_paid, covered, income, and paid_entered (None if not entered)."""
    x = e[year]
    new_year = dt.date(year, 1, 1)

    def start(y):
        day = e[y]["day"] if y in e else 0
        first = dt.date(y, 1, 1)
        if day < 0:
            return first - dt.timedelta(days=min(-day, 371))
        return first + dt.timedelta(days=max(day, 1) - 1)

    began = new_year if version == "main" else start(year)
    weekly, most, need = terms(x["h"], x["s"], x["b"], began)
    ok = weekly > 0 and (not x["was_paid"] or x["covered"] >= need)
    if version == "main":
        worth = a_week(weekly, x["earned"]) if ok else None
        return min((worth or 0) * max(x["weeks"] - 1, 0), F(most)) if ok else F(0)
    earlier = x["day"] < 0
    if version in ("held", "now", "final") and earlier:
        return held(e, year, version)
    # A year without entries has start day 0, which reads January 1.
    same = earlier and abs((start(year) - start(year - 1)).days) < 364
    last = e.get(year - 1)
    already = F(0)
    if earlier:
        if x.get("paid_entered") is not None:
            already = F(x["paid_entered"], 100)
        elif same and last:
            already = model({year - 1: last}, year - 1, version)
    if version == "twins" and earlier:
        shows = already > 0
        if same and last:
            w, _, n = terms(last["h"], last["s"], last["b"], start(year - 1))
            shows = shows or w > 0   # last year's entries describe this claim
        if not x["was_paid"] and not shows:
            return model(e, year, "main")
    waiting = 1
    if earlier:
        if version == "twins":
            waiting = 0 if already > 0 else 1
            if same and last and (last["was_paid"] or not x["was_paid"]) and last["weeks"] >= 1:
                w, _, n = terms(last["h"], last["s"], last["b"], start(year - 1))
                if w > 0 and (not last["was_paid"] or last["covered"] >= n) and a_week(w, last["earned"]) is not None:
                    waiting = 0
        elif not x["was_paid"]:
            waiting = 0
        elif version == "new":
            waiting = 1
            if already > 0:
                waiting = 0
            if same and last and last["was_paid"] and last["weeks"] >= 1:
                w, _, n = terms(last["h"], last["s"], last["b"], start(year - 1))
                if w > 0 and last["covered"] >= n and a_week(w, last["earned"]) is not None:
                    waiting = 0
        else:  # head, f1d156a5
            other = max(x["income"] - x["earned"] * x["weeks"], 0)
            before = x["covered"] - other if other <= x["covered"] else x["covered"]
            if same and last and last["was_paid"]:
                before = last["covered"]
            has = weekly > 0 and before >= need
            waiting = 1 if already <= 0 and not has else 0
    if not ok:
        return F(0)
    worth = a_week(weekly, x["earned"]) or 0
    return min(worth * max(x["weeks"] - waiting, 0), max(F(most) - already, F(0)))


def on(x, began):
    """Weekly amount, most, a week's pay, whether the base-period tests and the test for a later year are met, for the amounts of one day."""
    weekly, most, need = terms(x["h"], x["s"], x["b"], began)
    later = not x["was_paid"] or (weekly > 0 and x["covered"] >= need)
    ok = weekly > 0 and later
    return dict(weekly=weekly, most=F(most) if ok else F(0), week=(a_week(weekly, x["earned"]) or F(0)) if ok else F(0), base=weekly > 0, later=later, ok=ok)


def one_claim(e, year, version):
    """Whether last year's entries describe this year's claim: two start days less than 52 weeks apart. At this commit a blank day last year also needs entries that fit one claim."""
    x, last = e[year], e.get(year - 1)
    if x["day"] >= 0 or not last:
        return False
    first = lambda y: dt.date(y, 1, 1) + (dt.timedelta(days=-min(-e[y]["day"], 371)) if e[y]["day"] < 0 else dt.timedelta(days=max(e[y]["day"], 1) - 1))
    if abs((first(year) - first(year - 1)).days) >= 364:
        return False
    if version == "final" and last["weeks"] is None:
        return False
    if version in ("now", "final") and last["day"] == 0:
        room = -(-min(-x["day"], 371) // 7)
        if CAP and version == "final" and last["weeks"] > room:
            return False
        return not (x["was_paid"] and not last["was_paid"]) and all(x[k] == last[k] for k in "hsb")
    return True


def before(e, year, version):
    """What the claim was paid before the year: the amount entered, or the model's own of the years before, if they describe the same claim."""
    x, last = e[year], e.get(year - 1)
    if x["day"] >= 0:
        return F(0)
    if x.get("paid_entered") is not None:
        return F(x["paid_entered"], 100)
    return model(at_own_day(e, year, version), year - 1, version) + before(e, year - 1, version) if one_claim(e, year, version) else F(0)


def at_own_day(e, year, version):
    """At the final commit a blank day last year is the claim's own first day, for last year's limits."""
    if version != "final" or e[year - 1]["day"] != 0:
        return e
    in_last_year = (dt.date(year, 1, 1) - dt.date(year - 1, 1, 1)).days - min(-e[year]["day"], 371) + 1
    return {**e, year - 1: dict(e[year - 1], day=max(in_last_year, 0))}


def held(e, year, version):
    """A claim from the year before at ac80f13a (held) and at this commit (now)."""
    x, last = e[year], e.get(year - 1)
    first = lambda y: dt.date(y, 1, 1) + (dt.timedelta(days=-min(-e[y]["day"], 371)) if e[y]["day"] < 0 else dt.timedelta(days=max(e[y]["day"], 1) - 1))
    same = one_claim(e, year, version)
    own, january = on(x, first(year)), on(x, dt.date(year, 1, 1))
    entered, described, served, open_week = x.get("paid_entered"), False, False, False
    already = before(e, year, version)
    if same:
        e2 = at_own_day(e, year, version); last = e2[year - 1]; day = last["day"]
        then = on(last, dt.date(year - 1, 1, 1) + dt.timedelta(days=max(day, 1) - 1 if day >= 0 else -min(-day, 371))); described = then["weekly"] > 0
        served = (last["was_paid"] or not x["was_paid"]) and last["weeks"] >= 1 and then["week"] > 0
        open_week = version == "final" and already <= 0 and x["was_paid"] and not last["was_paid"] and last["weeks"] >= 1 and then["week"] > 0
    waiting = 0 if already > 0 or served else 1
    if not own["ok"]:
        return F(0)
    benefit = min(own["week"] * max(x["weeks"] - waiting, 0), max(own["most"] - already, F(0)))
    if already > 0 or (described and not open_week):
        return benefit
    from_january = min(january["week"] * max(x["weeks"] - 1, 0), january["most"])
    least = benefit if entered is not None or open_week or (version == "held" and january["base"] and not january["later"]) else F(0)
    return min(max(from_january, least), min(own["week"] * x["weeks"], own["most"]))
