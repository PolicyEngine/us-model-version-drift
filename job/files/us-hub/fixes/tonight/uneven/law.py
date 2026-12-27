"""Unemployment pay in Montana and Kansas by law, week by week, in whole cents. Nothing here comes from the model's formulas.
Montana: MCA 39-51-2105 (wage tests), 2201 (weekly amount W, limits by the benefit year's first day), 2204 (maximum), 2104(1)(c) (one unpaid week), 2202 and 2101(1)(b)(ii) (weeks with earnings).
Kansas: K.S.A. 44-704(b) to (g) and (j), 44-703(m), 44-705(d) and (e).
Below: `main_rule` and `now_rule` are hand versions of what the model gives for the ENTRIES (weeks and one weekly amount for each year). They only check the runs and try out repairs."""
import datetime as dt, math
from fractions import Fraction as Fr


def at(table, day):
    return [v for d, v in table if d <= (day.year if day >= dt.date(day.year, 7, 1) else day.year - 1)][-1]


KSMAX, KSMIN = [(2022, 560), (2023, 589), (2024, 612), (2025, 637), (2026, 663)], [(2022, 140), (2023, 147), (2024, 153), (2025, 159), (2026, 165)]
MTMAX, MTMIN = [(2023, 698), (2024, 732), (2025, 767), (2026, 804)], [(2023, 207), (2024, 217), (2025, 228), (2026, 239)]
MTAAW = [(2023, 5379328), (2024, 5639342), (2025, 5910664), (2026, 6198712)]
NO_LIMIT = 10 ** 6
LIMITS = {"KS": (KSMIN, KSMAX), "MT": (MTMIN, MTMAX)}


def ks_terms(c, day):
    """Weekly amount, maximum, most weeks, on the limits of `day`. None if the wages don't qualify."""
    wba = min(max(425 * c["hq"] // 1000000, at(KSMIN, day)), at(KSMAX, day))
    return (wba, min(16 * wba, c["bp"] // 300), 16) if c["bp"] >= 3000 * wba and c["q"] >= 2 else None


def ks_week(wba, earn):
    """Dollars for a week with these earnings (cents). None: no week of unemployment."""
    if earn >= 100 * wba:
        return None
    return Fr(math.floor(Fr(100 * wba) - max(Fr(earn) - Fr(25 * wba), 0)) // 100)


def mt_terms(c, day):
    hq, h2, bp, aaw = c["hq"], c["h2"], c["bp"], at(MTAAW, day)
    if not ((2 * bp >= 3 * hq and 100 * bp >= 7 * aaw) or 2 * bp >= aaw):
        return None
    wba = min(max(bp // 10000, 19 * (hq + h2) // 100000, at(MTMIN, day)), at(MTMAX, day))
    weeks = 8 + 2 * min(max(math.floor(Fr(bp, hq) * 4) - 4, 0), 8)
    return wba, weeks * wba, NO_LIMIT


def mt_week(wba, earn):
    if earn >= 200 * wba:
        return None
    return max(Fr(wba) - Fr(max(earn // 100 - wba // 4, 0), 2), Fr(0))


RULES = {"KS": (ks_terms, ks_week), "MT": (mt_terms, mt_week)}


def pay(t, week, parts):
    """The benefit in each part of one benefit year. parts: lists of weekly earnings in cents, in order."""
    out, waited, paid, weeks = [], False, Fr(0), 0
    for part in parts:
        now = Fr(0)
        for earn in part:
            p = week(t[0], earn)
            if p is None:
                continue
            if not waited:
                waited = True
                continue
            if weeks < t[2]:
                p = min(p, t[1] - paid)
                paid, now, weeks = paid + p, now + p, weeks + (p > 0)
        out.append(float(now))
    return out


def weeks_to_the_maximum(state, t, seq):
    """How many weeks of `seq`, the waiting week included, until the claim is used up."""
    week, waited, paid, weeks = RULES[state][1], False, Fr(0), 0
    for i, earn in enumerate(seq, 1):
        p = week(t[0], earn)
        if p is None:
            continue
        if not waited:
            waited = True
            continue
        paid, weeks = paid + p, weeks + 1
        if paid >= t[1] or weeks >= t[2]:
            return i
    return len(seq)


def law(state, c, parts):
    t = RULES[state][0](c, c["day"])
    return pay(t, RULES[state][1], parts) if t else [0.0] * len(parts)


# ---- what the versions give for the entries ----
def one(state, t, earn):
    return RULES[state][1](t[0], earn) or Fr(0)


def total(t, weeks, p):
    return min(min(weeks, t[2]) * p, t[1])


def main_rule(state, c, e, y):
    """The published version and main: January 1's limits, a new waiting week, a new maximum."""
    t = RULES[state][0](c, dt.date(y, 1, 1))
    return float(total(t, max(e["n2"] - 1, 0), one(state, t, e["a2"]))) if t else 0.0


def now_rule(state, c, e, y, z1=None, z2=None, all_weeks=False):
    """The pull requests. e: n1, a1 (last year's weeks and weekly amount, None without them), n2, a2, and `paid`, the amount entered as paid before.
    all_weeks: a trial, all of last year's weeks after the waiting week count as paid beside an amount entered.
    z1, z2: a trial input, claimed weeks without earnings in each year; a1, a2 are then the average of the other weeks."""
    t = RULES[state][0](c, c["day"])
    if not t:
        return 0.0
    W, most, cap = t
    p2 = one(state, t, e["a2"])

    def year(n, p, z, room, left):
        n = min(max(n, 0), room)
        amount = n * p if z is None else min(z, n) * W + max(n - z, 0) * p
        return min(amount, left), n

    if c["day"].year == y:
        return float(year(e["n2"] - 1, p2, z2, cap, most)[0])
    known, p1, before, used = e.get("n1") is not None, Fr(0), Fr(0), 0
    if known:
        p1 = one(state, t, e["a1"])
        before, used = year(e["n1"] - 1, p1, z1, cap, most)
        if z1 is None:
            used = math.ceil(before / p1) if p1 else 0
    served = known and (p1 > 0 or bool(z1))
    if e.get("paid") is not None:
        full = math.ceil(Fr(e["paid"]) / W)
        by_model = min(before, Fr(e["paid"]))
        used = max(full, math.ceil(by_model / (p1 or W)) if known else 0)
        if known:
            used = max(e["n1"] - 1, full) if all_weeks else min(used, max(e["n1"] - 1, full))
        before = Fr(e["paid"])
        used = used if before > 0 else 0
    if before > 0 or known:
        wait = 0 if before > 0 or served else 1
        return float(year(e["n2"] - wait, p2, z2, max(cap - used, 0), max(most - before, 0))[0])
    j = RULES[state][0](c, dt.date(y, 1, 1))
    blank = total(j, max(e["n2"] - 1, 0), one(state, j, e["a2"])) if j else Fr(0)
    least = total(t, max(e["n2"] - 1, 0), p2) if e.get("paid") is not None else Fr(0)
    return float(min(max(blank, least), total(t, e["n2"], p2)))
