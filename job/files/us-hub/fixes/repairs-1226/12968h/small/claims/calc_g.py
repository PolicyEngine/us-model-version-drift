"""This round's own calculation of Montana's benefit, written from the 2025 code (39-51-201(2) and (3), 2101, 2104(1)(c), 2105, 2107, 2201, 2202, 2204) and the help text of mt_ui. In half dollars, so every amount is a whole number. Imports nothing.
statute(claim)       the benefit by year, week by week
january(e, y)        what the model gives without a start day (main)
benefit(e, y, cap)   what the model should give for the entries; cap=False is 6ade61da, cap=True 2112e427, cap="pay" the commit of step 5
covered=None: nobody in the run has the pay since the earlier paid year entered for that year"""
from datetime import date, timedelta
# first day, minimum, maximum, average annual wage in cents
TABLE = ((date(2026, 7, 1), 239, 804, 6198712), (date(2025, 7, 1), 228, 767, 5910664), (date(2024, 7, 1), 217, 732, 5639342), (date(1, 1, 1), 207, 698, 5379328))

def standing(h, s, b, day):
    """(weekly amount, maximum in half dollars, pay needed after a paid year in cents); zeros without qualifying wages"""
    _, low, high, annual = next(r for r in TABLE if r[0] <= day)
    enough = h > 0 and ((b * 2 >= h * 3 and b * 100 >= annual * 7) or b * 2 >= annual)
    if not enough: return 0, 0, 0
    weekly = max(low, min(high, max(b // 10000, (h + s) * 19 // 100000)))
    steps = min(max((4 * b - 4 * h) // h, 0), 8)   # quarters above a ratio of 1
    return weekly, 2 * weekly * (8 + 2 * steps), min((3 * h + 12) // 13, 600 * weekly)

def one_week(weekly, earned):
    """half dollars for a week with earnings in cents; None if it is no week of unemployment"""
    if weekly == 0 or earned >= 200 * weekly: return None
    return max(2 * weekly - max(earned // 100 - weekly // 4, 0), 0)

def statute(c):
    start = c["start"] if isinstance(c["start"], date) else date.fromisoformat(c["start"])
    weekly, rest, need = standing(c["h"], c["s"], c["b"], start); pay = c["pay_at_filing"]; waited = False; got = {}
    for y, what, cents, n in c["events"]:
        got.setdefault(y, 0)
        if what == "work": pay += cents; continue
        for _ in range(n):
            worth = one_week(weekly, cents) if (pay >= need or not c["paid_before"]) else None
            pay += cents
            if worth is None: continue
            if waited: worth = min(worth, rest); got[y] += worth; rest -= worth
            waited = True
    return got

def start_of(x, y): return date(y, 1, 1) + timedelta(days=x["day"] and (max(x["day"], -371) if x["day"] < 0 else x["day"] - 1))

def terms_on(x, day):
    weekly, most, need = standing(x["h"], x["s"], x["b"], day)
    passes = weekly > 0 and ((x["covered"] or 0) >= need or not x["was_paid"])
    return weekly, passes, (one_week(weekly, x["earned"]) or 0) if passes else 0, most if passes else 0

def january(e, y):
    _, _, wk, most = terms_on(e[y], date(y, 1, 1)); return min(wk * max(e[y]["weeks"] - 1, 0), most)

def last_year_of_claim(e, y, cap):
    """last year's entries if they describe the claim (a blank day replaced by the claim's own first day), or None"""
    x, l = e[y], e.get(y - 1)
    if x["day"] >= 0 or l is None or l["weeks"] is None: return None
    begun = start_of(x, y)
    if abs((begun - start_of(l, y - 1)).days) >= 364: return None
    if l["day"]: return l
    if (x["was_paid"] and not l["was_paid"]) or any(x[k] != l[k] for k in "hsb"): return None
    sundays = (date(y, 1, 1) - begun).days; started = sundays // 7 + (sundays % 7 > 0)
    if cap and l["weeks"] > started: return None
    return dict(l, day=(begun - date(y - 1, 1, 1)).days + 1) if begun.year == y - 1 else l

def paid_by_january(e, y, cap):
    x = e[y]
    if x["day"] >= 0: return 0
    if x.get("paid_entered") is not None: return x["paid_entered"] / 50
    l = last_year_of_claim(e, y, cap)
    if l is None: return 0
    then = {**{q: v for q, v in e.items() if q < y - 1}, y - 1: l}
    return benefit(then, y - 1, cap) + paid_by_january({q: v for q, v in e.items() if q < y}, y - 1, cap)

def benefit(e, y, cap=True):
    x = e[y]; _, passes, wk, most = terms_on(x, start_of(x, y))
    if not passes: return 0
    if x["day"] >= 0: return min(wk * max(x["weeks"] - 1, 0), most)
    paid = paid_by_january(e, y, cap); l = last_year_of_claim(e, y, cap); week = shown = False
    if l:
        w, _, lwk, _ = terms_on(l, start_of(l, y - 1)); week = lwk > 0 and l["weeks"] >= 1; shown = w > 0
    if cap == "pay" and l and l["was_paid"] and l["covered"] is None and l["weeks"] >= 1 and paid <= 0:
        # last year's pay is left out: nothing shows whether its weeks counted. With one week the whole maximum is left.
        least = min(wk * max(x["weeks"] - 1, 0), most) if l["weeks"] <= 1 or x.get("paid_entered") is not None else 0
        return min(max(january(e, y), least), wk * x["weeks"], most)
    new_history = bool(l) and x["was_paid"] and not l["was_paid"]
    waited = paid > 0 or (week and not new_history); open_week = week and new_history and paid <= 0
    own = min(wk * max(x["weeks"] - (not waited), 0), max(most - paid, 0))
    if paid > 0 or (shown and not open_week): return own
    least = own if open_week or x.get("paid_entered") is not None else 0
    return min(max(january(e, y), least), wk * x["weeks"], most)
