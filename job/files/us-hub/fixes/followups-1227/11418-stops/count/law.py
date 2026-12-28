"""The amounts by law, worked out from the published tables, apart from the model. Amounts in dollars a year; None where the program's limits aren't published here (before 2015)."""
import math
GUIDE = {2014: (11_670, 4_060), 2015: (11_770, 4_160), 2016: (11_880, 4_140), 2023: (14_580, 5_140), 2024: (15_060, 5_380), 2025: (15_650, 5_500), 2026: (15_960, 5_680)}  # HHS poverty guidelines: one person, each more
GUIDE_2016 = {2: 16_020, 3: 20_160, 4: 24_300, 5: 28_440}
MEDIAN = {2014: 85_182, 2015: 85_915, 2016: 87_928, 2023: 118_538, 2024: 130_104, 2025: 138_760, 2026: 145_177}  # Colorado's state median income for four, from October of the year
SHARE = {1: 0.52, 2: 0.68, 3: 0.84, 4: 1.0, 5: 1.16, 6: 1.32}  # 45 CFR 96.85(b)
QUALIFIED = ("CITIZEN", "LEGAL_PERMANENT_RESIDENT")
MISSOURI = {1: 136, 2: 234, 3: 292, 4: 342, 5: 388}          # 13 CSR 40-2.310, appendix: grant without income
NORTH_CAROLINA = {1: 362, 2: 472, 3: 544, 4: 594, 5: 648}    # need standard; the grant is half of it

def guide(year, size): return GUIDE_2016[size] if year == 2016 and size in GUIDE_2016 else GUIDE[year][0] + GUIDE[year][1] * (size - 1)
def child_ok(c, year, month):
    """9 CCR 2503-9, 3.919.H.1 from November 2013; Pub. L. 118-42 for Compact children from March 9, 2024."""
    if c["age"] >= 13: return False
    if (year, month) < (2013, 11): return True
    return c["status"] in QUALIFIED or (c["status"] == "COFA_RESIDENT" and (year, month) >= (2024, 4))
def colorado(h, year):
    if year < 2015: return None
    size = len(h["wages"]) + len(h["kids"]); income = round(sum(h["wages"]) / 12, 2); total = 0; open_case = h["approved"]
    for month in range(1, 13):
        table = year if month >= 10 else max(year - 1, 2014)       # tables change each October
        guideline_year = year if month >= 10 or year == 2015 else year - 1
        ceiling = round(0.85 * SHARE[size] * MEDIAN[table] / 12, 2)
        late = (year, month) >= (2022, 10)
        under = (lambda a, b: a <= b) if late else (lambda a, b: a < b)
        rate = 2.35 if (year, month) < (2024, 7) else 2.25          # Denver
        entry_guide = guide(guideline_year, size) if late else guide(year, size)
        entry = math.floor(entry_guide * rate * 100 / 12 + 0.5 + 1e-6) / 100
        children = [c for c in h["kids"] if child_ok(c, year, month)]
        assets_ok = (year, month) < (2016, 6) or h["assets"] <= 1_000_000
        if h["approved"]: open_case = open_case and under(income, ceiling); pays = open_case
        else: pays = under(income, entry) and under(income, ceiling) and assets_ok and bool(children)
        if pays and children:
            line = round(guide(guideline_year, size) / 12, 2)
            fee = math.floor(0.01 * income + 0.14 * max(income - line, 0) + 1e-7) + (ADD_ON * (len(children) - 1) if income > line else 0)
            total += max(sum(c["care"] / 12 for c in children) - fee, 0)
    return round(total, 2)
ADD_ON = 15
def cash_aid(h, year):
    counted = h["adults"] + sum(not c["ssi"] for c in h["kids"])
    ssi = [False] * h["adults"] + [c["ssi"] for c in h["kids"]]
    own = sum(sum(a) for a, s in zip(h["savings"], ssi) if not s)   # whole cents
    if h["state"] == "MO": return 0 if own > 100_000 else 12 * MISSOURI[counted]
    return 0 if own > 300_000 else 12 * NORTH_CAROLINA[counted] / 2
def ohio(h, year):
    if year < 2025: return None
    return 0 if sum(sum(a) for a in h["savings"]) > 100_000_000 else sum(c["care"] for c in h["kids"])   # wages at or below the guideline: no copayment
def law(h, year): return {"CO": colorado, "MO": cash_aid, "NC": cash_aid, "OH": ohio}[h["state"]](h, year)
