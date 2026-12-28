"""A hand rule for Illinois child care aid from July 2025, without the model.
Income test: 23 Ill. Adm. Code 2060.230(c)(5), (c)(7) and 2060.235 ("at or below the amounts listed"), and 85% of the state median income (Public Law 113-186, section 10; 45 CFR 96.85(b)).
Copayment: Table A of the state's charts of July 2025 and July 2026, halved from September to May if every child in care is of school age and in part-day care (Table B).
Rates: a licensed center in Cook County, IDHS policy 06.05.01 (July 2025), $67, $54, $46 a full day and half of that a part day, 20 days."""
from fractions import Fraction as F
from cc_homes import NEW, STAY, T
MEDIAN = {2025: 122_136, 2026: 128_140}          # state median income for four, October before each July schedule
GUIDE = {2025: (15_650, 5_500), 2026: (15_960, 5_680)}  # poverty guideline, only for more than ten people
COUNTED = ["employment_income", "self_employment_income", "rental_income", "unemployment_compensation", "taxable_private_pension_income", "taxable_public_pension_income",
           "tax_exempt_private_pension_income", "taxable_interest_income", "tax_exempt_interest_income", "qualified_dividend_income", "non_qualified_dividend_income"]
PENSIONS = [n for n in COUNTED if "pension" in n]


def factor(size):
    return F(52 + 16 * (size - 1), 100) if size <= 6 else F(132 + 3 * (size - 6), 100)


def income(people):
    total = 0
    for p in people:
        if p["role"] == "kid":
            continue   # a child's wages don't count
        if "pension_income" in p:
            total += p["pension_income"] + sum(p.get(n, 0) for n in COUNTED if n not in PENSIONS)
        else:
            total += sum(p.get(n, 0) for n in COUNTED)
        total -= p.get("child_support_expense", 0)
    return max(total, 0)


def month(home, year, m, federal):
    if (year, m) < (2025, 7):
        return 0   # the model pays nothing before July 2025
    sched = year if m >= 7 else year - 1
    people = [p for p in home["people"] if not p.get("partner")]
    size = len(people)
    cents = home["unit"]["month_cents"] * 12 if "month_cents" in home["unit"] else income(people)
    ceiling = F(MEDIAN[sched]) * factor(size) * F(85, 100) * 100
    if size <= 10:
        listed = (STAY if home["enrolled"] else NEW)[sched][size]
    else:
        first, more = GUIDE[sched]
        listed = F(first + more * (size - 1)) * F(9, 4) / 12 if not home["enrolled"] else ceiling / 1200
        listed = int(listed + F(1, 2))
    if cents > listed * 1200 or ((federal or not home["enrolled"]) and cents > ceiling):
        return 0
    if any(p["role"] == "adult" and p.get("employment_income", 0) + p.get("self_employment_income", 0) <= 0 for p in people):
        return 0
    care = [p for p in people if p["role"] == "kid" and p["hours"]]
    pay = F(0)
    for k in care:
        full, part = (67, 34) if k["age"] < 2 else (54, 27) if k["age"] < 3 else (46, 23)
        pay += min(F(k["charge"], 1200), 20 * (full if k["hours"] >= 5 else part))
    fee = F(1)
    for start, amount in T[str(sched)]["bands"][str(min(size, 10))]:
        if cents >= start * 1200:
            fee = F(amount)
    if (m >= 9 or m <= 5) and all(k["age"] >= 5 and k["hours"] < 5 for k in care):
        fee /= 2
    if any(p.get("worker") for p in people):
        fee = min(fee, F(1))   # IDHS policy 04.02.01: $1 at most for a parent who works in child care
    return max(pay - fee, 0)


def year_amount(home, federal=True):
    return round(float(sum(month(home, home["year"], m, federal) for m in range(1, 13))), 2)
