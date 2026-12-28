"""Made-up New York and Maine homes for #13547, each with the lawful amount by a hand rule. Doesn't import the model.

New York: Tax Law 606(b) and (d), IT-215-I 2021 (Worksheet A, caution for lines 6 and 8), Rev. Procs. 2019-44, 2024-40 and 2025-32. Maine: 36 M.R.S. 5122(2)(YY), P.L. 2005 c. 519 LLL-3, 26 U.S.C. 86.
A family of 2021 is taken to have chosen the earnings with the higher federal credit, unless its own entry says otherwise."""
from decimal import ROUND_HALF_UP, Decimal as D
from random import Random

CENT = D("0.01")
MAX = {2021: (543, 3618, 5980, 6728), 2025: (649, 4328, 7152, 8046), 2026: (664, 4427, 7316, 8231)}
START = {2021: ((8880, 14820), (19520, 25470)), 2025: ((10620, 17730), (23350, 30470)), 2026: ((10860, 18140), (23890, 31160))}
IN, OUT = (0.0765, 0.34, 0.40, 0.45), (0.0765, 0.1598, 0.2106, 0.2106)


def credit(year, kids, joint, earned, agi):
    k = min(kids, 3)
    most = MAX[year][k]
    return max(0, min(most, IN[k] * earned, most - OUT[k] * max(0, max(earned, agi) - START[year][kids > 0][joint])))


def household_credit(kids, joint, agi):
    if not kids and not joint:
        return next((c for top, c in ((5000, 75), (6000, 60), (7000, 50), (20000, 45), (25000, 40), (28000, 20)) if agi <= top), 0)
    first, more = next(((a, b) for top, a, b in ((5000, 90, 15), (6000, 75, 15), (7000, 65, 15), (20000, 60, 15), (22000, 60, 10), (25000, 50, 10), (28000, 40, 5), (32000, 20, 5)) if agi <= top), (0, 0))
    return first + more * (kids + joint)


def federal(pay, spouse, joint, care):
    """Federal earned income of 2021 and New York's addition. Pay includes the care benefits; the exclusion is the least of the benefits, $10,500 and the earnings of the filer or of the spouse who earns less (26 U.S.C. 129(b)), and New York allows $5,000 of it."""
    excluded = max(0, min(care, 10500, *([pay - care, spouse] if joint else [pay - care])))
    return round(pay + spouse - excluded, 2), round(max(0, excluded - 5000), 2)


def ny_law(year, kids, joint, own, addition=0, before=0, used=None):
    """State and city credit. used: '2021' or '2019' if the family's own entry says which earnings it used."""
    agi = own + addition
    chosen = False
    if year == 2021 and kids:
        chosen = before > own and credit(year, kids, joint, before, own) >= credit(year, kids, joint, own, own) + 0.01
        if used:
            chosen = used == "2019"
    federal = credit(year, kids, joint, before if chosen else own + addition, agi)
    taxable = max(0, agi - (16050 if joint else 11200 if kids else 8000) - 1000 * kids)
    tax = taxable * (0.039 if year == 2026 else 0.04)  # the first bracket; above it the tax is more than any household credit
    law = {"ny_eitc": max(0, 0.3 * federal - min(tax, household_credit(kids, joint, agi)))}
    if year == 2021:
        law["nyc_eitc"] = 0.05 * federal
    return law, chosen


def taxable_benefits(benefits, other, joint):
    low, high = (D(32000), D(44000)) if joint else (D(25000), D(34000))
    combined = other + benefits / 2
    if combined <= low:
        return D(0)
    first = min(benefits / 2, (min(combined, high) - low) / 2)
    return min(benefits * 85 / 100, first + max(D(0), combined - high) * 85 / 100).quantize(CENT, ROUND_HALF_UP)


def me_law(year, joint, wages, benefits, paid, n):
    other = sum(wages)
    agi = other + (taxable_benefits(sum(benefits), other, joint) if sum(benefits) else 0)
    return {"me_529_plan_subtraction": float(min(D(paid), D(250 if year == 2015 else 1000) * n) if agi <= (200000 if joint else 100000) else 0)}, agi


def ny_home(kind, year, kids, joint, pay, care=0, before=0, entry=None, used=None, name=None, spouse=0):
    own, addition = federal(pay, spouse, joint, care)
    law, chosen = ny_law(year, kids, joint, own, addition, before, used)
    people = [dict(age=35, role="head", employment_income={2019: before, year: pay} if year == 2021 else {year: pay})]
    if care:
        people[0]["dependent_care_employer_benefits"] = {year: care}
    if joint:
        people.append(dict(age=34, role="spouse", employment_income={year: spouse}))
    people += [dict(age=a, role="dependent") for a in (5, 8, 11)[:kids]]
    unit = {"dependent_care_assistance_qualified_expenses": {year: care}} if care else {}
    status = "JOINT" if joint else "HEAD_OF_HOUSEHOLD" if kids else "SINGLE"
    text = f"{'couple' if joint else 'parent' if kids else 'single'}, {kids} children, pay {pay + spouse:,}, care {care:,}, 2019 {before:,}" + (f", entry {entry}" if entry else "")
    return dict(kind=kind, state="NY", year=year, people=people, unit=unit, status=status, entry=entry or {}, law=law, addition=addition > 0, over=before > own + addition, chosen=chosen, text=name or text)


def me_home(kind, year, joint, wages, benefits, paid, n=1):
    law, agi = me_law(year, joint, wages, benefits, paid, n)
    old = any(benefits)
    people = [dict(age=68 if old else 45, role=("head", "spouse")[i], employment_income={year: float(w)}, social_security_retirement={year: float(b)}, investment_in_529_plan_indv={year: 0 if i else paid}, count_529_contribution_beneficiaries={year: 0 if i else n}) for i, (w, b) in enumerate(zip(wages, benefits))]
    unit = {"me_529_plan_contributions_above_cap": {year: 0}} if year == 2015 else {}
    return dict(kind=kind, state="ME", year=year, people=people, unit=unit, status="JOINT" if joint else "SINGLE", entry={}, law=law, addition=False, over=False, chosen=False, text=f"{'couple' if joint else 'single'}, wages {' + '.join(str(w) for w in wages)}, benefits {' + '.join(str(b) for b in benefits)}, AGI {agi}, 529 {paid}")


def maine(r, year, limit):
    joint = r.random() < 0.65
    top = D(200000 if joint else 100000)
    old = r.random() < (0.6 if limit else 0.25)
    benefits = [D(r.randrange(1200000, 4400000)) / 100 for _ in range(1 + joint)] if old else [D(0)] * (1 + joint)
    paid = 250 if year == 2015 else r.choice((500, 1000, 1500))
    if not limit:
        share = lambda: D(r.randrange(8000, int(top * D("0.75")), 100)) + (D(r.randrange(100)) / 100 if r.random() < 0.3 else 0)
        wages = [share()] + ([share() if r.random() < 0.7 else D(0)] if joint else [])
        return me_home("Maine 2015" if year == 2015 else "ordinary Maine", year, joint, wages, benefits, paid if r.random() < 0.7 else 0)
    # Other income so that federal income is the limit, a cent less or a cent more: benefits are 85 percent taxable there.
    other = top + D(r.choice((-1, 0, 1))) / 100 - (sum(benefits) * 85 / 100).quantize(CENT, ROUND_HALF_UP)
    first = other if not joint else D(r.randrange(50000, 130000)) if r.random() < 0.6 else D(r.randrange(135000, 190000))
    if joint and (first > other or r.random() < 0.15):
        first = other
    return me_home("Maine at the limit, 2015" if year == 2015 else "Maine at the limit", year, joint, [first, other - first][: 1 + joint], benefits, paid)


def york(r, year, kind):
    kids = r.choice((0, 1, 1, 2, 2, 3))
    joint = r.random() < 0.4
    if year != 2021:
        pay = r.randrange(4000, 26000 if not kids else 68000, 50)
        return ny_home(kind, year, kids, joint, pay, spouse=r.randrange(0, 15000, 100) if joint else 0)
    kids = max(1, kids)
    care = r.randrange(5050, 10501, 50) if kind == "New York 2021, care above 5,000" else r.choice((0, 0, 0, 2000, 4000, 5000))
    own, spouse = r.randrange(3000, r.choice((14000, 40000)), 50), 11000 if joint else 0
    before = r.choice((0, max(0, own + spouse + r.randrange(-3000, 6000, 50)), max(0, own + spouse + r.randrange(-3000, 6000, 50)), r.randrange(0, 45000, 50)))
    return ny_home(kind, year, kids, joint, own + care, care, before, spouse=spouse)


def homes():
    r = Random(1354728)
    found = [york(r, 2025 + i % 2, "ordinary New York") for i in range(220)] + [maine(r, 2025 + i % 2, False) for i in range(420)]
    found += [maine(r, 2025 + i % 2, True) for i in range(300)] + [maine(r, 2015, False) for _ in range(50)] + [maine(r, 2015, True) for _ in range(50)]
    found += [york(r, 2021, "New York 2021, care up to 5,000") for _ in range(200)] + [york(r, 2021, "New York 2021, care above 5,000") for _ in range(260)]
    for care in (5000, 5000.01, 5001, 6000):
        for step in (-1, -0.01, 0, 0.01, 0.02, 0.03, 0.04, 1, 49, 51, 999.99, 1000, 1000.01):
            found.append(ny_home("New York 2021 at the limits", 2021, 1, False, 7000 + care, care, round(7000 + step, 2)))
    # Families whose own entry says which earnings they used, drawn among those with a higher federal credit from 2019.
    while sum(h["kind"].startswith("entered") for h in found) < 200:
        h = york(r, 2021, "New York 2021, care above 5,000")
        if not h["chosen"]:
            continue
        kids, joint = sum(p["role"] == "dependent" for p in h["people"]), h["status"] == "JOINT"
        pay, before, care = h["people"][0]["employment_income"][2021], h["people"][0]["employment_income"][2019], h["people"][0]["dependent_care_employer_benefits"][2021]
        spouse = 11000 if joint else 0
        own = federal(pay, spouse, joint, care)[0]
        for kind, entry, used in (("entered 2021 earnings", {"eitc_earned_income": {2021: own}}, "2021"), ("entered 2021 credit", {"eitc": {2021: round(credit(2021, kids, joint, own, own), 2)}}, "2021"), ("entered 2019 earnings", {"eitc_earned_income": {2021: before}}, "2019"), ("entered 2019 credit", {"eitc": {2021: round(credit(2021, kids, joint, before, own), 2)}}, "2019")):
            if kind.endswith("2019 earnings") and before <= own + 1:
                continue
            home = ny_home(kind, 2021, kids, joint, pay, care, before, entry, used, spouse=spouse)
            home["kind"] += ", 2019 above 2021 with the addition" if home["over"] else ""
            found.append(home)
    for before in (6500, 1000, 35000, 7500, 7020, 0):
        found.append(ny_home("named", 2021, 1, False, 13000, 6000, before))
    for before, entry, used in ((7500, {"eitc_earned_income": {2021: 7500}}, "2019"), (7500, {"eitc_earned_income": {2021: 7000}}, "2021"), (8500, {"eitc_earned_income": {2021: 7000}}, "2021"), (8500, {"eitc": {2021: 2380}}, "2021"), (8500, None, None), (7400, {"eitc": {2021: 0}}, None)):
        found.append(ny_home("named", 2021, 1, False, 13000, 6000, before, entry, used))
    found += [ny_home("named", 2021, 1, False, 11000), ny_home("named", 2021, 1, False, 13600, 10400, 1600)]
    found += [ny_home("named", 2021, 3, False, 21000, 10500, 10550, {"eitc_earned_income": {2021: 10500}}, "2021"), ny_home("named", 2021, 3, False, 21000, 10500, 10550, {"eitc_earned_income": {2019: 10550, 2021: 10500}}, "2021"), ny_home("named", 2021, 3, False, 21000, 10500, 10550), ny_home("named", 2021, 1, False, 13000, 6000, 7400, {"eitc": {2021: 2380}}, "2021"), ny_home("named", 2021, 1, False, 13000, 6000, 7400, {"eitc": {2021: 2516}}, "2019"), ny_home("named", 2021, 1, False, 13000, 6000, 7500, {"eitc_earned_income": {2021: 7400}}, None, name="1 child, pay 13,000, care 6,000, 2019 7,500, but entered earnings of 7,400 (contradictory; law not settled)")]
    for i, h in enumerate(found):
        h["id"] = i
    return found


def neighbours(state, year):
    """Another household, by name of the kind."""
    if state == "ME":
        return {"plain": me_home("neighbour", year, True, [D(40000), D(20000)], [D(0), D(0)], 0)}
    if year != 2021:
        return {"plain": ny_home("neighbour", year, 1, False, 20000)}
    entries = {"plain": None, "enters 2021 earnings": {"eitc_earned_income": {2021: 7000}}, "enters both years": {"eitc_earned_income": {2019: 9000, 2021: 9000}}, "enters 2019 earnings": {"eitc_earned_income": {2019: 9000}}, "enters its credit": {"eitc": {2021: 2380}}}
    return {k: ny_home("neighbour", 2021, 1, False, 13000, 6000, 0, e, "2021") for k, e in entries.items()}


def alone():
    """The homes that also run in a calculation of their own."""
    want = {"New York 2021, care above 5,000": 60, "New York 2021 at the limits": 20, "named": 99}
    seen, take = {}, []
    for h in homes():
        seen[h["kind"]] = seen.get(h["kind"], 0) + 1
        if seen[h["kind"]] <= want.get(h["kind"], 10 if h["kind"].startswith("entered") else 0):
            take.append(h)
    return take
