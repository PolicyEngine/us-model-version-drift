"""Made-up Delaware families for 2025 and 2026 with their entries, their true months and the lawful grant. No import of the model.

By hand from DSSM 4004.2, 4004.4, 4007 and 4008: the grant is half of the standard of need less countable income, at most the payment standard, without cents, nothing below $10.
"""

import random
from math import floor

FPG = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}  # one person, each more
OCT26 = {2: (1353, 324), 3: (1708, 405), 4: (2063, 488), 5: (2418, 570)}
PAY = {2: 270, 3: 338, 4: 407, 5: 475}
GROSS26 = {2: 2503, 3: 3160, 4: 3817, 5: 4473}
KEY = lambda y, m: f"{y}-{m:02}"
MONTHS = [(y, m) for y in (2024, 2025, 2026) for m in range(1, 13)]


def cycle(true):
    """The month of the cycle in each month of one earner's true history: (aid, wages, suspended, denied, record)."""
    number, off, out, before = 1, 0, [], None
    for i, (aid, wages, suspended, denied, record) in enumerate(true):
        if record:
            number, off = record, 0
        out.append(number)
        last = true[i - 1] if i else (False, 0, False, False, None)
        works = wages > 90 or (denied and last[0] and last[1] > 90)
        if number >= 5:
            number = min(number + 1, 13)
        elif suspended:
            number = 1 if last[2] else number
        elif record or (aid and works):
            number += 1
        else:
            number = 1
        off = 0 if (aid and not suspended) or record else off + 1
        if off >= 12:
            number = 1
    return out


def countable(wages, number, denied):
    if denied:
        return wages
    left = max(wages - 90, 0)
    if number <= 12:
        left = max(left - 30, 0)
    return left * 2 / 3 if number <= 4 else left


def law(year, size, earners):
    """earners: true histories over MONTHS."""
    numbers, total = [cycle(e) for e in earners], 0
    for i, (y, m) in enumerate(MONTHS):
        if y != year:
            continue
        one, more = FPG[y]
        need, most = (OCT26[size] if (y, m) >= (2026, 10) else ((one + more * (size - 1)) * 0.75 / 12, PAY[size]))
        limit = GROSS26[size] if (y, m) >= (2026, 10) else need * 1.85
        now = [e[i] for e in earners]
        counts = sum(countable(e[1], n[i], e[3]) for e, n in zip(now, numbers))
        known = any(earners[0][j][0] for j in range(max(i - 4, 0), i + 1))
        passes = counts < need if known else sum(max(e[1] - 90, 0) for e in now) < most
        if now[0][2] or sum(e[1] for e in now) >= limit or not passes:
            continue
        grant = floor(min((need - counts) / 2, most) + 1e-9)
        total += grant if grant >= 10 else 0
    return total


def home(kind, year, wages, aid, kids=1, second=None, high=None, suspended=(), denied=(), record=None, enter="receives_tanf", extra=None, pay=None):
    """wages: by year. aid: set of (year, month). high: {(y, m): monthly wages} entered by month. extra: more entries of the family."""
    high = high or {}
    record = record or {}
    def history(w, h):
        return [(k in aid, h.get(k, w[k[0]] / 12), k in suspended, k in denied, record.get(k)) for k in MONTHS]
    people = {"parent": {"age": 34, "employment_income_before_lsr": {str(y): w for y, w in wages.items()}}}
    if high:
        people["parent"]["de_tanf_gross_earned_income"] = {KEY(*k): v for k, v in high.items()}
    if denied:
        people["parent"]["de_tanf_earned_income_disregard_denied"] = {KEY(*k): True for k in denied}
    if record:
        people["parent"]["de_tanf_earned_income_disregard_month"] = {KEY(*k): v for k, v in record.items()}
    earners = [history(wages, high)]
    if second:
        people["second"] = {"age": 33, "employment_income_before_lsr": {str(y): w for y, w in second.items()}}
        earners.append([(a, second[k[0]] / 12, s, False, None) for k, (a, _, s, _, _) in zip(MONTHS, earners[0])])
    for i in range(kids):
        people[f"child{i}"] = {"age": 4 + 3 * i}
    unit = {enter: {KEY(*k): True for k in sorted(aid)}} if aid else {}
    if suspended:
        unit["de_tanf_earned_income_disregard_suspended"] = {KEY(*k): True for k in suspended}
    for name, more in (extra or {}).items():
        unit[name] = {**unit.get(name, {}), **more}
    size = len(people)
    return {"kind": kind, "year": year, "people": people, "unit": unit, "law": law(year, size, earners), "text": f"{size} people, wages {wages}" + (f" and {second}" if second else "") + (f", by month {people['parent'].get('de_tanf_gross_earned_income')}" if high else "") + f", {unit}" + (f", record {record}" if record else "") + (f", denied {sorted(denied)}" if denied else "")}


def span(start, end):
    return {k for k in MONTHS if start <= k <= end}


def all_homes():
    r, out = random.Random(20261228), []
    def level(kids):
        need = (15960 + 5680 * kids) * 0.75 / 12
        return round(r.choice([r.uniform(0.05, 0.4), r.uniform(0.4, 1.0), r.uniform(1.0, 1.6), r.uniform(1.0, 1.35)]) * need) * 12
    def years(w):
        return {y: round(w * r.choice([1, 1, 1, 0.95, 0.9]) / 12) * 12 if y < 2026 else w for y in (2024, 2025, 2026)}
    ends = [(2026, 12)] * 5 + [(2025, 12), (2026, 3), (2026, 6), (2026, 9)]
    def aid():
        start = r.choice([k for k in MONTHS if k <= (2026, 9)])
        months = span(start, max(r.choice(ends), start))
        if r.random() < 0.3:  # a break of one to thirteen months
            i = r.randrange(len(MONTHS)); months -= set(MONTHS[i : i + r.choice([1, 2, 5, 11, 12, 13])])
        return months or {start}
    def pick():
        return r.choice(["receives_tanf", "is_tanf_enrolled"])
    for i in range(700):
        kids = r.choice([1, 1, 2, 3])
        out.append(home("ordinary", r.choice([2025, 2026, 2026]), years(level(kids)), aid(), kids, enter=pick()))
    for i in range(100):
        kids = r.choice([1, 2])
        out.append(home("two earners", r.choice([2025, 2026, 2026]), years(level(kids + 1) * 0.6 // 12 * 12), aid(), kids, second=years(r.choice([600, 1080, 1092, 3000, 6000, 9000])), enter=pick()))
    for i in range(60):
        kids = r.choice([1, 2])
        out.append(home("no month of assistance entered", r.choice([2025, 2026]), years(level(kids)), set(), kids))
    for i in range(80):  # months before July 2010 beside the ordinary ones
        kids = r.choice([1, 2]); months = aid(); enter = pick()
        old = r.choice([{"2005": True}, {"2009-06": False}, {"2010-06": True}, {"2009-09": True, "2009-10": True}, {"1999": True}, {"2010": True}, {"2010-07": True}])
        out.append(home("a month before 2011 entered too", r.choice([2025, 2026, 2026]), years(level(kids)), months, kids, enter=enter, extra={enter: old}))
    for i in range(120):
        two = i % 2; kids = r.choice([1, 2]); w = r.choice([1500, 1600, 1700, 1800, 1900]) + 300 * (kids - 1)
        first = r.randrange(12, 21); start = MONTHS[first]; at = first + r.choice([1, 2, 3, 3, 4, 6]); gone = {MONTHS[j] for j in range(at, at + 1 + two)}
        months = span(start, r.choice([(2026, 12), MONTHS[min(at + 6, 35)]])) - gone
        out.append(home("suspended for two months in a row" if two else "suspended for one month", 2026 if at > 20 else r.choice([2025, 2026]), {y: w * 12 for y in FPG}, months, kids, high={k: 4500 for k in gone}, suspended=gone, enter="is_tanf_enrolled"))
    for i in range(80):  # reported receipt all along, true enrollment entered for every month
        kids = r.choice([1, 2]); months = {k for k in aid() if k >= (2025, 1)} or span((2026, 2), (2026, 12))
        extra = {"receives_tanf": {"2024": True, "2025": True, "2026": True}, "is_tanf_enrolled": {KEY(*k): k in months for k in MONTHS}}
        out.append(home("enrollment entered beside reported receipt", 2026, years(level(kids)), months, kids, enter="is_tanf_enrolled", extra=extra))
    for i in range(160):
        kids = r.choice([1, 2]); w = level(kids); start = r.choice([k for k in MONTHS if (2025, 1) <= k <= (2025, 12)]); last_year = i % 4 != 3
        record = {(r.choice([k for k in MONTHS if start <= k <= (2025, 12)]) if last_year else (2026, r.randrange(1, 7))): r.choice([1, 2, 3, 4, 5, 8, 12, 13])}
        out.append(home("month of the cycle entered last year" if last_year else "month of the cycle entered this year", 2026, {y: w for y in FPG}, span(start, r.choice([(2026, 12), (2026, 12), (2026, 5)])), kids, record=record, enter=pick()))
    for i in range(60):
        kids = 1; w = r.choice([1500, 1600, 1700, 1800]); start = MONTHS[r.randrange(12, 26)]; low = MONTHS.index(start) + r.choice([1, 2, 3, 4])
        out.append(home("a month with $90 or a cent more of pay", 2026, {y: w * 12 for y in FPG}, span(start, (2026, 12)), kids, high={MONTHS[low]: r.choice([75, 90, 90.01, 91])}, enter=pick()))
    for i in range(40):
        kids = 1; w = r.choice([1500, 1600, 1700, 1800]); start = MONTHS[r.randrange(12, 28)]; at = MONTHS.index(start) + r.choice([1, 2, 3, 4])
        out.append(home("a denied month", 2026, {y: w * 12 for y in FPG}, span(start, (2026, 12)), kids, denied={MONTHS[at]}, enter=pick()))
    return [dict(h, id=i) for i, h in enumerate(out)]


P = lambda wages, **more: {"age": 36, "employment_income_before_lsr": {y: wages for y in ("2024", "2025", "2026")}, **more}
C = {"age": 10}
Y = lambda y, a=1, b=12, v=True: {f"{y}-{m:02}": v for m in range(a, b + 1)}
RECORD = "de_tanf_earned_income_disregard_month"
SUSPENDED = "de_tanf_earned_income_disregard_suspended"
WAGES = "de_tanf_gross_earned_income"
ALL = {"receives_tanf": {"2024": True, "2025": True, "2026": True}}


def pair(parent, **unit):
    return {"parent": parent, "child": C}, unit


# Families that stand before each home in the runs with a second household.
NEIGHBOURS = {
    "alone": None,
    "reported receipt for three years": pair(P(21600), **ALL),
    "enrollment entered for three years": pair(P(21600), is_tanf_enrolled={**Y(2024), **Y(2025, v=False), **Y(2026)}),
    "assistance entered for 2005": pair(P(6000), receives_tanf={"2005": True, "2026": True}),
    "a month of the cycle entered": pair(P(14400, **{RECORD: {"2026-01": 9}}), **ALL),
    "a suspended month entered": pair(P(21600), is_tanf_enrolled=Y(2026), **{SUSPENDED: {"2026-03": True}}),
}


def named():
    """(text, families, year, amounts by hand or in the outside reading: main, before the repairs, law), each run on its own."""
    y26 = Y(2026)
    return [
        ("June 2009 entered as no assistance, $500", [pair(P(6000), receives_tanf={"2009-06": False, **y26})], ([3402], "stop", [3402])),
        ("June 2010 entered, $500", [pair(P(6000), receives_tanf={"2010-06": True, **y26})], ([3402], "stop", [3402])),
        ("2005 entered, $500, beside $1,800", [pair(P(6000), receives_tanf={"2005": True, **y26}), pair(P(21600), receives_tanf=y26)], ([3402, 1392], "stop", [3402, 464])),
        ("$1,800, suspended March and April, $3,000 then and from August", [pair(P(21600, **{WAGES: {**Y(2026, 3, 4, 3000), **Y(2026, 8, 12, 3000)}}), is_tanf_enrolled={**Y(2026, 1, 2), **Y(2026, 3, 4, False), **Y(2026, 5, 7), **Y(2026, 8, 12, False)}, **{SUSPENDED: Y(2026, 3, 4)})], ([580], [464], [580])),
        ("reported all along, enrolled January to June 2026, $1,800 and $3,000 from July", [pair(P(21600, **{WAGES: Y(2026, 7, 12, 3000)}), receives_tanf={**Y(2025), **Y(2026, 1, 6)}, is_tanf_enrolled={**Y(2025, v=False), **Y(2026, 1, 6)})], ([696], [0], [464])),
        ("December 2025 is month one, $1,800 and $3,000 from June", [pair(P(21600, **{RECORD: {"2025-12": 1}, WAGES: Y(2026, 6, 12, 3000)}), is_tanf_enrolled={**Y(2024), "2025-01": True, "2025-12": True, **Y(2026, 1, 5)})], ([580], [0], [348])),
        ("November 2025 is month three, $1,800", [pair(P(21600, **{RECORD: {"2025-11": 3}}), is_tanf_enrolled={"2025-11": True, "2025-12": True, **y26})], ([1392], [232], [0])),
        ("January is month twelve, $1,200, alone", [pair(P(14400, **{RECORD: {"2026-01": 12}}), is_tanf_enrolled=y26)], ([1467], [1467], [1467])),
        ("the same beside a family whose March is month three, $1,500", [pair(P(14400, **{RECORD: {"2026-01": 12}}), is_tanf_enrolled=y26), pair(P(18000, **{RECORD: {"2026-03": 3}}), is_tanf_enrolled=Y(2026, 3, 12))], ([3095], [1885], [1467])),
        ("the same two without months of assistance", [pair(P(14400, **{RECORD: {"2026-01": 12}})), pair(P(18000, **{RECORD: {"2026-03": 3}}))], None),
        ("quit without good cause, $2,200, care costs $400, three children", [({"parent": P(26400, de_tanf_earned_income_disregard_denied=y26), "a": {"age": 1}, "b": {"age": 3}, "c": {"age": 6}}, {"is_tanf_enrolled": y26, "childcare_expenses": {"2026": 4800}})], ([5127], [1572], [0])),
        ("suspended in March with $1,800 all year", [pair(P(21600), is_tanf_enrolled={**y26, "2026-03": False}, **{SUSPENDED: {"2026-03": True}})], ([1392], [580], [464])),
        ("month three entered for the whole of 2025, assistance both years, $1,400", [pair(P(16800, **{RECORD: {"2025": 3}}), receives_tanf={"2025": True, "2026": True})], None),
        ("reported 2025, enrolled January to June 2026, $1,800", [pair(P(21600), receives_tanf={"2025": True}, is_tanf_enrolled=Y(2026, 1, 6))], None),
        ("the same beside a family that enters enrollment for 2025", [pair(P(21600), receives_tanf={"2025": True}, is_tanf_enrolled=Y(2026, 1, 6)), pair(P(6000), is_tanf_enrolled=Y(2025))], None),
        ("enrolled false for 2025 and 2026, reported true, $1,800", [pair(P(21600), receives_tanf={"2025": True, "2026": True}, is_tanf_enrolled={"2025": False, "2026": False})], None),
        ("last year's months entered, not this year's, $1,060", [pair(P(12720), receives_tanf={"2025": True})], None),
    ]
