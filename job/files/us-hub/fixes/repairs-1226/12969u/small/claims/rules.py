"""Kansas UI by hand, in whole cents and exact fractions. Nothing here imports the model.

law(claim)                 week by week, K.S.A. 44-703(d)(m), 44-704(b)(c)(d)(f)(g)(j), 44-705(d)(1)(e)
model(entries, y, version) what a version's formula should give for the entries: main, prev (own amounts), held (a83c77f0 and 817ae8c1), literal (last year with a blank day needs the same three wages and no new paid earlier year) now (370d0e8e: the same three wages and the same claim history) or final (now, plus step 9: last year from the claim's own first day and history, and only with its weeks entered)

A claim: start, h/t/q (full record in cents, quarters), lh/lt/lq (wages left), prior, received, insured (cents, at filing), out: {year: (weeks, weekly earnings in cents)}.
Entries of a year: h, t, q, lh, lt, lq, prior, received, insured, weeks, earned, day, paid_entered (cents or None).
"""
import datetime as dt
from fractions import Fraction as F
from math import ceil, floor
LIMITS = [(dt.date(2021, 7, 1), 135, 540), (dt.date(2022, 7, 1), 140, 560), (dt.date(2023, 7, 1), 147, 589), (dt.date(2024, 7, 1), 153, 612), (dt.date(2025, 7, 1), 159, 637), (dt.date(2026, 7, 1), 165, 663)]


def limits(day):
    return [row[1:] for row in LIMITS if row[0] <= day][-1]


def weekly(high, day):
    low, top = limits(day)
    return floor(min(max(F(high, 100) * F(17, 400), low), top))


def a_week(w, earned):
    """Pay for one week, 0 if it is no week of unemployment (earnings of the weekly amount or more)."""
    e = F(earned, 100)
    return 0 if e >= w else floor(w - max(e - F(w, 4), 0))


def terms(x, day):
    """For the amounts of one day: weekly amount, whether the later-year test and then the wage tests are met, and the most the claim can pay."""
    later = not (x["prior"] or x["received"]) or x["insured"] >= 800 * weekly(x["h"], day)
    h, t, q = (x["h"], x["t"], x["q"]) if later else (x["lh"], x["lt"], x["lq"])
    w = weekly(h, day)
    ok = h > 0 and q >= 2 and t >= 3000 * w and (not x["received"] or x["insured"] > 0)
    return dict(w=w, later=later, ok=ok, most=floor(min(F(16 * w), F(t, 300))) if ok else 0)


def law(c):
    """{year: benefit}, {year: weeks paid}, and the year of the waiting week."""
    z = terms(c, c["start"]); paid, n, served, got, used = {}, 0, None, 0, {}
    for y, (weeks, earned) in sorted(c["out"].items()):
        paid[y] = used[y] = 0
        for _ in range(weeks):
            worth = a_week(z["w"], earned) if z["ok"] else 0
            if not worth: continue
            if served is None: served = y; continue
            if n == 16 or got == z["most"]: continue
            now = min(worth, z["most"] - got); got += now; paid[y] += now; n += 1; used[y] += 1
    return paid, used, served


def first_day(e, y):
    day = e[y]["day"] if y in e else 0
    return dt.date(y, 1, 1) + dt.timedelta(days=-min(-day, 366) if day < 0 else max(day, 1) - 1)


def state(e, y, version):
    """The model's variables for one year."""
    if y not in e: return dict(ok=False, pay=0, paid=0, already=0, weeks_before=0, waiting=1, weeks=0)
    x, jan = dict(e[y], weeks=e[y]["weeks"] or 0), dt.date(y, 1, 1); earlier = x["day"] < 0 and version != "main"
    z = terms(x, jan if version == "main" else first_day(e, y)); pay = a_week(z["w"], x["earned"]) if z["ok"] else 0
    same = earlier and abs((first_day(e, y) - first_day(e, y - 1)).days) < 364
    if same and version in ("now", "literal", "final") and (y - 1 not in e or e[y - 1]["day"] == 0): same = y - 1 in e and fits(e[y - 1], x, version)
    weeks_known = same and e[y - 1]["weeks"] is not None if y - 1 in e else False
    if same and version == "final":    # last year from the claim's own first day and this year's history, if they are missing there
        own = (first_day(e, y) - dt.date(y - 1, 1, 1)).days + 1; history = ("prior", "received", "insured", "lh", "lt", "lq")
        if own > 0 and (e[y - 1]["day"] == 0 or any(x[k] and not e[y - 1][k] for k in ("prior", "received"))): e = {**e, y - 1: {**e[y - 1], "day": own, **{k: x[k] for k in history}}}
    last = state(e, y - 1, version) if same else None
    entered = x["paid_entered"] if earlier else None
    already = 0 if not earlier else F(entered, 100) if entered is not None else last["paid"] + last["already"] if same else 0
    before = 0
    if already > 0:
        before = ceil(F(already) / z["w"]) if entered is not None else 0
        if same:
            took = min(last["paid"], already) if entered is not None else last["paid"]
            before = max(before, ceil(F(took) / (last["pay"] or z["w"])) + last["weeks_before"])
    waiting = 0 if already > 0 or (same and last["pay"] > 0 and last["weeks"] >= last["waiting"]) else 1
    out = dict(ok=z["ok"], pay=pay, already=already, weeks_before=before, waiting=waiting, weeks=x["weeks"], shown=not earlier or already > 0 or (same and last["ok"] and (weeks_known or version != "final")), z=z)
    benefit = min(min(max(x["weeks"] - waiting, 0), max(16 - before, 0)) * pay, max(z["most"] - already, 0)) if z["ok"] else 0
    if version in ("held", "now", "literal", "final") and z["ok"] and not out["shown"]:
        j = terms(x, jan); from_january = min(min(max(x["weeks"] - 1, 0), 16) * (a_week(j["w"], x["earned"]) if j["ok"] else 0), j["most"])
        most = min(min(x["weeks"], 16) * pay, z["most"])
        out["kind"] = kind(z, j); least = benefit if entered is not None or out["kind"] in KEEPS else 0
        benefit = min(max(from_january, least), most)
    out["paid"] = benefit if x.get("typed") is None else F(x["typed"], 100)    # typed: ks_ui itself entered for the year, in cents
    return out


def fits(last, this, version):
    """Whether last year's entries, with a blank start day, can describe this year's claim."""
    same = ("h", "t", "q") + (("prior", "received", "insured") if version in ("now", "final") else ())
    only_paid = version == "final" and (last.get("typed") or 0) > 0 and last["h"] == 0 and not (this["prior"] or this["received"])
    return only_paid or (last["received"] or not this["received"]) and all(last[k] == this[k] for k in same)


KEEPS = set()   # the kinds that keep their own amounts with nothing entered


def kind(z, j):
    """How January's amounts treat a claim that is good on its own amounts."""
    if (z["w"], z["ok"], z["later"], z["most"]) == (j["w"], j["ok"], j["later"], j["most"]): return "same amounts"
    if z["later"] and not j["later"]: return "January's eight-times test fails, " + ("paid on the wages left" if j["ok"] else "nothing paid")
    if z["ok"] and not j["ok"]: return "January's 30-times test fails"
    return "other limit"


def model(e, y, version):
    return state(e, y, version)["paid"]
