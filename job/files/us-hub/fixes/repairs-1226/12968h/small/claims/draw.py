"""Draw invented Montana claims, follow each by law, and write the entries that a careful user makes. python3 -I draw.py <number> -> claims.json"""
import sys, pathlib, json, random, datetime as dt
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from rules import *

R = random.Random(20261226)


def cents(x):
    return int(round(x)) * 100 if R.random() < 0.7 else int(round(x * 100))


def wages():
    h = cents(R.choice([R.uniform(1500, 9000), R.uniform(9000, 20000), R.uniform(20000, 34000)]))
    s = R.choice([0, h, *[int(h * R.random()) for _ in range(6)]])
    q3 = R.choice([0, 0, int(s * R.random()), s])
    q4 = R.choice([0, 0, int(q3 * R.random())])
    return h, s, h + s + q3 + q4


def sunday_on_or_after(day):
    return day + dt.timedelta(days=(6 - day.weekday()) % 7)


def draw():
    year = R.choice([2026, 2027])
    new_year = dt.date(year, 1, 1)
    kind = R.choices(["earlier", "this", "blank earlier", "blank this"], [55, 22, 11, 12])[0]
    earlier = kind.endswith("earlier")
    if earlier:
        first = sunday_on_or_after(dt.date(year - 1, 1, 12))
        start = first + dt.timedelta(days=7 * R.randrange(0, 51))
        while start >= new_year:
            start -= dt.timedelta(days=7)
    else:
        first = sunday_on_or_after(new_year)
        start = first + dt.timedelta(days=7 * R.randrange(0, 42 if year == 2026 else 25))
    h, s, b = wages()
    paid_before = R.random() < 0.6
    weekly, most, need = terms(h, s, b, start)
    w = weekly or 300
    need = need or 600 * w

    def earned():
        if R.random() < 0.6:
            return 0
        top = R.choices([1.9, 2.4], [92, 8])[0]
        return cents(w * R.uniform(0.1, top))

    g_last, g_this = earned(), earned()
    before = (new_year - start).days // 7 if earlier else 0
    room = 52 - before if earlier else min(((dt.date(year, 12, 31) - start).days + 1) // 7, 52)
    n_out = R.choice([0, 0, 1, 1, 2, 3, 5, 7, 10, 16, 24]); n_out = min(n_out, before)
    m_out = min(R.choice([1, 2, 3, 5, 6, 7, 8, 10, 14, 20]), room)
    n_first = R.randint(0, n_out) if R.random() < 0.5 else 0
    m_first = R.randint(0, m_out) if R.random() < 0.4 else 0
    # Covered pay: at filing, worked off before January 1, and worked off after it.
    met = R.choice(["at filing", "at filing", "before new year", "in the new year", "in the new year", "never"])
    if met == "at filing":
        filing, work_last, work_this = need * R.uniform(1, 2), need * R.choice([0, 0, R.random()]), need * R.choice([0, 0, R.random()])
    elif met == "before new year":
        filing, work_last, work_this = need * R.uniform(0, 0.9), need * R.uniform(0.5, 1.5), need * R.choice([0, 0, R.random()])
    elif met == "in the new year":
        filing, work_last, work_this = need * R.uniform(0, 0.6), need * R.choice([0, 0.2, 0.3]), need * R.uniform(0.3, 1.5)
    else:
        filing, work_last, work_this = need * R.uniform(0, 0.5), need * R.choice([0, 0.2]), need * R.choice([0, 0.2])
    filing, work_last, work_this = (cents(x / 100) for x in (filing, work_last, work_this))
    if not earlier:
        work_last = 0; n_out = n_first = 0
    events = []
    if earlier:
        events += [(year - 1, "out", g_last, n_first), (year - 1, "work", work_last, 0), (year - 1, "out", g_last, n_out - n_first)]
    events += [(year, "out", g_this, m_first), (year, "work", work_this, 0), (year, "out", g_this, m_out - m_first)]
    c = dict(h=h, s=s, b=b, start=start, paid_before=paid_before, pay_at_filing=filing, events=events)
    paid, counted, served = law(c)
    # What the user enters.
    blank = kind.startswith("blank")
    covered_last = filing + work_last + g_last * n_out
    covered = covered_last + work_this + g_this * m_out
    never = weekly == 0 or (paid_before and counted.get(year, 0) == 0)
    entries = {year: dict(h=h, s=s, b=b, weeks=m_out if never else counted[year], earned=g_this,
                          day=0 if blank else -(new_year - start).days if earlier else (start - new_year).days + 1,
                          was_paid=paid_before, covered=covered if paid_before else 0, income=work_this + g_this * m_out + (0 if earlier else filing // 2),
                          paid_entered=None)}
    last = "none"
    if earlier:
        last = R.choices(["same claim", "claim before it", "none"], [50, 6 if paid_before else 0, 44])[0]
        jan = dt.date(year - 1, 1, 1)
        if last == "same claim":
            entries[year - 1] = dict(h=h, s=s, b=b, weeks=counted[year - 1], earned=g_last, day=(start - jan).days + 1, was_paid=paid_before,
                                     covered=covered_last if paid_before else 0, income=work_last + g_last * n_out + filing // 2, paid_entered=None)
        elif last == "claim before it":
            old = start - dt.timedelta(days=364)
            entries[year - 1] = dict(h=h, s=s, b=b, weeks=R.choice([2, 4, 8]), earned=0, day=-(jan - old).days if old < jan else (old - jan).days + 1,
                                     was_paid=False, covered=0, income=work_last, paid_entered=None)
        if R.random() < 0.25 and not blank:
            entries[year]["paid_entered"] = int(paid.get(year - 1, 0) * 100)
    return dict(year=year, kind=kind, start=str(start), paid_before=paid_before, met=met, last=last, served=served, weekly=weekly, most=most,
                law=float(paid.get(year, 0)), law_last=float(paid.get(year - 1, 0)), entries=entries)


claims = [draw() for _ in range(int(sys.argv[1]))]
json.dump(claims, open(pathlib.Path(__file__).parent / "claims.json", "w"))
print(len(claims))
