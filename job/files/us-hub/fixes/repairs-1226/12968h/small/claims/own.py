"""My own arithmetic for Montana's unemployment pay. Whole cents and half dollars as fractions. Imports nothing of the builder's.
law_weeks: follow a claim week by week by the 2025 code. new_/main_: what each version of the formula should give for entries."""
import datetime as dt
from fractions import Fraction as Fr
JUL = [(2023, 207, 698, 5379328), (2024, 217, 732, 5639342), (2025, 228, 767, 5910664), (2026, 239, 804, 6198712)]
def limits(day):
    y = day.year if day >= dt.date(day.year, 7, 1) else day.year - 1
    return [r for r in JUL if r[0] <= max(y, 2023)][-1][1:]
def claim(h, s, b, day):
    """weekly amount, total for the benefit year in dollars, pay needed in cents after an earlier paid year"""
    lo, hi, aaw = limits(day)
    if h <= 0: return 0, 0, 0
    ratio = Fr(b, h)
    if not ((ratio >= Fr(3, 2) and Fr(b) >= Fr(7 * aaw, 100)) or Fr(b) >= Fr(aaw, 2)): return 0, 0, 0
    w = max(Fr(b, 10000), Fr((h + s) * 19, 100000)); w = w.numerator // w.denominator
    w = min(max(w, lo), hi)
    weeks = 8 + 2 * min(max((ratio - 1) // Fr(1, 4), 0), 8)
    need = min(Fr(3 * h, 13), Fr(600 * w))
    return w, w * weeks, need
def week(w, earned):
    if earned >= 200 * w: return None
    return max(Fr(w) - Fr(max(earned // 100 - w // 4, 0), 2), 0)
def law_weeks(c):
    st = c["start"] if isinstance(c["start"], dt.date) else dt.date.fromisoformat(c["start"])
    w, total, need = claim(c["h"], c["s"], c["b"], st); pay = c["pay_at_filing"]; left = Fr(total); waited = False; out = {}
    for y, kind, amount, k in c["events"]:
        out.setdefault(y, Fr(0))
        if kind == "work": pay += amount; continue
        for _ in range(k):
            ok = w > 0 and (not c["paid_before"] or pay >= need)
            v = week(w, amount) if ok else None
            if v is not None:
                if not waited: waited = True
                else: g = min(v, left); out[y] += g; left -= g
            pay += amount
    return out
def first(y, d): return dt.date(y, 1, 1) + dt.timedelta(days=(max(d, -371) if d < 0 else max(d, 1) - 1))
def terms_at(x, day):
    w, total, need = claim(x["h"], x["s"], x["b"], day); ok = w > 0 and (not x["was_paid"] or x["covered"] >= need)
    return w, (total if ok else 0), ((week(w, x["earned"]) or 0) if ok else 0), ok
def main_(e, y):
    w, total, wk, ok = terms_at(e[y], dt.date(y, 1, 1)); return min(Fr(wk) * max(e[y]["weeks"] - 1, 0), total)
def one(e, y, rule=True):
    x, l = e[y], e.get(y - 1)
    if x["day"] >= 0 or l is None or abs((first(y, x["day"]) - first(y - 1, l["day"])).days) >= 364: return False
    if rule and l["day"] == 0: return (l["was_paid"] or not x["was_paid"]) and all(x[k] == l[k] for k in "hsb")
    return True
def paid_(e, y, rule=True):
    x = e[y]
    if x["day"] >= 0: return Fr(0)
    if x.get("paid_entered") is not None: return Fr(x["paid_entered"], 100)
    return new_(e, y - 1, rule) + paid_(e, y - 1, rule) if one(e, y, rule) else Fr(0)
def new_(e, y, rule=True):
    x = e[y]; w, total, wk, ok = terms_at(x, first(y, x["day"]))
    if not ok: return Fr(0)
    paid = paid_(e, y, rule); same = one(e, y, rule); served = False; shown = paid > 0
    if same:
        l = e[y - 1]; lw, _, lwk, lok = terms_at(l, first(y - 1, l["day"]))
        shown = shown or lw > 0; served = (l["was_paid"] or not x["was_paid"]) and lwk > 0 and l["weeks"] >= 1
    wait = 0 if x["day"] < 0 and (paid > 0 or served) else 1
    own = min(Fr(wk) * max(x["weeks"] - wait, 0), max(total - paid, 0))
    if x["day"] >= 0 or shown: return own
    least = own if x.get("paid_entered") is not None else 0
    return min(max(main_(e, y), least), min(Fr(wk) * x["weeks"], total))

# ---- the commit of this round. weeks=None last year: nobody entered them.
def fit(e, y):
    x, l = e[y], e.get(y - 1)
    return l is not None and l["weeks"] is not None and one(e, y)
def last_own(e, y):
    """last year's entries, a blank day replaced by the claim's own first day if that day is in last year"""
    l = dict(e[y - 1])
    if l["day"] == 0:
        d = (first(y, e[y]["day"]) - dt.date(y - 1, 1, 1)).days + 1
        if d > 0: l["day"] = d
    return {**{q: x for q, x in e.items() if q < y - 1}, y - 1: l}
def paid_f(e, y):
    x = e[y]
    if x["day"] >= 0: return Fr(0)
    if x.get("paid_entered") is not None: return Fr(x["paid_entered"], 100)
    if not fit(e, y): return Fr(0)
    return new_f(last_own(e, y), y - 1) + paid_f({q: v for q, v in e.items() if q < y}, y - 1)
def new_f(e, y):
    x = e[y]; w, total, wk, ok = terms_at(x, first(y, x["day"]))
    if not ok: return Fr(0)
    if x["day"] >= 0: return min(Fr(wk) * max(x["weeks"] - 1, 0), Fr(total))
    paid = paid_f(e, y); week_then = False; shown = paid > 0; turned = False
    if fit(e, y):
        l = last_own(e, y)[y - 1]; lw, _, lwk, lok = terms_at(l, first(y - 1, l["day"]))
        week_then = lwk > 0 and l["weeks"] >= 1; turned = x["was_paid"] and not l["was_paid"]
        shown = shown or (lw > 0 and not (week_then and turned))
    served = paid > 0 or (week_then and not turned)
    own_ = min(Fr(wk) * max(x["weeks"] - (0 if served else 1), 0), max(total - paid, 0))
    if shown: return own_
    least = own_ if x.get("paid_entered") is not None or (week_then and turned) else 0
    return min(max(main_(e, y), least), min(Fr(wk) * x["weeks"], total))
