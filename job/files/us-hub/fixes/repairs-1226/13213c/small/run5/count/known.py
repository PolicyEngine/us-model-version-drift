"""Single homes with amounts by hand: {"t1": TEA in January, "s7": SNAP in July}. Two amounts where the entries fit two families."""
def p(age, **k): return {**dict(age=age, id1=0, id2=0, own=0, ssi=False, support=0, wages=0, assets=0, cofa=False, dep=False), **k}
def h(name, people, taxes, hand, year=2024, marital=None, **k):
    by_month = any("months" in q for q in people)
    if by_month:
        for q in people: q.setdefault("months", [q["wages"]] * 12)
    return dict(kind=name, people=people, taxes=taxes, marital=marital or [[i] for i in range(len(people))], hand=hand, year=year, by_month=by_month, **k)
T = [[0, 1], [2]]; T2 = [[0, 1, 2]]
C7 = dict(id1=1)
ALL = [
    *[h(f"mother 36, child 7, father 31 who reports, wages {w}", [p(36), p(7, id1=1), p(31, own=1, wages=w)], T, x) for w, x in ((641.24, dict(t1=204)), (641.25, dict(t1=204, s1=610)), (641.26, dict(t1=0, s1=671)))],
    *[h(f"parent 40 on SSI with support of {s / 12:.2f}, children 9 and 5", [p(40, own=2, ssi=True, support=s), p(9, id1=1), p(5, id1=1)], T2, dict(t1=x)) for s, x in ((6155.88, 162), (6156, 162), (6156.12, 0))],
    h("the same with 513.01 and a son of 18", [p(40, own=3, ssi=True, support=6156.12), p(9, id1=1), p(5, id1=1), p(18, id1=1)], [[0, 1, 2, 3]], dict(t1="162 or 0")),
    h("the same with 513.01 and a son of 20", [p(40, own=3, ssi=True, support=6156.12), p(9, id1=1), p(5, id1=1), p(20, id1=1)], [[0, 1, 2, 3]], dict(t1=0)),
    h("2022: support of 223.00 and a son of 20", [p(45, own=2, ssi=True, support=2676), p(8, id1=1), p(20, id1=1)], T2, dict(t1=81), 2022),
    h("2022: support of 223.01 and a son of 20", [p(45, own=2, ssi=True, support=2676.12), p(8, id1=1), p(20, id1=1)], T2, dict(t1=0), 2022),
    h("2022: support of 223.01 and a son of 19", [p(45, own=2, ssi=True, support=2676.12), p(8, id1=1), p(19, id1=1)], T2, dict(t1="81 or 0"), 2022),
    h("mother 36, child 7, Compact child 5", [p(36), p(7, id1=1), p(5, id1=1, cofa=True)], T2, dict(t2=162, t3=204, t12=204)),
    h("the same beside a sister 30 with 2,000 and her Compact child 4", [p(36), p(7, id1=1), p(5, id1=1, cofa=True), p(30, wages=2000), p(4, id1=4, cofa=True)], [[0, 1, 2], [3, 4]], dict(t2=162, t3=204)),
    h("parent 36 and child 7, nothing (must not move)", [p(36), p(7, id1=1)], [[0, 1]], dict(t1=162, t7=162, s1=535, s7=535)),
    *[h(f"mother 40, child 8, son 17 with 2,900 who files alone, {n}", [p(40, own=o), p(8, id1=1), p(17, assets=2900, **i)], T, dict(t1=204, s1=764)) for n, o, i in (("no ids, no counts", 0, {}), ("the son's id names her", 0, dict(id1=1)), ("she reports two children", 2, {}))],
    *[h(f"mother 40, child 8, cousin 17 with 2,900 who files alone, {n}", [p(40, own=o), p(8, id1=1), p(17, assets=2900, **i)], T, dict(t1=162, s1=0)) for n, o, i in (("no ids, no counts", 0, {}), ("two ids elsewhere, nobody responsible", 0, dict(id1=91, id2=92)), ("she reports one child, nobody responsible", 1, {}))],
    h("mother 40, child 8, son 17 out of school with 2,700 who files alone, no ids, no counts", [p(40), p(8, id1=1), p(17, wages=2700, k12=False)], T, dict(t1=204, s1=116)),
    h("mother 40, child 8, cousin 17 out of school with 2,700 who files alone, no ids, no counts", [p(40), p(8, id1=1), p(17, wages=2700, k12=False)], T, dict(t1=162, s1=0)),
    h("mother 40 with 1,500, child 8, son 17 with 1,300 who files alone, no ids, no counts", [p(40, assets=1500), p(8, id1=1), p(17, assets=1300)], T, dict(t1=204, s1=764)),
    h("mother 40, child 8, son 17 with 2,900 on her return, no ids, no counts", [p(40), p(8, id1=1), p(17, assets=2900)], T2, dict(t1=204, s1=764)),
    h("stepfather 46 with 641.26, wife 48, mother 24 whose ids name her and a father elsewhere, child 3", [p(46, own=1, wages=641.26), p(48, own=1), p(24, id1=2, id2=91, own=1), p(3, id1=3)], [[0, 1], [2, 3]], dict(t1=162, s1=832), marital=[[0, 1], [2], [3]]),
    *[h(f"mother 36 without ids, child 7, father {a} who reports and earns 2,000", [p(36), p(7, id1=1), p(a, own=1, wages=2000)], T, dict(t1=0)) for a in (35, 36, 37)],
    *[h(f"mother 36 whose two ids name parents elsewhere, child 7, father {a} who reports and earns 2,000", [p(36, id1=91, id2=92), p(7, id1=1), p(a, own=1, wages=2000)], T, dict(t1=0)) for a in (35, 36, 37)],
    h("two sisters: 35 with 2,800 of savings and a child of 9, 30 with 900 of wages and a child of 4", [p(35, own=1, assets=2800), p(9, id1=1), p(30, own=1, wages=900), p(4, id1=3)], [[0, 1], [2, 3]], dict(t1=162, s1=770)),
    *[h(f"parent 40 with {a}, child 8, sibling 22 with 300,000", [p(40, assets=a), p(8, id1=1), p(22, id1=1, assets=300000)], T, dict(t1=x, s1=0)) for a, x in ((2999.99, 162), (3000, 162), (3000.01, 0))],
    *[h(f"parent 36, children 9 and 7, wages {w} until June", [p(36, own=2, months=[w] * 6 + [0] * 6), p(9, id1=1), p(7, id1=1)], T2, dict(s1=x, t7=204, s7=764)) for w, x in ((2694, 178), (2694.01, 0))],
    # this round
    *[h(f"boy 17 files alone with {a}", [p(40), p(8, id1=1), p(17, assets=a)], T, dict(t1="204 or 162", s1=x)) for a, x in ((2750, "764 or 766"), (2750.01, "764 or 0"), (2900, "764 or 0"), (3000, "764 or 0"), (3000.01, 0))],
    h("boy 17 out of school with 2,700, one id elsewhere", [p(40), p(8, id1=1), p(17, id1=91, wages=2700, k12=False)], T, dict(t1="204 or 162", s1="116 or 0", s12="120 or 0")),
    h("boy 17 out of school with 3,300 and a brother of 22", [p(40), p(8, id1=1), p(17, wages=3300, k12=False), p(22, id1=1)], [[0, 1], [2], [3]], dict(t1="204 or 162", s1=0)),
    h("boy 17 with 2,900 and support of 600", [p(40), p(8, id1=1), p(17, assets=2900, support=7200)], T, dict(t1="0 or 162", s1=0)),
    h("brothers 17 and 15 file together, 1,400 each", [p(40), p(8, id1=1), p(17, assets=1400), p(15, assets=1400)], [[0, 1], [2, 3]], dict(t1="247 or 162", s1="961 or 0")),
    h("boys 17 and 15 file alone, 2,900 and 200", [p(40), p(8, id1=1), p(17, assets=2900), p(15, assets=200)], [[0, 1], [2], [3]], dict(t1="204 or 162", s1="973 or 0")),
    h("boy 17 with 2,900 and a man of 42 with 1,000", [p(40), p(8, id1=1), p(17, assets=2900), p(42, assets=1000)], [[0, 1], [2], [3]], dict(s1="973, 961 or 0")),
    h("grandmother 55, child 8, brother 17 by ids with 2,900", [p(55), p(8, id1=91, id2=92), p(17, id1=91, id2=92, assets=2900)], T, dict(t1="204 or 162", s1="764 or 0")),
    h("wages of 1,500 until June, boy 17 with 2,900", [p(40, months=[1500] * 6 + [0] * 6), p(8, id1=1), p(17, assets=2900)], T, dict(t1=0, t7="204 or 162", s1=0, s7="764 or 0")),
    *[h(f"grandparents 52 and 50, grandchild 6, savings {x} and {y}, wages of the second {w}", [p(52, assets=x), p(50, assets=y, wages=w), p(6, id1=91, id2=92)], T2, dict(t1=162, s1=s), marital=[[0, 1], [2]]) for x, y, w, s in ((2900, 0, 0, 766), (0, 2900, 0, 766), (1500, 2900, 0, 766), (2900, 2900, 0, 0), (0, 3000, 0, 766), (0, 3000.01, 0, 0), (0, 2900, 700, 0), (0, 2900, 600, 632))],
    *[h(f"mother 39 with a protected status, wages of 300 and support of 300, child 7, father 31 with {w}", [p(39, wages=300, support=3600, prot=True), p(7, id1=1), p(31, own=1, wages=w)], T, dict(t1=x)) for w, x in ((341.25, "0 or 162"), (341.26, 0))],
    h("cousin 17 with 2,900 and two ids elsewhere on the mother's return", [p(40), p(8, id1=1), p(17, id1=91, id2=92, assets=2900)], T2, dict(t1=204, s1=764)),
    h("boy 17 out of school with 2,000 and support of 600", [p(40), p(8, id1=1), p(17, wages=2000, support=7200, k12=False)], T, dict(t1="0 or 162", s1="165 or 0")),
    h("grandparents 52 and 50 with 2,000 each, the first earns 1,000 from July", [p(52, assets=2000, months=[0] * 6 + [1000] * 6), p(50, assets=2000), p(6, id1=91, id2=92)], T2, dict(t6=162, t7="162 or 0", s6=766, s7="536 or 0"), marital=[[0, 1], [2]]),
    h("mother 40 who reports two children, child 11, boys 17 and 16 with one id each, the second with 2,750.01 and support of 200", [p(40, own=2), p(11, id1=1), p(17, id1=91), p(16, id1=92, assets=2750.01, support=2400)], [[0, 1], [2], [3]], dict(t1=204)),
    h("the same with savings of 3,000.01", [p(40, own=2), p(11, id1=1), p(17, id1=91), p(16, id1=92, assets=3000.01)], [[0, 1], [2], [3]], dict(t1=204)),
    h("the same with 0", [p(40, own=2), p(11, id1=1), p(17, id1=91), p(16, id1=92)], [[0, 1], [2], [3]], dict(t1=204)),
]
