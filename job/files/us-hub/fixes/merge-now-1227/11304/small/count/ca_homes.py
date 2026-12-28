"""Made-up homes and the law worked out by hand. Nothing here reads the model.

Federal credit for a month: the lesser of the plan's premium and the benchmark less one twelfth of income times the percentage (26 CFR 1.36B-3(d)(1)).
California 2027: the lesser of the plan's premium and the benchmark less one twelfth of income times California's percentage, less the federal credit (Final 2027 Program Design (a), (b), (d)(4)).
"""
import math
import random
from fractions import Fraction as F

R = random.Random(20261228_11304)
LINE = {2025: (15060, 5380), 2026: (15650, 5500), 2027: (15960, 5680)}  # the guideline of the year before
TABLE = {2025: [(0, 150, 0, 0), (150, 200, 0, 2), (200, 250, 2, 4), (250, 300, 4, 6), (300, 400, 6, 8.5), (400, 10**9, 8.5, 8.5)],
         2026: [(0, 133, 2.10, 2.10), (133, 150, 3.14, 4.19), (150, 200, 4.19, 6.60), (200, 250, 6.60, 8.44), (250, 300, 8.44, 9.96), (300, 401, 9.96, 9.96)],
         2027: [(0, 133, 2.15, 2.15), (133, 150, 3.23, 4.30), (150, 200, 4.30, 6.78), (200, 250, 6.78, 8.66), (250, 300, 8.66, 10.22), (300, 401, 10.22, 10.22)]}  # Rev. Proc. 2026-26 for 2027
MONTHS = [f"-{m:02d}" for m in range(1, 13)]


def law(year, state, size, income, bench, plan, paid=12, takes_up=True):
    """bench and plan: twelve monthly amounts. paid: months the credit can be paid for when all months are alike."""
    if not takes_up:
        return 0.0, 0.0
    first, more = LINE[year]
    exact = F(str(income)) / (first + more * (size - 1)) * 100
    whole = math.floor(exact)
    fed_pct = None
    if exact <= 400 or year == 2025:
        for a, b, lo, hi in TABLE[year]:
            if a <= whole < b:
                fed_pct = math.floor((lo + (hi - lo) * (whole - a) / (b - a) if b < 10**9 else lo) * 100 + 0.5 + 1e-9) / 100
    fed = [max(0.0, min(p, b - income * fed_pct / 1200)) if fed_pct is not None and b > 0 else 0.0 for b, p in zip(bench, plan)]
    st = [0.0] * 12
    if state == "CA" and year == 2027 and 100 <= exact <= 200:
        pct = 0 if exact <= 150 else 2.8 + (5.28 - 2.8) * (whole - 150) / 50
        st = [max(0.0, min(p, b - income * pct / 1200) - f) if b > 0 else 0.0 for b, p, f in zip(bench, plan, fed)]
    n = sum(b > 0 and p > 0 for b, p in zip(bench, plan)) or 1
    share = min(1, paid / n)
    return sum(fed) * share, sum(st) * share


HOMES = []


def add(kind, year, state, people, bench, plan=None, *, months=12, ordinary=False, note="", how="ratio", medicaid=0, takes_up=True):
    """people: [(age, wages, role)]; how: the way the plan's price is entered."""
    income = round(sum(p[1] for p in people), 2)
    b = bench if isinstance(bench, list) else [bench] * months + [0] * (12 - months)
    c = b if plan is None else plan if isinstance(plan, list) else [plan] * months + [0] * (12 - months)
    unit, calc = {}, set()
    dated = how == "months"
    if dated:
        unit["aca_ptc_slcsp"] = {m: x for m, x in zip(MONTHS, b)}
        unit["monthly_selected_marketplace_plan_premium_proxy"] = {m: x for m, x in zip(MONTHS, c)}
        calc |= {"aca_ptc_slcsp", "monthly_selected_marketplace_plan_premium_proxy"}
    else:
        unit["slcsp"] = round(b[0] * 12, 6)
        calc.add("slcsp")
        if plan is not None and how == "ratio":
            unit["selected_marketplace_plan_benchmark_ratio"] = c[0] / b[0]
        elif how == "bronze":
            unit["selected_marketplace_plan_category"] = "BRONZE"
            unit["lcbp"] = round(c[0] * 12, 6)
            calc.add("lcbp")
        elif how in ("selected_marketplace_plan_premium_proxy", "aca_ptc_coverage_family_premium"):
            unit[how] = round(c[0] * (12 - medicaid), 6)  # what the family pays in its Marketplace months
            calc.add(how)
        elif how == "monthly_enrolled_coverage_family_premium":
            unit[how] = round(c[0] * 12, 6)
    if not takes_up:
        unit["takes_up_aca_if_eligible"] = False
        unit["takes_up_ca_premium_subsidy_if_eligible"] = False
    fed, st = law(year, state, len(people), income, b, c, 12 - medicaid, takes_up)
    HOMES.append(dict(id=len(HOMES), kind=kind, note=note, year=year, state=state, people=[(a, w, r) for a, w, r in people], unit=unit, calc=sorted(calc), medicaid=medicaid, fed=round(fed, 2), st=round(st, 2), ordinary=ordinary,
                      words=f"{state} {year} {len(people)} people, ages {[p[0] for p in people]}, ${income:,.2f}, benchmark {b[0]:g}, plan {c[0]:g}, {how}" + (f", {months} months" if months < 12 else "") + (f", {medicaid} months of Medicaid" if medicaid else "")))


def family(year, low=1.52, high=3.9):
    shape = R.choices(["one", "couple", "parent1", "parent2", "couple1", "couple2", "three"], [38, 20, 12, 7, 9, 9, 5])[0]
    a = R.randint(24, 62)
    adults = [(a, "head")] + ([(min(63, max(21, a + R.randint(-5, 5))), "spouse")] if shape.startswith("couple") else [])
    kids = [(R.randint(1, 16), "child") for _ in range({"parent1": 1, "parent2": 2, "couple1": 1, "couple2": 2, "three": 1}.get(shape, 0))]
    old = [(R.randint(66, 80), "elder")] if shape == "three" else []
    everyone = adults + kids + old
    first, more = LINE[year]
    line = first + more * (len(everyone) - 1)
    income = round(line * (R.uniform(low, 2.0) if R.random() < 0.5 else R.uniform(2.0, high)) / 10) * 10
    part = R.choice([1, 1, 0.6]) if len(adults) == 2 else 1
    wages = [round(income * part), income - round(income * part)]
    people = [(x, wages[i] if i < len(adults) else 0, r) for i, (x, r) in enumerate(everyone)]
    bench = round(R.uniform(430, 760) * (1.9 if len(adults) == 2 else 1))
    return people, bench


for _ in range(420):
    p, b = family(2027)
    add("benchmark plan all year", 2027, "CA", p, b, ordinary=True)
for _ in range(190):
    p, b = family(2027)
    add("cheaper plan all year", 2027, "CA", p, b, round(b * R.uniform(0.55, 0.97), 2), ordinary=True, how="bronze" if R.random() < 0.3 else "ratio")
for year, n in ((2025, 70), (2026, 90)):
    for _ in range(n):
        p, b = family(year)
        cheap = R.random() < 0.3
        add(f"{year}, {'cheaper' if cheap else 'benchmark'} plan", year, "CA", p, b, round(b * R.uniform(0.55, 0.97), 2) if cheap else None, ordinary=True)
for _ in range(90):
    p, b = family(2027, 2.05)
    cheap = R.random() < 0.3
    add(f"another state, {'cheaper' if cheap else 'benchmark'} plan", 2027, R.choice(["TX", "FL", "NY", "VT", "WA", "GA"]), p, b, round(b * R.uniform(0.55, 0.97), 2) if cheap else None, ordinary=True)
for _ in range(30):
    p, b = family(2027)
    add("dearer plan all year", 2027, "CA", p, b, round(b * R.uniform(1.03, 1.4), 2))
for _ in range(40):
    p, b = family(2027)
    add("part of the year, prices by month", 2027, "CA", p, b, round(b * R.choice([1, 1, 0.8, 0.65]), 2), months=R.randint(1, 11), how="months")
for _ in range(30):
    p, b = family(2027)
    add("prices that change", 2027, "CA", p, [b] * 12, [round(b * R.uniform(0.4, 1.2), 2) for _ in range(12)], how="months")
for _ in range(60):
    p, b = family(2027)
    how = R.choice(["ratio", "ratio", "bronze", "selected_marketplace_plan_premium_proxy", "aca_ptc_coverage_family_premium"])
    k = R.randint(1, 11)
    if len([x for x in p if x[2] == "head" or x[2] == "spouse"]) == 2:
        p = [p[0]] + p[2:]
    add("months of family Medicaid, " + how, 2027, "CA", p, b, round(b * R.choice([1, 0.8, 0.65]), 2), medicaid=k, how=how)
for _ in range(15):
    p, b = family(2027)
    p = [p[0]] + [x for x in p[1:] if x[2] != "spouse"]
    k = R.randint(1, 11)
    add("months of family Medicaid, premiums by month", 2027, "CA", p, b, b, medicaid=k, months=12 - k, how="months")
for _ in range(25):
    p, b = family(2027)
    add("the family's yearly premium entered", 2027, "CA", p, b, round(b * R.uniform(0.5, 1.2), 2), how="aca_ptc_coverage_family_premium")
for _ in range(25):
    p, b = family(2027)
    add("the family's monthly premium entered", 2027, "CA", p, b, round(b * R.uniform(0.5, 1.2), 2), how="monthly_enrolled_coverage_family_premium")
for _ in range(25):
    p, b = family(2027)
    add("does not take up coverage", 2027, "CA", p, b, takes_up=False)
one = lambda w: [(40, w, "head")]
for w in (31919.99, 31920, 31920.01, 23939.99, 23940, 23940.01, 63839.99, 63840, 63840.01):
    add("named", 2027, "CA", one(w), 688, note=f"limit: income {w}")
for c in (507.65, 507.66, 547.55, 547.56, 520, 450, 380):
    add("named", 2027, "CA", one(31920), 688, c, note=f"limit: plan {c}")
for n in (1, 6, 11, 12):
    add("named", 2027, "CA", one(31920), 688, 688, months=n, how="months", note=f"limit: {n} months of coverage")
for k in (0, 1, 6, 11):
    add("named", 2027, "CA", one(31920), 688, medicaid=k, note=f"limit: {k} months of family Medicaid")

# ---- national mixes: ages, wages and plain entries only, every state in one run
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()


def national(year):
    r = random.Random(20261228 + year)
    out = []
    for state in STATES * 5 + ["CA"] * 75:
        size = r.choice([1, 1, 2, 3])
        ages = [r.randint(20, 68)] + ([r.randint(20, 68)] if size > 1 and r.random() < 0.6 else [])
        kids = size - len(ages)
        income = round((15960 + 5680 * (size - 1)) * r.uniform(0.3, 4.6))
        people = [(ages[0], income, "head")] + [(a, 0, "spouse") for a in ages[1:]] + [(r.randint(0, 17), 0, "child") for _ in range(kids)]
        unit = {"takes_up_unsubsidized_aca_marketplace": r.random() < 0.6, "takes_up_aca_if_eligible": r.random() < 0.85}
        if r.random() < 0.5:
            unit |= {"aca_take_up_draw": round(r.random(), 4), "aca_take_up_reference_probability": round(r.uniform(0.2, 0.95), 3), "aca_take_up_reference_net_premium_share": round(r.uniform(0.02, 0.1), 4), "aca_take_up_reference_coshare": round(r.uniform(0.1, 0.9), 3)}
        x = r.random()
        if x < 0.3:
            unit["selected_marketplace_plan_benchmark_ratio"] = round(r.uniform(0.6, 1.1), 3)
        elif x < 0.4:
            unit["selected_marketplace_plan_category"] = "BRONZE"
        out.append(dict(id=len(out), year=year, state=state, people=people, unit=unit, medicaid=0, words=f"{state} {year} ages {[p[0] for p in people]}, ${income:,}, {unit}"))
    # one policy for two families (the spouse can be claimed on another return), and months of family Medicaid
    for state in ["CA", "TX", "NY", "VT", "CA", "WA"] * 7:
        income = round(21640 * r.uniform(1.4, 3.5))
        unit = {"takes_up_unsubsidized_aca_marketplace": r.random() < 0.5, "selected_marketplace_plan_benchmark_ratio": r.choice([1, 0.7])}
        shared = len(out) % 2 == 0
        people = [(r.randint(30, 60), income, "head"), (r.randint(20, 60), 0, "claimed") if shared else (r.randint(1, 15), 0, "child")]
        months = 0 if shared else r.randint(1, 11)
        out.append(dict(id=len(out), year=year, state=state, people=people, unit=unit, medicaid=months, words=f"{state} {year} ages {[p[0] for p in people]}, ${income:,}, {'the spouse can be claimed elsewhere' if shared else f'{months} months of Medicaid'}, {unit}"))
    return out
