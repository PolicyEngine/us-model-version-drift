"""Made-up Virginia households: true months, what the household enters, and the lawful amounts worked out from the true months.

Fuel, benefit year Y: applications in October and November of Y-1. Lawful income is that of the month before the application
(manual C.5.a.1), each member's month rounded to whole dollars (C.5.a), less $50 for a disabled member (B.6.c), and the
application asks for a home in Virginia (B.8.a). Points and limits: Appendix B, B.6.a. Cooling: June 15 to August 15 (A.9)."""
import math, random

FBR = {2014: 721, 2015: 733, 2016: 733, 2024: 943, 2025: 967, 2026: 994}
SGA = {2014: 1070, 2015: 1090, 2016: 1130, 2024: 1550, 2025: 1620, 2026: 1690}
FPG = {2014: (11670, 4060), 2015: (11770, 4160), 2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
VALUE = {2015: 4.226444, 2016: 4.226444, 2025: 4.531665, 2026: 3.950584, 2027: 3.950584}
BANDS = [(0, 25), (20, 20), (30, 18), (40, 15), (50, 13), (60, 10), (70, 8), (80, 5), (90, 3), (95, 1), (101, 0)]
EARNED = {"employment_income", "self_employment_income"}
OUTSIDE = {"general_assistance", "partnership_s_corp_income", "partnership_income", "child_support_received", "taxable_interest_income"}  # not counted by SSI in the model
COUNTED = {"veterans_benefits", "unemployment_compensation", "alimony_income"}


def limit(year, size):
    first, more = FPG[year]
    return math.floor(1.5 * (first + more * (size - 1)) / 12)


def points(size, share, disabled, young):
    size_points = 9 if size < 3 else 12 if size < 6 else 15
    band = [a for t, a in BANDS if math.floor(round(share * 100, 4)) >= t][-1]
    return size_points + band + 16 + (15 if disabled else 12 if young else 0) + 43


def ssi(year, month_income):
    earned = sum(v for s, v in month_income.items() if s in EARNED)
    other = sum(v for s, v in month_income.items() if s in COUNTED)
    if earned > SGA[year]:
        return 0.0
    counted = max(other - 20, 0) + max(earned - 65 - max(20 - other, 0), 0) / 2
    return round(max(FBR[year] - counted, 0), 2)


def half_up(x):
    return math.floor(round(x, 2) + 0.5)


class Member:
    """now and before: 12 months of {source: dollars} for the benefit year and the year before."""

    def __init__(self, age, recipient=False, before=None, now=None):
        self.age, self.recipient = age, recipient
        self.before = before or [{} for _ in range(12)]
        self.now = now or [{} for _ in range(12)]
        self.hide, self.entries = set(), {}
        self.start = self.stop = None  # SSI only from/until a month of the benefit year
        self.start_before = self.stop_before = None  # the same for the year before

    def ssi_before(self, year, m):
        if not self.recipient or (self.start_before and m < self.start_before) or (self.stop_before and m > self.stop_before):
            return 0.0
        return ssi(year, self.before[m - 1])

    def ssi_now(self, year, m):
        if not self.recipient or (self.start and m < self.start) or (self.stop and m > self.stop):
            return 0.0
        return ssi(min(year, 2026), self.now[m - 1])


def lawful_fuel(home, year, month):
    if home["state_before"] != "VA":
        return 0.0
    last, people = year - 1, home["people"]
    receives = [p.ssi_before(last, month) > 0 for p in people]
    total = sum(half_up(sum(p.before[month - 2].values()) + p.ssi_before(last, month - 1)) for p in people)
    income = max(total - 50 * sum(receives), 0)
    most = limit(last, len(people))
    if income > most and not all(receives):
        return 0.0
    young = any(p.age - 1 < 6 for p in people)
    return points(len(people), income / most, any(receives), young) * VALUE[year]


def lawful_cooling(home, year, month, owed):
    """The application of one month: SSI and ages then, income of the month before (C.5.a.1, B.6.c, J.3.c)."""
    people = home["people"]
    receives = [p.ssi_now(year, month) > 0 for p in people]
    deducted = [r or p.age >= 60 for r, p in zip(receives, people)]
    if not any(deducted) and not any(p.age < 6 for p in people):
        return 0.0
    total = sum(half_up(sum(p.now[month - 2].values()) + p.ssi_now(year, month - 1)) for p in people)
    if total - 50 * sum(deducted) > limit(year, len(people)) and not all(receives):
        return 0.0
    return float(min(365, owed))


def year_passes(home, year, month):
    """The year's income with the deductions of one month, as the model tests it."""
    people = home["people"]; income = sum(sum(sum(x.values()) for x in p.now) + sum(p.ssi_now(year, m) for m in range(1, 13)) for p in people)
    deducted = sum(p.ssi_now(year, month) > 0 or p.age >= 60 for p in people)
    return round(income - 600 * deducted, 2) <= 12 * limit(year, len(people)) and (deducted > 0 or any(p.age < 6 for p in people))


def situation(homes, year):
    """All homes in one run, with the entries that each one makes."""
    last = year - 1
    out = {k: {} for k in ("people", "marital_units", "spm_units", "tax_units", "families", "households")}
    for i, home in enumerate(homes):
        names = []
        for j, p in enumerate(home["people"]):
            name = f"h{i}p{j}"; names.append(name)
            row = {"age": {str(last): p.age - 1, str(year): p.age}}
            if p.recipient:
                row["meets_ssi_disability_criteria"] = {str(last): True, str(year): True}
            if home.get("only_now"):
                row = {k: {str(year): v[str(year)]} for k, v in row.items()}
            sources = {s for months in p.before + p.now for s in months}
            for s in sorted(sources):
                entry = {str(last): round(sum(m.get(s, 0) for m in p.before), 2), str(year): round(sum(m.get(s, 0) for m in p.now), 2)}
                if s in p.hide or home.get("only_now"):
                    del entry[str(last)]
                row[s] = entry
            if home.get("calculated"):
                pass
            elif p.recipient or not home.get("only_now"):
                row["ssi"] = {f"{year}-{m:02}": p.ssi_now(year, m) for m in range(1, 13)}
                if not home.get("only_now") and not home.get("no_ssi_before"):
                    row["ssi"].update({f"{last}-{m:02}": p.ssi_before(last, m) for m in (9, 10, 11)})
            out["people"][name] = row
            out["marital_units"][f"m{i}_{j}"] = {"members": [name]}
        unit = {"members": names, "heating_type": {str(year): "NATURAL_GAS"}, "gas_expense": {str(year): 850}, "tanf": {str(last): 0, str(year): 0}}
        if "electricity" in home:
            unit["has_cooling_expense"] = {str(year): True}
            unit["pre_subsidy_electricity_expense"] = {str(year): home["electricity"]}
        out["spm_units"][f"s{i}"] = unit
        out["tax_units"][f"t{i}"] = {"members": names}
        out["families"][f"f{i}"] = {"members": names}
        states = {str(year): "VA"}
        if home["state_entry"]:
            states[str(last)] = home["state_entry"]
        out["households"][f"c{i}"] = {"members": names, "state_code": states, "county": {str(year): "FAIRFAX_COUNTY_VA"}}
    return out


R = random.Random(13271)
flat = lambda d: [dict(d) for _ in range(12)]
some_wage = lambda: R.choice([R.randrange(20, 90), R.randrange(100, 1500), R.randrange(100, 1500), round(R.uniform(100, 1500), 2)])
AMOUNT = {"general_assistance": (50, 600), "partnership_s_corp_income": (50, 900), "child_support_received": (50, 500), "taxable_interest_income": (20, 300),
          "veterans_benefits": (60, 700), "unemployment_compensation": (60, 700), "alimony_income": (60, 700), "self_employment_income": (20, 85)}


def later():
    """This year's wages of somebody whose SSI has gone or changed."""
    return R.choice([{}, {"employment_income": R.randrange(100, 4500)}, {"employment_income": R.randrange(1700, 4500)}])


def home(people, **more):
    return {"people": people, "state_before": "VA", "state_entry": "VA", **more}


def with_others(first, most=2):
    """Adults without income and children beside the first member."""
    people = [first]
    for _ in range(R.choice([0, 0, 1, most])):
        people.append(Member(R.choice([R.randrange(8, 16), R.randrange(25, 55), R.randrange(3, 5)])))
    return people


def recipient(before, now):
    return Member(R.randrange(24, 58), True, flat(before), flat(now))


def same_pay():
    before = R.choice([{}, {"employment_income": some_wage()}, {"employment_income": R.randrange(100, 1500)}, {"veterans_benefits": R.randrange(60, 800)}])
    now = dict(before) if R.random() < 0.4 else later()
    first = recipient(before, now)
    return home(with_others(first))


def new_source(kind):
    """A source beside SSI. was: it was there last fall too, but only this year is entered; new: it wasn't, and last year is left out; zero: it wasn't, and zero is entered."""
    source = R.choice(list(AMOUNT)); amount = R.randrange(*AMOUNT[source])
    beside = R.choice([{}, {}, {"employment_income": R.randrange(100, 1400)}, {"veterans_benefits": R.randrange(60, 700)}])
    beside = {k: v for k, v in beside.items() if k != source}
    before = {**beside, **({source: amount} if kind == "was" else {})}
    first = recipient(before, {**beside, source: amount})
    if kind != "zero":
        first.hide = {source}
    if source == "child_support_received":
        people = [first, Member(R.randrange(8, 16))]
    else:
        people = with_others(first)
    return home(people)


def new_wages(kind):
    first = recipient({} if kind != "was" else {"employment_income": 85}, {"employment_income": R.randrange(20, 86) if kind != "was" else 85})
    if kind != "zero":
        first.hide = {"employment_income"}
    return home(with_others(first))


def jobs():
    """Jobs that begin and end in any month; the household enters each year's total."""
    months = [{} for _ in range(12)]
    for _ in range(R.choice([1, 1, 2])):
        a = R.randrange(12); b = R.randrange(a, 12) if R.random() < 0.6 else 11; pay = R.randrange(100, 2600)
        for m in range(a, b + 1):
            months[m] = {"employment_income": pay}
    first = Member(R.randrange(24, 58), True, months, flat(later()))
    return home(with_others(first))


def moved(entry):
    h = same_pay(); h["state_before"] = "MD" if entry in ("MD", "left out, MD") else "VA"
    h["state_entry"] = {"MD": "MD", "left out, MD": None, "left out, VA": None}[entry]
    return h


def only_now():
    before = R.choice([{}, {"employment_income": R.randrange(100, 1500)}])
    return home(with_others(recipient(before, dict(before))), only_now=True)


def other_year(year):
    before = R.choice([{}, {"employment_income": R.randrange(100, 900)}])
    return home([recipient(before, dict(before) if R.random() < 0.3 else {"employment_income": R.randrange(1800, 4500)})])


def summer():
    now = R.choice([{}, {"employment_income": R.randrange(100, 1650)}])
    first = recipient({}, now); a = R.randrange(1, 13); first.start, first.stop = a, R.choice([12, 12, R.randrange(a, 13)])
    people = [first]
    for _ in range(R.choice([0, 0, 1, 2])):
        people.append(Member(R.randrange(25, 58), False, None, flat(R.choice([{}, {"employment_income": R.randrange(500, 3500)}]))))
    return home(people, electricity=R.randrange(600, 4500), no_ssi_before=True)


def two_recipients():
    """Two adults whose SSI starts in different months, and somebody with wages near the limit."""
    people = []
    a = R.randrange(1, 13); b = R.choice([m for m in range(1, 13) if m != a])
    for start in (a, b):
        own = R.choice([{}, {}, {"employment_income": R.randrange(100, 1500)}])
        p = Member(R.randrange(24, 58), True, flat({}), flat(own)); p.start, p.stop = start, R.choice([12, 12, R.randrange(start, 13)]); people.append(p)
    more = R.choice([0, 0, 1])
    extra = [Member(R.randrange(25, 58)) for _ in range(more)]
    own = sum(sum(p.now[0].values()) for p in people)
    pay = max(limit(2026, 3 + more) - own - R.choice([R.randrange(-120, 1100), R.randrange(700, 1100), R.randrange(-120, 2600)]), 0)
    if R.random() < 0.3:
        pay = round(pay + R.random(), 2)
    return home(people + [Member(R.randrange(25, 58), False, None, flat({"employment_income": pay}))] + extra, electricity=R.randrange(600, 4500), no_ssi_before=True)


def second_from_july():
    """Two recipients, the second from July on, and wages that put the year's income between the limit with June's one deduction and the limit with July's two."""
    while True:
        own = R.choice([{}, {}, {"employment_income": R.randrange(100, 1500)}]); people = []
        for start, stops, pay in ((R.randrange(1, 7), 6, {}), (7, 7, own)):
            p = Member(R.randrange(24, 58), True, flat({}), flat(pay)); p.start, p.stop = start, R.choice([12, R.randrange(stops, 13)]); people.append(p)
        more = R.choice([0, 0, 1]); received = sum(p.ssi_now(2026, m) for p in people for m in range(1, 13))
        target = 12 * limit(2026, 3 + more) + 600 + R.choice([R.uniform(0, 600), R.uniform(0, 600), R.uniform(-60, 660), 600])
        pay = (target - received) / 12 - sum(own.values()); pay = round(pay, 2) if R.random() < 0.4 else math.floor(pay)
        if pay > 0:
            return home(people + [Member(R.randrange(25, 58), False, None, flat({"employment_income": pay}))] + [Member(R.randrange(25, 58)) for _ in range(more)], electricity=R.randrange(600, 4500), no_ssi_before=True)


def at_the_limit():
    """Two or three earners with an income around the limit (monthly pay in cents), a child under 6 or somebody of 60 to 64."""
    elderly, earners = R.random() < 0.4, R.choice([2, 2, 3])
    people = [Member(R.randrange(25, 58)) for _ in range(earners)]
    if elderly:
        people[0].age = R.randrange(60, 65)
    else:
        people.append(Member(R.randrange(1, 6)))
    total = round(limit(2026, len(people)) + (50 if elderly else 0) + R.choice([0, 0, 0, 0.01, -0.01, R.randrange(-3, 4), R.uniform(-2.5, 2.5)]), 2)
    parts = [round(total * w, R.choice([0, 2, 2])) for w in ([R.uniform(0.2, 0.8)] if earners == 2 else [R.uniform(0.2, 0.4), R.uniform(0.2, 0.4)])]
    if R.random() < 0.2:
        parts[0] = math.floor(parts[0]) + 0.5
    for p, pay in zip(people, [*parts, round(total - sum(parts), 2)]):
        p.now = flat({"employment_income": round(pay, 2)})
    return home(people, electricity=R.randrange(600, 4500), no_ssi_before=True)


def ends(open_too):
    """SSI last fall that ends in 2026. open_too: something keeps last fall open."""
    before = R.choice([{}, {"employment_income": R.randrange(100, 1400)}])
    now = R.choice([dict(before), {**before, "employment_income": R.randrange(100, 4500)}])
    if open_too:
        source = R.choice(["general_assistance", "partnership_s_corp_income", "taxable_interest_income"]); amount = R.randrange(*AMOUNT[source])
        before, now = {**before, source: amount}, {**now, source: amount}
    first = recipient(before, now); first.stop = R.randrange(1, 10)
    return home(with_others(first))


def starts():
    pay = R.choice([{}, {"employment_income": R.randrange(100, 1500)}, {"employment_income": R.randrange(1800, 4000)}])
    first = recipient(pay, R.choice([{}, {"employment_income": R.randrange(100, 1500)}])); first.start_before = 13; first.start = R.randrange(1, 13)
    return home(with_others(first))


def changes_in_fall():
    pay = R.choice([{}, {"employment_income": R.randrange(100, 1500)}]); first = recipient(pay, dict(pay))
    if R.random() < 0.5:
        first.start_before = R.choice([10, 11])
    else:
        first.stop_before, first.stop = R.choice([9, 10]), 0.5
    return home(with_others(first))


def left_out_income():
    source = R.choice(["general_assistance", "partnership_s_corp_income", "taxable_interest_income", "child_support_received", "self_employment_income"]); amount = R.randrange(*AMOUNT[source])
    first = recipient({source: amount}, {source: amount} if R.random() < 0.5 else {source: amount, "employment_income": R.randrange(100, 4000)})
    return home([first, Member(R.randrange(8, 16))] if source == "child_support_received" else with_others(first))


def other_earner():
    before = R.choice([{}, {"employment_income": R.randrange(100, 1500)}]); first = recipient(before, dict(before) if R.random() < 0.5 else later())
    pay = R.randrange(200, 3200)
    return home([first, Member(R.randrange(25, 55), False, flat({"employment_income": pay}), flat({"employment_income": pay}))])


def calculated():
    h = same_pay(); h["calculated"] = True; return h


def no_state_with_child():
    h = same_pay(); h["people"] = [h["people"][0], Member(R.randrange(8, 16))]; h["state_entry"] = None; return h


FUEL = [
    ("Same pay in every month of a year, entries for both years", 2026, 1000, same_pay),
    ("Jobs that begin and end in any month, entries for both years", 2026, 800, jobs),
    ("Source entered for 2026 only, there last fall too", 2026, 600, lambda: new_source("was")),
    ("Source entered for 2026 only, new in 2026", 2026, 600, lambda: new_source("new")),
    ("Source new in 2026, zero entered for 2025", 2026, 600, lambda: new_source("zero")),
    ("Wages up to $85 a month entered for 2026 only, there last fall too", 2026, 100, lambda: new_wages("was")),
    ("Wages up to $85 a month entered for 2026 only, new in 2026", 2026, 100, lambda: new_wages("new")),
    ("Wages up to $85 a month new in 2026, zero entered for 2025", 2026, 100, lambda: new_wages("zero")),
    ("Maryland last fall, entered", 2026, 300, lambda: moved("MD")),
    ("No state for 2025, lived in Virginia", 2026, 300, lambda: moved("left out, VA")),
    ("No state for 2025, lived in Maryland", 2026, 300, lambda: moved("left out, MD")),
    ("No state for 2025, child in the home, lived in Virginia", 2026, 200, no_state_with_child),
    ("Entries for 2026 only", 2026, 200, only_now),
    ("SSI last fall ends in 2026", 2026, 400, lambda: ends(False)),
    ("SSI last fall ends in 2026, beside income that SSI leaves out", 2026, 400, lambda: ends(True)),
    ("No SSI last fall, SSI starts in 2026", 2026, 400, starts),
    ("SSI starts or stops between September and November 2025", 2026, 300, changes_in_fall),
    ("Income that SSI leaves out, entered for both years", 2026, 300, left_out_income),
    ("Another adult has wages", 2026, 300, other_earner),
    ("SSI calculated, not entered", 2026, 300, calculated),
    ("Benefit year 2015", 2015, 100, lambda: other_year(2015)),
    ("Benefit year 2016", 2016, 100, lambda: other_year(2016)),
    ("Benefit year 2025", 2025, 100, lambda: other_year(2025)),
    ("Benefit year 2027", 2027, 100, lambda: other_year(2027)),
]
COOL = [("Cooling, one recipient, SSI for a spell in 2026", 2026, 2400, summer),
        ("Cooling, two recipients, SSI starts in different months", 2026, 2400, two_recipients),
        ("Cooling, two recipients, one from July, a year's income that passes only with July's deductions", 2026, 1200, second_from_july),
        ("Cooling, no SSI, a year's income around the limit", 2026, 1200, at_the_limit)]


def groups():
    R.seed(13271)
    return [(name, year, [make() for _ in range(n)], kind) for kind, table in (("fuel", FUEL), ("cooling", COOL)) for name, year, n, make in table]
