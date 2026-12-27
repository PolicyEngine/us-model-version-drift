"""The check's own 28 households by hand and 2,520 drawn ones, taken over word for word from its count."""
import random

# The law, typed from the acts and the revenue procedures. Joint returns only.
STD = {2019: 24400, 2023: 27700, 2024: 29200, 2025: 31500, 2026: 32200}
LIMIT = {2019: 4200, 2023: 4700, 2024: 5050, 2025: 5200, 2026: 5300}
CHILD = {2023: (600, 400, 200, 100, 75, 50, 25), 2024: (622, 414, 207, 103, 77, 51, 25), 2025: (637, 424, 212, 106, 79, 53, 26), 2026: (656, 437, 218, 109, 82, 54, 27)}


def deduction(year, gains):
    if gains <= 0: return 0.0
    return min(gains, 2500.0) if year >= 2025 else max(0.4 * gains, min(gains, 1000.0))


def owed(year, agi, gains_off, dependents, children):
    base = max(agi - STD[year] - gains_off - 4000 * max(dependents - 1, 0), 0)
    steps = ((8000, .015), (17000, .032), (25000, .043), (50000, .047), (215000, .049)) if year >= 2025 else ((8000, .017), (8000, .032), (8000, .047), (291000, .049))
    total = 0.0
    for width, rate in steps:
        part = min(base, width); total += part * rate; base -= part
    total += base * .059
    if year < 2023: return total
    row = sum(agi > x for x in (25000, 50000, 75000, 100000, 200000, 350000))
    return total - CHILD[year][row] * children


def person(age, wages=0, gains=0, **more):
    return {"age": age, "employment_income": wages, "long_term_capital_gains": gains, **more}


def home(kind, year, people, couple, agi, law, status="JOINT"):
    return dict(kind=kind, year=year, people=people, couple=couple, agi=agi, law=law, status=status)



# 1. Households by hand. The lawful amounts are typed in, not computed.
N = {}
def named(label, year, people, couple, agi, d, t, status="JOINT"): N[label] = home(label, year, people, couple, agi, (d, t), status)
for cents in (5049.99, 5050, 5050.01): named(f"L1 couple 38+17, child 15; the older earns {cents:,.2f}, the younger has 3,000 of gains", 2024, [person(38, cents), person(17, 0, 3000), person(15)], [0, 1], cents + 3000, 1200, None)
for cents in (5199.99, 5200, 5200.01): named(f"L2 2025, couple 38+17, child 15; the younger has {cents:,.2f} of gains", 2025, [person(38), person(17, 0, cents), person(15)], [0, 1], cents, 2500, None)
for year in (2025, 2026): named(f"L3 the same with 5,250 of gains in {year}", year, [person(38), person(17, 0, 5250), person(15)], [0, 1], 5250, 2500, None)
for cents in (4199.99, 4200, 4200.01): named(f"L4 2019, the same with {cents:,.2f} of gains", 2019, [person(38), person(17, 0, cents), person(15)], [0, 1], cents, round(.4 * cents, 2), None)
for year in (2018, 2019): named(f"S1 {year}, couple 38+17, child 15; 60,000 of wages of the older, 12,000 of gains of the younger", year, [person(38, 60000), person(17, 0, 12000), person(15)], [0, 1], 72000, 4800 if year == 2019 else None, 1689.20 if year == 2019 else None)
named("S2 2026, couple 40+17, child 16; 75,000 of wages, 15,000 of gains of the younger", 2026, [person(40, 75000), person(17, 0, 15000), person(16)], [0, 1], 90000, 2500, 1879.10)
named("M1 two parents 45+43, 90,000 of wages, 12,000 of gains, children of 17 with 25,000 of gains and of 12 (must not move)", 2024, [person(45, 90000, 12000), person(43), person(17, 0, 25000), person(12)], [0, 1], 102000, 4800, 2574.00)
named("M2 widowed parent 45, 90,000 of wages, 12,000 of gains, child of 17 with 25,000 of gains (must not move)", 2024, [person(45, 90000, 12000), person(17, 0, 25000)], None, 102000, 4800, 2847.00)
W1 = lambda age, o, y, oi=0, yi=0, om={}, ym={}, w=75000, g=15000, fm={}: [person(age, w, g, **fm), person(o, 0, oi, **om), person(y, 0, yi, **ym)]
named("W1 filer 16 whose spouse died, parent 40 and the parent's spouse 17 (must not move)", 2024, W1(16, 40, 17), [1, 2], 90000, 6000, 2081.20)
named("W2 filer 18, sibling 17 with 10,000 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 10000), [1, 2], 90000, 6000, 1978.20)
named("W3 filer 17, sibling 16 with 10,000 of gains, the sibling's spouse 40", 2024, W1(17, 40, 16, 0, 10000), [1, 2], 90000, 6000, 1978.20)
named("W4 filer 18, disabled sibling 40 with 10,000 of gains, that sibling's spouse 17", 2024, W1(18, 40, 17, 10000, 0, dict(is_permanently_and_totally_disabled=True)), [1, 2], 90000, 6000, 1978.20)
named("W5 filer 18, sibling 17 with 5,049.99 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 5049.99), [1, 2], 90000, 6000, 1978.20)
named("W6 filer 18, sibling 17 with 5,050 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 5050), [1, 2], 90000, 6000, 1978.20)
named("W7 filer 18, 150,000 of wages, sibling 17 with 100,000 of gains, the sibling's spouse 40", 2024, W1(18, 40, 17, 0, 100000, w=150000, g=0), [1, 2], 150000, 0, 5238.20)
named("W8 disabled filer 30, 75,000 of wages, child 17 with 10,000 of gains, the child's spouse 45", 2024, W1(30, 45, 17, 0, 10000, fm=dict(is_permanently_and_totally_disabled=True)), [1, 2], 90000, 6000, 1978.20)
named("W9 filer 35, stepchild 17 with 10,000 of gains, the stepchild's spouse 50 (must not move)", 2024, W1(35, 50, 17, 0, 10000), [1, 2], 90000, 6000, 1978.20)
named("T1 couple 40+17, child 18, only the younger spouse has income: 75,000 of wages, 15,000 of gains", 2024, [person(40), person(17, 75000, 15000), person(18)], [0, 1], 90000, 6000, 2174.20)
named("B1 couple 20+17, baby 1, the younger has 3,000 of gains, nothing else", 2024, [person(20), person(17, 0, 3000), person(1)], [0, 1], 3000, 1200, None)
named("B2 couple 17+16, baby 1, the older has 3,000 of gains, nothing else", 2024, [person(17, 0, 3000), person(16), person(1)], [0, 1], 3000, 1200, None)

# 2. The draw
rng = random.Random(20261227); R = lambda lo, hi, step=100: rng.randrange(lo, hi + 1, step); draw = []
maybe = lambda chance, value: value() if rng.random() < chance else 0
DIS = dict(is_permanently_and_totally_disabled=True); EACH = 360
def files(kind, year, people, couple, filers, dependents, children):
    """The filers' own gains, income and dependents give the lawful amounts."""
    agi = sum(people[i]["employment_income"] + people[i]["long_term_capital_gains"] for i in filers)
    d = deduction(year, sum(people[i]["long_term_capital_gains"] for i in filers))
    draw.append(home(kind, year, people, couple, agi, (d, owed(year, agi, d, dependents, children) if agi > 76000 else None)))
for i in range(EACH):
    year = (2023, 2024, 2025, 2026)[i % 4]; lim = LIMIT[year]
    # a. A couple with children of up to 18 files. The income is little, near the limit, or high.
    o, y = rng.randint(18, 60), rng.randint(15, 17); level = rng.choice(("little", "near", "high", "high")); oldest_child = max(0, min(18, o - 15))
    if level == "little": a, b = person(o, R(0, lim - 200), 0), person(y, 0, R(0, lim - 200))
    elif level == "near": a, b = person(o, maybe(.5, lambda: lim + rng.choice((-1, 0, 1)))), person(y, 0, lim + rng.choice((-1, 0, 1)))
    else: a, b = person(o, maybe(.8, lambda: R(40000, 150000)), maybe(.5, lambda: R(0, 40000))), person(y, maybe(.4, lambda: R(1000, 90000)), maybe(.7, lambda: R(0, 40000)))
    kids = [person(rng.randint(0, oldest_child), maybe(.2, lambda: R(100, 9000)), maybe(.2, lambda: R(100, 20000))) for _ in range(rng.choice((1, 1, 2, 3)))]
    files("a. adult and spouse of 15 to 17 file, one to three children of up to 18", year, [a, b, *kids], [0, 1], [0, 1], len(kids), len(kids))
    # b. The same couple alone.
    files("b. adult and spouse of 15 to 17 file, nobody else", year, [dict(a), dict(b)], [0, 1], [0, 1], 0, 0)
    # c. A filer whose spouse died claims a parent of any age and the parent's spouse of 15 to 17, both under the limit, and perhaps younger siblings.
    f = rng.randint(15, 18); more = [person(rng.randint(0, f - 1), 0, maybe(.3, lambda: R(100, 20000))) for _ in range(rng.choice((0, 0, 1)))]; F = person(f, R(77000, 150000), maybe(.6, lambda: R(0, 40000)))
    files("c. filer of 15 to 18 whose spouse died, parent of 33 to 60 and the parent's spouse of 15 to 17 under the limit", year, [F, person(rng.randint(33, 60), 0, maybe(.4, lambda: R(0, lim - 100))), person(rng.randint(15, 17), 0, maybe(.4, lambda: R(0, lim - 100))), *more], [1, 2], [0], 2 + len(more), len(more))
    # d. A filer whose spouse died claims a younger sibling with or without income and the sibling's spouse of 18 to 60.
    f = rng.randint(16, 18); s = rng.randint(15, f - 1); F = person(f, R(77000, 150000), maybe(.6, lambda: R(0, 40000)))
    files("d. filer of 16 to 18 whose spouse died, younger sibling of 15 to 17 with or without income, the sibling's spouse of 18 to 60 under the limit", year, [F, person(rng.randint(18, 60)), person(s, 0, maybe(.7, lambda: R(0, 40000)))], [1, 2], [0], 2, 1)
    # e. Two parents or one whose spouse died, with teenagers who have gains.
    two = i % 2; p = [person(rng.randint(35, 60), R(77000, 150000), maybe(.6, lambda: R(0, 40000)))] + ([person(rng.randint(35, 60))] if two else [])
    teens = [person(rng.randint(13, 17), 0, R(0, 30000)) for _ in range(rng.choice((1, 2)))]
    files("e. parents of 35 to 60, one or both alive, children of 13 to 17 with gains", year, [*p, *teens], [0, 1] if two else None, list(range(len(p))), len(teens), len(teens))
    # f. A parent whose spouse died claims a married child of 17 and the child's spouse of 18 to 30 under the limit.
    files("f. parent of 35 to 60 whose spouse died, married child of 16 or 17, the child's spouse of 18 to 23", year, [person(rng.randint(36, 60), R(77000, 150000), maybe(.6, lambda: R(0, 40000))), person(rng.randint(18, 23), 0, maybe(.4, lambda: R(0, lim - 100))), person(rng.randint(16, 17), 0, maybe(.6, lambda: R(0, 30000)))], [1, 2], [0], 2, 1)
    # g. Two spouses under 18 and children of up to 2.
    a, b = person(17, maybe(.7, lambda: R(77000, 150000)), maybe(.7, lambda: R(0, 30000))), person(rng.randint(15, 16), 0, maybe(.4, lambda: R(0, 20000))); kids = [person(rng.randint(0, 2)) for _ in range(rng.choice((0, 1, 2)))]
    files("g. spouses of 17 and 15 or 16 file, up to two children of up to 2", year, [a, b, *kids], [0, 1], [0, 1], len(kids), len(kids))
assert len(draw) == 7 * EACH

