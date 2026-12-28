"""Made-up homes: entries, facts and the lawful value of their separate CHIP coverage in the year. Nothing here reads the model."""
import random

import chip_law as L

R = random.Random(13177202612)
ORDINARY = ["TX"] * 6 + ["FL"] * 4 + ["NY"] * 5 + ["GA"] * 3 + ["PA"] * 3 + ["NJ"] * 3 + ["MA"] * 2 + ["AL"] * 2 + ["CO", "KS", "WA", "LA", "MO", "VA", "TN", "IN", "MS", "UT", "WV", "MT"]
THROUGH_MEDICAID = ["OH", "NC", "MI", "OK", "MD", "CA", "IL", "MN"]
PREGNANT = ["CA", "MO", "CO", "RI", "KY", "AL", "TX", "VA", "LA", "NE", "NJ", "WV"]
NO_STATUS = ["MD", "MN", "OK", "OR", "RI", "MI", "IL", "CA", "TX", "TN", "NE", "ME", "WA", "MO", "AL"]


def home(kind, year, state, wages, ages, couple=False, pregnant=False, status=True, county=None, grandparent=False, takes_up=True, plan="", months=0, note="", law=None, mother=30, older=False):
    """ages: the children's. plan: '' none, 'entered', 'not entered' (the first child is on a parent's plan at work). months: months of family Medicaid earlier in the year. older: a child of 19."""
    people, units = {}, {"main": ["adult0"]}
    size = 1 + couple + len(ages)
    people["adult0"] = {"age": mother}
    if couple:
        people["adult1"] = {"age": mother + 2}
        units["main"].append("adult1")
        first = round(wages * 0.6)
        people["adult0"]["employment_income"], people["adult1"]["employment_income"] = first, round(wages - first, 2)
    else:
        people["adult0"]["employment_income"] = wages
    total = 0.0
    if pregnant:
        people["adult0"]["is_pregnant"] = True
        if not status:
            people["adult0"]["immigration_status"] = "UNDOCUMENTED"
        if state in L.LIMITS and year in L.GUIDE:
            total += L.value(state, year, L.covered(state, year, size + 1, wages, mother, True, status, county)) if takes_up else 0
        if not takes_up:
            people["adult0"]["takes_up_chip_if_eligible"] = False
    for n, age in enumerate(ages):
        p = people[f"kid{n}"] = {"age": age}
        units["main"].append(f"kid{n}")
        other = plan and n == 0
        if other and plan == "entered":
            p["has_esi"] = True
        if not takes_up:
            p["takes_up_chip_if_eligible"] = False
        if year in L.GUIDE and takes_up and not other:
            total += L.value(state, year, L.covered(state, year, size, wages, age, county=county)) * (12 - months) / 12
    if months:
        for name in units["main"]:
            people[name]["medicaid_transitional_coverage_months"] = months
    if grandparent:
        people["elder"] = {"age": 68}
        units["elder"] = ["elder"]
    place = {"state_code": state, **({"county": county} if county else {})}
    return dict(kind=kind, note=note, year=year, state=state, wages=wages, people=people, units=units, couple=couple, place=place, law=round(total, 4) if law is None else law, size=size, pregnant=pregnant, n_covered=0)


def wages_for(state, year, sizes, low, high):
    """Wages between low and high times the poverty line of the first size, clear of every limit for each of the sizes."""
    while True:
        w = round(R.uniform(low, high) * (L.GUIDE[year][0] + L.GUIDE[year][1] * (sizes[0] - 1)) / 50) * 50
        if not any(L.near_a_limit(state, year, s, w) for s in sizes):
            return w


def children(most=3):
    return sorted(R.randint(0, 18) for _ in range(R.choice([1, 1, 2, 2, 3][: most + 2])))


def drawn():
    out = []
    for year in (2025, 2026):
        for i in range(260):  # ordinary: children in states with a separate program
            state, couple, ages = R.choice(ORDINARY), R.random() < 0.55, children()
            out.append(home("ordinary, children", year, state, wages_for(state, year, [1 + couple + len(ages)], 1.0, 3.6), ages, couple, grandparent=R.random() < 0.08))
        for i in range(50):  # ordinary: states that cover them through Medicaid
            state, couple, ages = R.choice(THROUGH_MEDICAID), R.random() < 0.55, children()
            out.append(home("ordinary, children, state without a separate program for them", year, state, wages_for(state, year, [1 + couple + len(ages)], 1.0, 3.6), ages, couple))
        for i in range(30):  # ordinary: no children
            state, couple = R.choice(ORDINARY), R.random() < 0.5
            out.append(home("ordinary, no children", year, state, wages_for(state, year, [1 + couple], 0.8, 4.0), [], couple))
        for i in range(20):
            state, ages = R.choice(ORDINARY[:28]), children()
            out.append(home("doesn't take it up, entered", year, state, wages_for(state, year, [1 + len(ages)], 1.6, 2.6), ages, takes_up=False))
        for i in range(20):
            state, ages = R.choice(ORDINARY[:28]), children()
            out.append(home("first child on a plan at work, entered", year, state, wages_for(state, year, [1 + len(ages)], 1.6, 2.6), ages, plan="entered"))
        for i in range(20):  # the same entries as an ordinary home, other facts
            state, ages = R.choice(ORDINARY[:28]), children()
            out.append(home("first child on a plan at work, NOT entered", year, state, wages_for(state, year, [1 + len(ages)], 1.6, 2.6), ages, plan="not entered"))
        for i in range(70):  # rare: pregnant women, citizens
            state, couple, ages = R.choice(PREGNANT), R.random() < 0.5, [] if R.random() < 0.7 else [R.randint(1, 12)]
            n = 1 + couple + len(ages)
            top = {"TX": 2.3, "NE": 2.3, "KY": 2.5, "LA": 2.5, "VA": 2.3}.get(state, 3.4)
            out.append(home("rare, pregnant, citizen", year, state, wages_for(state, year, [n + 1, n], 1.4, top), ages, couple, pregnant=True))
        for i in range(60):  # rare: pregnant women without status
            state, couple = R.choice(NO_STATUS), R.random() < 0.4
            out.append(home("rare, pregnant, without immigration status", year, state, wages_for(state, year, [2 + couple, 1 + couple], 0.6, 2.8), [], couple, pregnant=True, status=False))
        for i in range(20):  # rare: California's county program for children
            county, ages, couple = R.choice([*sorted(L.COUNTY_PROGRAM), "LOS_ANGELES_COUNTY_CA"]), children(), R.random() < 0.5
            out.append(home("rare, California's county program", year, "CA", wages_for("CA", year, [1 + couple + len(ages)], 2.5, 3.5), ages, couple, county=county))
        for i in range(20):  # rare: some months of family Medicaid first
            state, ages, months = R.choice(["AL", "NY", "TX", "GA", "PA", "FL"]), children(2), R.randint(1, 11)
            out.append(home("rare, months of family Medicaid entered", year, state, wages_for(state, year, [1 + len(ages)], 2.26, 2.45 if state != "TX" else 2.4), ages, months=months))
    return out


def named():
    out = []
    add = lambda note, *a, **k: out.append(home("named", *a, note=note, **k))  # noqa: E731
    for y in (2025, 2026):
        add("1 Texas, child 8, $35,000", y, "TX", 35000, [8], mother=35)
        add("2 Texas, children 8 and 10, $45,000", y, "TX", 45000, [8, 10], mother=35)
        add("3 Florida, couple, 8 and 11, $55,000", y, "FL", 55000, [8, 11], couple=True, mother=35)
        add("4 New York, child 9, $43,000", y, "NY", 43000, [9], mother=35)
        add("5 Alabama, child 9, grandparent, $45,000", y, "AL", 45000, [9], grandparent=True, mother=35)
        add("6 Louisiana, child 8, $50,000", y, "LA", 50000, [8], mother=35)
        add("7 California, pregnant, alone, $50,000", y, "CA", 50000, [], pregnant=True, mother=28)
        add("8 San Mateo County, child 9, $60,000", y, "CA", 60000, [9], county="SAN_MATEO_COUNTY_CA", mother=35)
        add("9 Maryland, pregnant without status, $30,000", y, "MD", 30000, [], pregnant=True, status=False, mother=28)
        add("9b Minnesota, the same", y, "MN", 30000, [], pregnant=True, status=False, mother=28)
        add("10 home 4, doesn't take it up", y, "NY", 43000, [9], takes_up=False, mother=35)
        add("10b home 4, child's plan at work entered", y, "NY", 43000, [9], plan="entered", mother=35)
        add("Kentucky, pregnant, $44,000", y, "KY", 44000, [], pregnant=True, mother=28)
        add("Ohio, child 8, $45,000", y, "OH", 45000, [8], mother=35)
        add("Georgia, three children, $60,000", y, "GA", 60000, [4, 8, 11], mother=35)
        add("Colorado, child 8, $48,000", y, "CO", 48000, [8], mother=35)
        add("Kansas, child 18, $42,000", y, "KS", 42000, [18], mother=45)
        add("Kansas, child 19, $42,000", y, "KS", 42000, [19], mother=45)
        add("Massachusetts, child 8, $50,000", y, "MA", 50000, [8], mother=35)
        add("Washington, child 8, $55,000", y, "WA", 55000, [8], mother=35)
        add("Alabama, 8 and 11, $46,000, two months of family Medicaid", y, "AL", 46000, [8, 11], months=2, mother=34)
        add("Alabama, 8 and 11, $46,000, none", y, "AL", 46000, [8, 11], mother=34)
        add("New York, 8 and 11, $48,000, two months of family Medicaid", y, "NY", 48000, [8, 11], months=2, mother=34)
    for m in (1, 11, 12):
        add(f"limit: Alabama, 8 and 11, $46,000, {m} months of family Medicaid", 2026, "AL", 46000, [8, 11], months=m, mother=34)
    for w in (85667.99, 85668.00, 85668.01):
        add(f"limit: New York, child 9, ${w:,.2f}", 2025, "NY", w, [9], mother=35)
    for w in (107940.00, 107940.01, 107940.02):
        add(f"limit: New York, children 9 and 11, ${w:,.2f}", 2025, "NY", w, [9, 11], mother=35)
    for w in (29196.00, 29196.01, 43572.00, 43572.01):
        add(f"limit: Texas, child 8, ${w:,.2f}", 2025, "TX", w, [8], mother=35)
    for y in (2023, 2024):
        add("year: Texas, child 8, $35,000 (law: main's amount)", y, "TX", 35000, [8], mother=35, law=-1)
        add("year: New York, child 9, $43,000 (law: main's amount)", y, "NY", 43000, [9], mother=35, law=-1)
        add("year: California, pregnant, $45,000 (law: main's amount)", y, "CA", 45000, [], pregnant=True, mother=28, law=-1)
    for y in (2027, 2028, 2031, 2034):
        add("year: Texas, child 8", y, "TX", round(35000 * 1.03 ** (y - 2025), 0), [8], mother=35, law=L.price("TX", y))
    for y, law in ((2035, -2), (2050, -2)):
        add("year: Texas, child 8 (after CMS's table)", y, "TX", round(35000 * 1.028 ** (y - 2025), 0), [8], mother=35, law=law)
    return out


def all_homes():
    homes = named() + drawn()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


def neighbours(year):
    """Five other households, one of which stands before each home in the second run."""
    y = year
    return [home("other", y, "TX", 41000, [7, 9], mother=33), home("other", y, "MD", 24000, [], pregnant=True, status=False), home("other", y, "OH", 90000, [2], couple=True),
            home("other", y, "KY", 41000, [], pregnant=True), home("other", y, "NY", 60000, [0, 5, 12], couple=True)]


if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter(h["kind"] for h in H))
    print("with CHIP by hand", collections.Counter(h["kind"] for h in H if h["law"] > 0))
    for h in H[:46]:
        print(h["year"], h["note"], f"{h['law']:,.2f}")
    for h in H[46:70]:
        print(h["year"], h["note"], f"{h['law']:,.2f}")
