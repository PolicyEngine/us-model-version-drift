"""Virginia TANF by hand: chapter 300, sections 302.7, 304, 305.1 and 305.3, and chapter 500, section 502.1. Nothing here reads the model.

A person is a dict: unit (in the assistance unit), wage and other (dollars a month), hours (a week), month_hours (on-call work, or None).
A bill is (age of the person in care, dollars a month, number of the payer in the list of persons)."""
GRANT = {3: (0, 366, 489, 587, 681, 811, 887, 979, 1079), 2: (0, 262, 385, 482, 577, 681, 761, 851, 951)}
NEED = {3: (0, 730, 974, 1175, 1361, 1622, 1773, 1960, 2158), 2: (0, 524, 767, 966, 1152, 1361, 1522, 1703, 1901)}
MOST = {3: 861, 2: 723}
# standard deduction by the size of the unit: January to September, October to December
STANDARD = {2025: ({1: 204, 2: 204, 3: 204, 4: 217, 5: 254}, {1: 209, 2: 209, 3: 209, 4: 223, 5: 261}), 2026: ({1: 209, 2: 209, 3: 209, 4: 223, 5: 261}, {1: 217, 2: 217, 3: 217, 4: 229, 5: 268})}
SIX = {2025: (291, 299), 2026: (299, 308)}


def limit(age, payer):
    full = payer["month_hours"] >= 120 if payer.get("month_hours") is not None else payer["hours"] >= 30
    return 120 if not full else 200 if age < 2 else 175


def deduction(persons, bills):
    """Each bill of somebody in the unit, up to that person's own limit, if a member of the unit works and pays."""
    return sum(min(bill, limit(age, persons[payer])) for age, bill, payer in bills if payer is not None and persons[payer]["unit"] and persons[payer]["wage"] > 0)


def month(year, late, group, persons, bills):
    unit = [p for p in persons if p["unit"]]
    size = len(unit)
    if not any(p.get("child") for p in unit):
        return 0
    wage, other = sum(p["wage"] for p in unit), sum(p["other"] for p in unit)
    if round((wage + other - NEED[group][size]) * 100) > 0:
        return 0
    standard = STANDARD[year][late][size] if size <= 5 else SIX[year][late]
    earned = max(max(wage - standard, 0) * 0.8 - deduction(persons, bills), 0)
    gap = round(GRANT[group][size] - earned - other, 2)
    paid = int(min(gap, MOST[group]) + 1e-9) if gap > 0 else 0
    return paid if paid >= 10 else 0


def year_grant(year, group, persons, bills):
    return 9 * month(year, 0, group, persons, bills) + 3 * month(year, 1, group, persons, bills)
