"""Made-up Kansas claims: each is followed by law week by week, and the entries are those of a careful user. draws(n, seed) -> list"""
import random
from rules import *


def sunday(day): return day + dt.timedelta(days=(6 - day.weekday()) % 7)


def draw(R, only_earlier=False):
    cents = lambda x: int(round(x)) * 100 if R.random() < .7 else int(round(x * 100))
    y = R.choice([2026, 2027]); new_year = dt.date(y, 1, 1)
    kind_ = "earlier" if only_earlier else R.choices(["earlier", "this", "blank earlier", "blank this"], [55, 22, 11, 12])[0]; earlier = kind_.endswith("earlier")
    start = sunday(dt.date(y - 1, 1, 7)) + dt.timedelta(7 * R.randrange(51)) if earlier else sunday(new_year) + dt.timedelta(7 * R.randrange(42 if y == 2026 else 25))
    while earlier and start >= new_year: start -= dt.timedelta(7)
    # wages: near the minimum, between, and near or above the maximum
    q = R.choice([2, 2, 3, 4, 1]) if R.random() < .97 else 1
    h = cents(R.choice([R.uniform(2300, 4200), R.uniform(4200, 14500), R.uniform(14500, 16500), R.uniform(15000, 30000)]))
    parts = [h] + [int(h * R.choice([R.uniform(.05, 1), R.uniform(.1, .5)])) for _ in range(q - 1)]
    if R.random() < .25 and q >= 2:    # a total around 30 times the weekly amount
        line = 3000 * weekly(h, start); parts = [h] + [max(1, int((line * R.uniform(.98, 1.06) - h) / (q - 1)))] * (q - 1)
        if max(parts) > h: parts = [h] + [h] * (q - 1)
    prior = R.random() < .5; received = prior and R.random() < .7
    lost = R.choice([1, 1, 2]) if q > 1 else 1; left = parts[:]; R.shuffle(left)
    left = sorted(left[lost:] + [p // 3 for p in left[:lost] if R.random() < .3], reverse=True) if prior else []
    c = dict(start=start, h=h, t=sum(parts), q=q, lh=max(left, default=0), lt=sum(left), lq=len(left), prior=prior, received=received, insured=0)
    if prior:
        need = 800 * weekly(h, start)
        c["insured"] = R.choice([need, need - 1, 0, int(need * R.uniform(0, 1)), int(need * R.uniform(1, 1.05)), int(need * R.uniform(1, 2)), int(need * R.uniform(1, 2))])
    if not terms(c, start)["ok"] and R.random() < .75: return draw(R, only_earlier)   # most claims meet the wage tests
    w = terms(c, start)["w"]
    earned = lambda: 0 if R.random() < .6 else cents(w * R.choices([R.uniform(.05, .98), R.uniform(1, 1.2)], [92, 8])[0])
    before = (new_year - start).days // 7 if earlier else 0
    n_last = min(R.choice([0, 0, 1, 1, 2, 3, 5, 7, 10, 16, 24]), before); n_this = min(R.choice([1, 2, 3, 5, 6, 7, 8, 10, 14, 20]), max(52 - before, 1))
    c["out"] = {y - 1: (n_last, earned()), y: (n_this, earned())} if earlier else {y: (n_this, earned())}
    return finish(c, y, R, blank=kind_.startswith("blank"))


def finish(c, y, R, blank=False, last=None, enter=None, note=True):
    """What the user enters. last: same claim, claim before it or none. enter: whether the amount paid before the year is entered."""
    new_year = dt.date(y, 1, 1); earlier = c["start"] < new_year; paid, used, served = law(c)
    base = {k: c[k] for k in ("h", "t", "q", "lh", "lt", "lq", "prior", "received", "insured")}
    entry = lambda yy: dict(base, weeks=c["out"][yy][0], earned=c["out"][yy][1], paid_entered=None, day=(c["start"] - dt.date(yy, 1, 1)).days + (1 if c["start"] >= dt.date(yy, 1, 1) else 0))
    e = {y: entry(y)}
    if blank: e[y]["day"] = 0
    last = last or (R.choices(["same claim", "claim before it", "none"], [50, 6 if c["prior"] else 0, 44])[0] if earlier else "none")
    if last == "same claim": e[y - 1] = entry(y - 1)
    elif last == "claim before it":
        old = c["start"] - dt.timedelta(364); jan = dt.date(y - 1, 1, 1)
        e[y - 1] = dict(base, prior=False, received=False, insured=0, lh=0, lt=0, lq=0, weeks=R.choice([2, 4, 8]), earned=0, paid_entered=None, day=(old - jan).days + (1 if old >= jan else 0))
    if earlier and not blank and (enter if enter is not None else R.random() < .25):
        e[y]["paid_entered"] = paid[y - 1] * 100
        # The notes ask for only the weeks that can still be paid, if last year is not entered.
        if note and paid[y - 1] and last != "same claim": e[y]["weeks"] = min(e[y]["weeks"], 16 - used[y - 1])
    return dict(c=c, y=y, e=e, blank=blank, earlier=earlier, last=last, law=paid[y], law_last=paid.get(y - 1, 0), used=used, served=served)


def group(d):
    """The kinds of the list: what the entries show about the time before the year."""
    x = d["e"][d["y"]]
    if x["day"] == 0 or (x["day"] > 0 and d["earlier"]): return ("day left blank", "")
    if x["day"] > 0: return ("begins in the year", "")
    s = state(d["e"], d["y"], "held")
    if s["shown"]: return ("shown", "amount entered" if x["paid_entered"] else "last year entered")
    how = "zero entered" if x["paid_entered"] == 0 else "nothing entered"
    return (how, s.get("kind") or "refused on its own amounts")


def possible(d):
    """A quarter with wages holds at least a cent. The draw can give an empty one, which the model refuses."""
    c = d["c"]; return c["t"] >= c["h"] + c["q"] - 1 and (c["lq"] == 0 or c["lt"] >= c["lh"] + c["lq"] - 1)


def draws(n, seed, **k):
    R = random.Random(seed); return [d for d in (draw(R, **k) for _ in range(n)) if possible(d)]
