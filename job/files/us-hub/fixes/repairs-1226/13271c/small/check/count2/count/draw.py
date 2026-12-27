"""Made-up Virginia homes for cooling, drawn for this check, and the lawful amount from whole cents.

Application in June, July or August (A.9, J.4). Income of the month before (C.5.a.1), each member's month rounded to whole dollars, fifty cents up (C.5.a).
$50 off for each member who is 60 or older or disabled in the month of application (B.6.c). Somebody of 60 or older, under 6 or disabled then (J.3.c).
Limit: 150 percent of the guideline of the summer's year, a month, whole dollars. No limit if everybody gets SSI then (B.6.a). Amount: the bill up to the maximum (J.6)."""
import math, random
from fractions import Fraction as Q

GUIDE = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
MAX = {2024: 600, 2025: 365, 2026: 365}
FBR = {2024: 943, 2025: 967, 2026: 994}


def limit(year, size):
    first, more = GUIDE[year]
    return math.floor(Q(3 * (first + more * (size - 1)), 24))


class P:
    """wages: cents a year. ssi: twelve amounts in cents."""

    def __init__(self, age, wages=0, ssi=None, disabled=False):
        self.age, self.wages, self.ssi, self.disabled = age, wages, ssi or [0] * 12, disabled

    def off(self, m):
        return self.age >= 60 or self.disabled or self.ssi[m - 1] > 0

    def pay(self):
        return self.wages if self.age >= 18 else 0


def vulnerable(home, m):
    return any(p.off(m) or p.age < 6 for p in home)


def everybody(home, m):
    return all(p.ssi[m - 1] > 0 for p in home)


def month_passes(home, year, m):
    total = sum(math.floor((Q(p.pay(), 12) + p.ssi[m - 2]) / 100 + Q(1, 2)) for p in home) - 50 * sum(p.off(m) for p in home)
    return vulnerable(home, m) and (total <= limit(year, len(home)) or everybody(home, m))


def year_passes(home, year, m):
    total = sum(p.pay() + sum(p.ssi) for p in home) - 60000 * sum(p.off(m) for p in home)
    return vulnerable(home, m) and (total <= 1200 * limit(year, len(home)) or everybody(home, m))


def owed(home, year, bill):
    return float(min(bill, MAX[year])) if any(month_passes(home, year, m) for m in (6, 7, 8)) else 0.0


R = random.Random(20261227)


def recipient(year, two_amounts):
    a = R.choice([R.randrange(1, 13), R.randrange(5, 9), 1]); b = R.choice([12, 12, 12, R.randrange(a, 13)])
    amount = lambda: R.choice([FBR[year] * 100, R.randrange(50, FBR[year]) * 100, R.randrange(5000, FBR[year] * 100)])
    x, y, turn = amount(), amount(), R.randrange(1, 13) if two_amounts else 13
    return P(R.randrange(20, 58), 0, [(x if m < turn else y) if a <= m <= b else 0 for m in range(1, 13)])


def draw(year):
    while True:
        home = [recipient(year, R.random() < 0.4) for _ in range(R.choice([0, 1, 1, 2, 2, 2, 3]))]
        earners = [P(R.randrange(20, 58)) for _ in range(R.choice([1, 1, 2]))]
        home += earners
        if R.random() < 0.2: home.append(P(R.randrange(0, 6)))
        if R.random() < 0.15: home.append(P(R.randrange(6, 17)))
        if R.random() < 0.12: home.append(P(R.randrange(60, 65), R.choice([0, R.randrange(200, 1500) * 1200])))
        if R.random() < 0.05: home.append(P(R.randrange(20, 58), 0, None, True))
        most, received = limit(year, len(home)), sum(sum(p.ssi) for p in home) + sum(p.wages for p in home)
        off = [sum(p.off(m) for p in home) for m in (6, 7, 8)]
        way = R.random()
        if way < 0.45:    # the year's income between the limits with June's and with July's deductions, or close to them
            low, high = sorted(1200 * most + 60000 * o for o in off[:2]); target = R.randrange(low - 36000, high + 36001) - received
        elif way < 0.8:   # one application's month at the limit, give or take
            m = R.choice((6, 7, 7, 8)); before = sum(p.ssi[m - 2] for p in home) * 12 + sum(p.wages for p in home)
            target = 1200 * (most + 50 * off[m - 6]) - before + R.choice([0, 0, 600, -600, 1, -1, 1200, -1200, R.randrange(-3600, 3601)])
        else:
            target = R.randrange(0, 5_000_000)
        if target < 0: continue
        if R.random() < 0.4: target = target // 1200 * 1200
        share = R.uniform(0.2, 0.8) if len(earners) == 2 else 1
        earners[0].wages = int(target * share); earners[-1].wages = target - (earners[0].wages if len(earners) == 2 else 0)
        bill = R.choice([R.randrange(60, 365), R.randrange(365, 4500), 1200])
        return home, bill


def situation(homes, year):
    y = str(year); out = {k: {} for k in ("people", "marital_units", "spm_units", "tax_units", "families", "households")}
    for i, (home, bill) in enumerate(homes):
        names = [f"h{i}p{j}" for j in range(len(home))]
        for n, p in zip(names, home):
            row = {"age": {y: p.age}, "employment_income": {y: p.wages / 100}, "ssi": {f"{y}-{m:02}": p.ssi[m - 1] / 100 for m in range(1, 13)}}
            if any(p.ssi): row["meets_ssi_disability_criteria"] = {y: True}
            if p.disabled: row["is_disabled"] = {y: True}
            out["people"][n] = row; out["marital_units"]["m" + n] = {"members": [n]}
        out["spm_units"][f"s{i}"] = {"members": names, "tanf": {y: 0}, "has_cooling_expense": {y: True}, "pre_subsidy_electricity_expense": {y: bill}}
        out["tax_units"][f"t{i}"] = {"members": names}; out["families"][f"f{i}"] = {"members": names}
        out["households"][f"c{i}"] = {"members": names, "state_code": {y: "VA"}, "county": {y: "FAIRFAX_COUNTY_VA"}}
    return out


def ssi_left_to_the_model(homes, year):
    """The same homes without SSI entries: the model works SSI out from the year's wages, the same in every month."""
    s = situation(homes, year)
    for row in s["people"].values(): del row["ssi"]
    return s


def fuel(n):
    """One-year-later homes for fuel aid in 2026: SSI last fall, jobs and other sources, with last year's entries whole or in part."""
    out = {k: {} for k in ("people", "marital_units", "spm_units", "tax_units", "families", "households")}
    for i in range(n):
        names = [f"h{i}p{j}" for j in range(R.choice([1, 1, 2, 3]))]
        for j, name in enumerate(names):
            pay = R.choice([0, 0, R.randrange(90, 1500), round(R.uniform(90, 1500), 2)]) if j == 0 else 0
            due = round(max(967 - max(pay - 85, 0) / 2, 0), 2)
            if R.random() < 0.15: due = round(due * 0.9, 2)
            age = R.randrange(20, 70) if j == 0 else R.choice([R.randrange(1, 17), R.randrange(20, 58)])
            row = {"age": {"2025": age - 1, "2026": age}, "employment_income": {"2025": round(pay * 12, 2), "2026": R.choice([0, round(pay * 12, 2), R.randrange(1000, 45000)]) if j == 0 else 0}}
            if j == 0:
                stop = R.choice([0, 0, 4, 9, 12]); row["meets_ssi_disability_criteria"] = {"2025": True, "2026": True}
                row["ssi"] = {**{f"2025-{m:02}": due for m in range(1, 13)}, **{f"2026-{m:02}": (due if m <= stop else 0) for m in range(1, 13)}}
                if R.random() < 0.2: del row["employment_income"]["2025"]
                if R.random() < 0.15: row["general_assistance"] = R.choice([{"2026": 3000}, {"2025": 3000, "2026": 3000}, {"2025": 0, "2026": 3000}])
            else:
                row["ssi"] = {f"{y}-{m:02}": 0 for y in (2025, 2026) for m in range(1, 13)}
            out["people"][name] = row; out["marital_units"]["m" + name] = {"members": [name]}
        states = R.choice([{"2026": "VA"}, {"2025": "VA", "2026": "VA"}, {"2025": "VA", "2026": "VA"}, {"2025": "MD", "2026": "VA"}])
        out["spm_units"][f"s{i}"] = {"members": names, "tanf": {"2025": 0, "2026": 0}, "heating_type": {"2026": "NATURAL_GAS"}, "gas_expense": {"2026": 850}}
        out["tax_units"][f"t{i}"] = {"members": names}; out["families"][f"f{i}"] = {"members": names}
        out["households"][f"c{i}"] = {"members": names, "state_code": states, "county": {"2026": "FAIRFAX_COUNTY_VA"}}
    return out


def groups():
    R.seed(20261227)
    homes = {year: [draw(year) for _ in range(n)] for year, n in ((2026, 3600), (2025, 900), (2024, 900))}
    return homes, fuel(900)
