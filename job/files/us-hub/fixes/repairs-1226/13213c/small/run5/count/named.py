"""Single households with the lawful amounts by hand. ``hand``: {("tea" or "snap", month or "year"): amount}."""
P = lambda age, ids=(0, 0), **k: {**dict(age=age, id1=ids[0], id2=ids[1], own=0, ssi=False, support=0, wages=0, assets=0, cofa=False, dep=False), **k}
steps = lambda a, b, n=6: [a] * n + [b] * (12 - n)
ALL = []


def add(key, people, taxes, marital=None, year=2024, unit=None, **hand):
    """hand as t1=162, s7=0, ty=1944 (the year)."""
    by_month = any("months" in p for p in people); n = len(people)
    if by_month:
        for p in people: p.setdefault("months", [p["wages"]] * 12)
    assert sorted(i for t in taxes for i in t) == list(range(n)), key
    marital = marital or []; marital = marital + [[i] for i in range(n) if not any(i in m for m in marital)]
    ALL.append(dict(kind=key, people=people, taxes=taxes, marital=marital, year=year, by_month=by_month, unit=unit, hand=hand))


T2 = [[0, 1], [2]]
# Two families in one home (20 CAR 502-402(f)(3)(A)): the mother and her child, the daughter and hers.
add("mother 38 with 400, child 6, daughter 19 with 1,300, her child 1 whose one id names a father elsewhere, on the grandmother's return", [P(38, own=2, wages=400), P(6, (1, 0)), P(19, (1, 0), own=1, wages=1300), P(1, (95, 0))], [[0, 1, 3], [2]], t1=162)
add("the same without wages", [P(38, own=2), P(6, (1, 0)), P(19, (1, 0), own=1), P(1, (95, 0))], [[0, 1, 3], [2]], t1=324)
for sav in (0, 2750, 2750.01, 2900, 3000.01):
    x = {} if sav > 3000 else dict(s1=746, s7=938)
    add(f"mother 45 with {sav}, child 10, daughter 22 with 1,000 until June, child 3", [P(45, own=2, assets=sav), P(10, (1, 91)), P(22, (1, 91), own=1, months=steps(1000, 0)), P(3, (3, 93))], [[0, 1], [2, 3]], t1=162 if sav <= 3000 else 0, t7=324 if sav <= 3000 else 162, **x)
add("two partners, each with a child, second parent's wages 1,300", [P(36, own=1), P(7, (1, 0)), P(34, own=1, wages=1300), P(5, (3, 0))], [[0, 1], [2, 3]], t1=162)
add("parent 36 and child 7 beside a Compact parent with 2,000 and a Compact child", [P(36, own=1), P(7, (1, 0)), P(34, own=1, wages=2000, cofa=True), P(5, (3, 0), cofa=True)], [[0, 1], [2, 3]], t1=162, t3=162)
# Support on a parent on SSI.
for y, s in ((2022, 3600), (2022, 2676), (2024, 9600)):
    for own in (2, 0):
        add(f"{y} parent on SSI with {s} for the son of 18, child 8, both named, own {own}", [P(45, own=own, ssi=True, support=s), P(8, (1, 0)), P(18, (1, 0))], [[0, 1, 2]], year=y, t1=81)
add("2022 parent on SSI with 3600 for the son of 19", [P(45, own=2, ssi=True, support=3600), P(8, (1, 0)), P(19, (1, 0))], [[0, 1, 2]], year=2022, t1=81)
add("2022 parent on SSI with 3600 for the son of 20, or for the child of 8", [P(45, own=2, ssi=True, support=3600), P(8, (1, 0)), P(20, (1, 0))], [[0, 1, 2]], year=2022, t1=0)
add("2022 the 3600 entered on the son of 18", [P(45, own=2, ssi=True), P(8, (1, 0)), P(18, (1, 0), support=3600)], [[0, 1, 2]], year=2022, t1=81)
add("2022 the 3600 entered on the child of 8", [P(45, own=2, ssi=True), P(8, (1, 0), support=3600), P(18, (1, 0))], [[0, 1, 2]], year=2022, t1=0)
add("2022 mother on SSI with 3600 for her son of 18, husband, child 8", [P(40, own=2, ssi=True, support=3600), P(42, own=1), P(8, (1, 2)), P(18, (1, 91))], [[0, 1, 2, 3]], [[0, 1]], year=2022, t1=162)
add("2024 parent 39 on SSI with 7200, child 9 named, child 6 on SSI with an id elsewhere, own not entered", [P(39, ssi=True, support=7200), P(9, (1, 0)), P(6, (99, 0), ssi=True)], [[0, 1, 2]], t1=81, ty=972)
add("2024 parent 39 on SSI with 7200, child 8 named, child 5 on SSI without ids, own not entered", [P(39, ssi=True, support=7200), P(8, (1, 0)), P(5, ssi=True)], [[0, 1, 2]], t1=81, ty=972)
add("the same, own 2", [P(39, own=2, ssi=True, support=7200), P(9, (1, 0)), P(6, (99, 0), ssi=True)], [[0, 1, 2]], t1=81)
add("the same, own 1: the count is filled", [P(39, own=1, ssi=True, support=7200), P(9, (1, 0)), P(6, (99, 0), ssi=True)], [[0, 1, 2]], t1=0)
add("2024 parent 45 on SSI with 7200, child 8 named, student 18 without ids files alone", [P(45, ssi=True, support=7200), P(8, (1, 0)), P(18)], [[0, 1], [2]], t1=81, ty=972)
add("2024 parent 37 on SSI with 10800, citizen child 8, Compact child 5", [P(37, own=2, ssi=True, support=10800), P(8, (1, 0)), P(5, (1, 0), cofa=True)], [[0, 1, 2]], t1=81, t3=0)
# The mother's stepparent.
for who, x, w, ids in (("stepfather 46", 46, 2000, (2, 91)), ("stepfather 46", 46, 0, (2, 91)), ("stepfather 50", 50, 2000, (2, 91)), ("stepfather 23", 23, 2000, (2, 91)), ("stepfather 23", 23, 0, (2, 0)), ("stepfather 46", 46, 2000, (91, 2))):
    add(f"{who} with {w}, wife 48, mother 24 with ids {ids}, child 3", [P(x, own=1, wages=w), P(48, own=1), P(24, ids, own=1), P(3, (3, 0))], [[0, 1], [2, 3]], [[0, 1]], t1=162, s1=506 if w else 973)
for x, w in ((30, 1100), (30, 0), (33, 1100), (36, 0), (55, 1100), (55, 0)):
    add(f"mother 33, child 7, her father 60 and his wife {x} with {w}, who reports the mother", [P(33, (3, 0), own=1), P(7, (1, 0)), P(60, own=1), P(x, own=1, wages=w)], [[0, 1], [2, 3]], [[2, 3]], t1=162, ty=1944)
add("uncle 43 with 2,000, wife 44, her son 19 with two ids, sister 30 with two ids, child 3", [P(43, own=1, wages=2000), P(44, own=1), P(19, (2, 91)), P(30, (97, 98), own=1), P(3, (4, 0))], [[0, 1], [2], [3, 4]], [[0, 1]], t1=162, s1=699)
add("uncle 43 with 2,000, his stepson 19 with two ids elsewhere, sister 30, child 3", [P(43, own=1, wages=2000), P(19, (91, 92)), P(30, (97, 98), own=1), P(3, (3, 0))], [[0], [1], [2, 3]], t1=162)
add("stepfather 52 with 1,900, mother 35 with both parents entered, child 5", [P(52, own=1, wages=1900), P(35, (91, 92), own=1), P(5, (2, 0))], [[0], [1, 2]], t1=162, ty=1944)
add("father 52 with 1,900, the same entries", [P(52, own=1, wages=1900), P(35, (91, 92), own=1), P(5, (2, 0))], [[0], [1, 2]], t1=0)
add("father 52 with 1,900, the child's second id names him", [P(52, own=1, wages=1900), P(35, (91, 92), own=1), P(5, (2, 1))], [[0], [1, 2]], t1=0)
add("stepfather 52 with 1,900, the child's second id names a father elsewhere", [P(52, own=1, wages=1900), P(35, (91, 92), own=1), P(5, (2, 93))], [[0], [1, 2]], t1=162)
# Step 5: the reporter isn't older than the mother.
for who, t in (("father", 0), ("stepmother of the mother", 162)):
    add(f"{who} 34 with 2,000, mother 34 without ids, child 9", [P(34, own=1, wages=2000), P(34), P(9, (2, 0))], [[0], [1, 2]], t1=t)
add("stepmother 34 with 2,000, the child's second id names a father elsewhere", [P(34, own=1, wages=2000), P(34), P(9, (2, 93))], [[0], [1, 2]], t1=162)
# SNAP beside a man who may be the father.
for ids in ((1, 0), (1, 3)):
    add(f"mother 40, child 17 out of school with 3,000, man 45, child's ids {ids}", [P(40, own=1), P(17, ids, wages=3000, k12=False), P(45)], T2, t1=204, s1=44)
add("the same, the second id names a father elsewhere", [P(40, own=1), P(17, (1, 91), wages=3000, k12=False), P(45)], T2, t1=162, s1=0)
add("mother 40, child 17 out of school with 3,000, man 45 with 2,800", [P(40, own=1), P(17, (1, 0), wages=3000, k12=False), P(45, wages=2800)], T2, s1=0)
for y in (2023, 2024):
    add(f"{y} mother 35, child 12, man 23 who reports a child, 2,900", [P(35, own=1), P(12, (1, 0)), P(23, own=1, assets=2900)], T2, year=y, t1=204, **(dict(sy=8916) if y == 2023 else dict(s1=764)))
add("2024 the same, the second id names him", [P(35, own=1), P(12, (1, 3)), P(23, own=1, assets=2900)], T2, t1=204, s1=764)
add("2024 mother 35, child 12, man 23 who reports nothing, 2,900", [P(35, own=1), P(12, (1, 0)), P(23, assets=2900)], T2, t1=162, s1=0)
# A grown dependent.
for side, dep in (("second", False), ("second", True), ("first", False), ("first", True)):
    r = [[0, 1], [2, 3]] if side == "second" else [[0, 1, 3], [2]]
    add(f"mother 42, child 8, father 40 who reports, somebody of 19 on the {side} parent's return, dependent entered: {dep}", [P(42, own=1), P(8, (1, 0)), P(40, own=1), P(19, dep=dep)], r, t1=204, ty=2448)
add("the 19-year-old's id names the father", [P(42, own=1), P(8, (1, 0)), P(40, own=2), P(19, (3, 0))], [[0, 1], [2, 3]], t1=204)
for side, dep in (("second", False), ("second", True)):
    add(f"the same with own 2, on the {side} parent's return, dependent entered: {dep}", [P(42, own=1), P(8, (1, 0)), P(40, own=2), P(19, dep=dep)], [[0, 1], [2, 3]], t1=204, ty=2448)
# The older error: a father who is older than the mother.
for w, t in ((0, 204), (1800, 0)):
    add(f"mother 36, child 8, father 40 with {w}, reports", [P(36), P(8, (1, 0)), P(40, own=1, wages=w)], T2, t1=t)
add("mother 36 with eight children, father 40 with 1,800, reports eight", [P(36, own=8)] + [P(a, (1, 0)) for a in (16, 14, 12, 10, 8, 6, 4, 2)] + [P(40, own=8, wages=1800)], [list(range(9)), [9]], t1=0)
# Residents from the Compact states in SNAP (older error).
add("Compact parent 36 with 490, citizen child 7", [P(36, own=1, cofa=True, wages=490), P(7, (1, 0))], [[0, 1]], sy=4823)
add("citizen parent 36 with 490, Compact child 7", [P(36, own=1, wages=490), P(7, (1, 0), cofa=True)], [[0, 1]], sy=4753)
# Must not move.
add("parent 36 and child 7, nothing", [P(36, own=1), P(7)], [[0, 1]], t1=162, t7=162, s1=535, s7=535)
add("mother 36, child 7, father 31 who reports, 1,800", [P(36), P(7, (1, 0)), P(31, own=1, wages=1800)], T2, t1=0)
add("mother 36, child 7, father 31 who reports, nothing", [P(36), P(7, (1, 0)), P(31, own=1)], T2, t1=204)
add("mother 36, child 7, uncle 40 with 2,900, the second id elsewhere", [P(36, own=1), P(7, (1, 92)), P(40, assets=2900)], T2, t1=162, s1=0)

# Notes of the description.
for w, a in ((0, 162), (1800, 162)):
    add(f"note: mother 40, child 2 and child 9 on SSI without ids, man 44 with {w} who reports the child on SSI", [P(40), P(2), P(9, ssi=True), P(44, own=1, wages=w)], [[0, 1, 2], [3]], t1=a, ty=a * 12)
add("note: the same with ids and 1800", [P(40), P(2, (1, 0)), P(9, (1, 4), ssi=True), P(44, own=1, wages=1800)], [[0, 1, 2], [3]], t1=162, ty=1944)
add("note: mother 36 with eight children, father 40 with 1800 reports one of them", [P(36)] + [P(a, (1, 0)) for a in (2, 3, 5, 7, 9, 11, 13, 15)] + [P(40, own=1, wages=1800)], [list(range(9)), [9]], t1=0, ty=0)
add("note: mother 36 with eight children, father 40 with 1800 reports one of them and that child's second id names him", [P(36)] + [P(2, (1, 10))] + [P(a, (1, 0)) for a in (3, 5, 7, 9, 11, 13, 15)] + [P(40, own=1, wages=1800)], [list(range(9)), [9]], t1=0, ty=0)
