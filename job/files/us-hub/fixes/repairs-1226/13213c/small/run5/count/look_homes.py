"""Invented homes for this check, with the lawful Arkansas TEA and SNAP amounts by month, worked out apart from the model.

Amounts are in whole cents. Sources: 20 CAR 502-402 (who is in the unit), 502-417 ($3,000), 502-515 and -516 ($513, 80% of wages),
502-519 (payments); 7 CFR 273.2(j)(2)(i), 273.8(e)(17), 273.9(c)(7), 273.10(e); FNA's tables for fiscal years 2019, 2020, 2024 and 2025.
"""
import math
import random

R = random.Random(9_1228)
pick = lambda *a: R.choice(a)
chance = lambda x: R.random() < x

PAY = [0, 81, 162, 204, 247, 286, 331, 373, 415, 457]
# largest benefit, standard deduction, gross limit, net limit for 1 to 8 people; the step for each more; savings limit, and with somebody of 60 or older
SNAP = {
    2019: ([192, 353, 505, 642, 762, 914, 1011, 1155], [164, 164, 164, 174, 204, 234], [1316, 1784, 2252, 2720, 3188, 3656, 4124, 4592], [1012, 1372, 1732, 2092, 2452, 2812, 3172, 3532], (144, 468, 360), (2250, 3500)),
    2020: ([194, 355, 509, 646, 768, 921, 1018, 1164], [167, 167, 167, 178, 209, 240], [1354, 1832, 2311, 2790, 3269, 3748, 4227, 4705], [1041, 1410, 1778, 2146, 2515, 2883, 3251, 3620], (146, 479, 369), (2250, 3500)),
    2024: ([291, 535, 766, 973, 1155, 1386, 1532, 1751], [198, 198, 198, 208, 244, 279], [1580, 2137, 2694, 3250, 3807, 4364, 4921, 5478], [1215, 1644, 2072, 2500, 2929, 3357, 3785, 4214], (219, 557, 429), (2750, 4250)),
    2025: ([292, 536, 768, 975, 1158, 1390, 1536, 1756], [204, 204, 204, 217, 254, 291], [1632, 2215, 2798, 3380, 3963, 4546, 5129, 5712], [1255, 1704, 2152, 2600, 3049, 3497, 3945, 4394], (220, 583, 449), (3000, 4500)),
}
c = lambda x: round(x * 100)


def row(table, step, n):
    return table[n - 1] if n <= len(table) else table[-1] + (n - len(table)) * step


def units(home, choice, m):
    """The TEA units: a child under 18, the parents at home and their spouses, or the one relative who joins; whoever shares an adult is one unit."""
    P = home["people"]; spouse = {}
    for a, b in home["couples"]: spouse[a], spouse[b] = b, a
    out = []
    for i, p in enumerate(P):
        if p["age"] >= 18 or p.get("ssi") or p.get("cofa") and home["year"] == 2024 and m < 3: continue
        with_child = set(p["of"]) | {spouse[a] for a in p["of"] if a in spouse}
        if not with_child and p["care"]: with_child = {p["care"][choice % len(p["care"])]}
        if not with_child: continue
        unit = with_child | {i}
        for other in [o for o in out if o & unit]: out.remove(other); unit |= other
        out.append(unit)
    return out


def month(home, m, choice):
    P = home["people"]; n = len(P); y = home["year"]; fiscal = y + (m >= 10); tea = 0; recipients = set()
    limit = 51300 if y >= 2023 else 22300
    for u in units(home, choice, m):
        wages = sum(c(P[i]["wages"]) for i in u if P[i]["age"] >= 18)
        if wages * 8 / 10 > limit: continue
        if sum(c(P[i]["saved"]) for i in u) > 300000: continue
        tea += PAY[min(len(u), 9)]; recipients |= u
    most, off, gross_limit, net_limit, step, saved_limit = SNAP[fiscal]
    old = any(p["age"] >= 60 for p in P)
    wages = sum(c(p["wages"]) for p in P if p["age"] >= 18 or not p["school"])
    gross = wages + tea * 100
    net = max(math.floor((gross - wages * 0.2 - row(off, 0, n) * 100) / 100 + 0.5), 0)
    saved = sum(c(p["saved"]) for i, p in enumerate(P) if i not in recipients)
    passes = len(recipients) == n or (
        (old or gross <= row(gross_limit, step[1], n) * 100) and net <= row(net_limit, step[2], n) and saved <= saved_limit[old] * 100
    )
    benefit = max(row(most, step[0], n) - math.ceil(net * 0.3 - 1e-9), 23 if n <= 2 else 0) if passes else 0
    return tea, benefit


def lawful(home):
    """[choice of the caretaker][TEA or SNAP][month]"""
    out = []
    for choice in (0, 1):
        x = [month(home, m, choice) for m in range(1, 13)]; out.append([[a for a, _ in x], [b for _, b in x]])
    return out


def someone(age, wages=0, saved=0, of=(), care=(), school=True, own=0, ids=(0, 0)):
    return dict(age=age, wages=wages, saved=saved, of=list(of), care=list(care), school=school, own=own, ids=list(ids))


class Draw:
    """People are drawn in one order and stored in a random one. Ids below 100 are a row plus 1, the others name people who live elsewhere."""
    def __init__(self, group, year=2024): self.group, self.year, self.P, self.returns, self.couples, self.note, self.away = group, year, [], {}, [], [], 100
    def add(self, ret, age, **k): self.P.append(someone(age, **k)); self.returns.setdefault(ret, []).append(len(self.P) - 1); return len(self.P) - 1
    def ids(self, i, how, parent=None):
        def far(): self.away += 1; return self.away
        self.P[i]["ids"] = dict(none=lambda: [0, 0], one=lambda: [far(), 0], two=lambda: [far(), far()], hers=lambda: pick([parent + 1, 0], [0, parent + 1]), hers2=lambda: [parent + 1, far()])[how]()
    def done(self, settled=False):
        order = list(range(len(self.P))); R.shuffle(order); at = {old: new for new, old in enumerate(order)}; P = [self.P[i] for i in order]
        for p in P: p["of"] = [at[j] for j in p["of"]]; p["care"] = [at[j] for j in p["care"]]; p["ids"] = [at[j - 1] + 1 if 0 < j < 100 else j for j in p["ids"]]
        couples = [[at[a], at[b]] for a, b in self.couples]; married = {i for x in couples for i in x}
        # The first person of a return files it, so keep that person first.
        return dict(group=self.group, year=self.year, state="AR", note=", ".join(self.note), people=P, returns=[[at[i] for i in r] for r in self.returns.values()], couples=couples, marital=couples + [[i] for i in range(len(P)) if i not in married], settled=settled)


SAVED = (0, 0, 0, 500, 1000, 1375, 1375.01, 1400, 1500, 1500.01, 2000, 2750, 2750.01, 2900, 3000, 3000.01)


def minors(settled=False):
    """A mother or a father with children, perhaps a husband or wife, perhaps a man whom nothing shows, and two to six people under 18 on returns of their own."""
    q = pick(1, 2, 2, 2, 3, 3, 3, 4, 4, 5, 6); d = Draw(("settled: " if settled else "") + ("one minor alone" if q == 1 else "two or three minors alone" if q < 4 else "four to six minors alone")); a = R.randint(33, 54)
    M = d.add("m", a, wages=pick(0, 0, 0, 300, 641.25, 641.26), saved=pick(0, 0, 0, 200, 1500, 1500.01)); wed = None
    if chance(.15): wed = d.add("m", min(59, max(30, a + R.randint(-6, 6))), wages=pick(0, 0, 200), saved=pick(0, 0, 500)); d.couples.append((M, wed)); d.note.append("married")
    for _ in range(pick(1, 1, 2)): k = d.add("m", R.randint(1, 15), of=[M]); d.ids(k, pick("hers", "hers", "hers2"), M)
    if not settled and wed is None and chance(.25):
        man = pick("father", "lodger"); X = d.add("x", R.randint(32, 55), wages=pick(0, 0, 0, 400, 900), saved=pick(0, 0, 1000, 1400, 2800)); d.note.append(man)
        if man == "father": first = d.P[M + 1]; first["of"].append(X); d.ids(M + 1, "hers", M); d.P[X]["own"] = pick(0, 1)
    truths = []; together = q > 1 and chance(.2)
    for j in range(q):
        truth = pick("hers", "hers", "in care", "nobody's") if not settled else pick("hers", "nobody's"); school = chance(.75)
        s = d.add("s" if together else f"s{j}", R.randint(12, 17), of=[M] if truth == "hers" else [], care=[M] if truth == "in care" else [], school=school, wages=0 if school else pick(500, 1500, 2700), saved=pick(*SAVED))
        how = "hers" if settled and truth == "hers" else pick("none", "none", "one", "one", "two") if truth != "hers" else pick("none", "none", "one", "one", "hers"); d.ids(s, how, M); truths.append(f"{truth} ({how})")
    if chance(.5): d.P[M]["own"] = sum(M in p["of"] for p in d.P); d.note.append("she reports her children")
    d.note.append(" + ".join(sorted(truths))); return d.done(settled)


def counts():
    """A parent reports the right number of own children beside minors with one id each. Also a grown child, a niece on the parent's return, or no other child."""
    q = pick(1, 2, 2, 3, 3, 4); d = Draw("the parent's count beside minors with one id"); a = R.randint(35, 54); M = d.add("m", a, wages=pick(0, 0, 0, 641.25), saved=pick(0, 0, 0, 500, 1500))
    if chance(.8): k = d.add("m", R.randint(1, 15), of=[M]); d.ids(k, pick("hers", "hers2"), M)
    else: d.note.append("no other child")
    if chance(.25): k = d.add("m", R.randint(5, 16), care=[M]); d.ids(k, pick("one", "two")); d.note.append("a niece on the return")
    if chance(.25): g = d.add("g", R.randint(18, max(18, a - 17)), of=[M], wages=pick(0, 0, 900), saved=pick(0, 0, 1000)); d.ids(g, pick("none", "one", "hers"), M); d.note.append("a grown child")
    truths = []
    for j in range(q):
        truth = pick("hers", "hers", "in care", "nobody's"); s = d.add(f"s{j}", R.randint(12, min(17, a - 14)), of=[M] if truth == "hers" else [], care=[M] if truth == "in care" else [], saved=pick(*SAVED)); d.ids(s, "one"); truths.append(truth)
    d.P[M]["own"] = sum(M in p["of"] for p in d.P); d.note.append(" + ".join(sorted(truths))); return d.done()


def couples(year):
    """Two grandparents on one return with one to three grandchildren, sometimes with a minor alone or a lodger."""
    d = Draw(f"two grandparents in {year}", year); a = R.randint(44, 63); b = max(42, min(63, a + R.randint(-8, 8))); new = year >= 2023
    money = lambda: dict(wages=pick(0, 0, 0, 0, 641.25, 641.26) if new else pick(0, 0, 0, 0, 278.75, 278.76), saved=pick(0, 0, 0, 1000, 1500, 2250, 2250.01, 2750, 2750.01, 2900, 3000, 3000.01, 3500, 3500.01, 4250, 4250.01))
    G = d.add("g", a, **money()); H = d.add("g", b, **money()); d.couples.append((G, H))
    for _ in range(pick(1, 1, 1, 2, 3)): k = d.add("g", R.randint(0, 16), care=[G, H]); d.ids(k, "two")
    if chance(.15): s = d.add("s", R.randint(13, 17), care=pick([G, H], []), saved=pick(*SAVED)); d.ids(s, pick("none", "one", "two")); d.note.append("a minor alone, " + ("in care" if d.P[s]["care"] else "nobody's"))
    if chance(.1): d.add("u", R.randint(20, 40), wages=pick(0, 900), saved=pick(0, 1000, 2900)); d.note.append("a lodger")
    if max(a, b) >= 60: d.note.append("60 or older")
    return d.done()


def with_man():
    """A mother and a man, both with children: his own, hers, theirs, in her care or nobody's, among them two to four people under 18 on their own returns. Each parent reports the children or nothing."""
    q = pick(1, 2, 2, 3, 4); d = Draw("a mother, a man and minors alone, some of them his"); a = R.randint(33, 52)
    M = d.add("m", a, wages=pick(0, 0, 0, 300, 641.25), saved=pick(0, 0, 200, 1500)); X = d.add("x", R.randint(33, 55), wages=pick(0, 0, 0, 400), saved=pick(0, 0, 500, 1400)); common = chance(.5); d.note.append("father" if common else "lodger")
    k = d.add("m", R.randint(1, 14), of=[M, X] if common else [M]); d.ids(k, "hers", M)
    truths = []
    for j in range(q):
        truth = pick("hers", "his", "his", "in care", "nobody's"); s = d.add(f"s{j}", R.randint(12, 17), of=[M] if truth == "hers" else [X] if truth == "his" else [], care=[M] if truth == "in care" else [], saved=pick(*SAVED)); d.ids(s, pick("one", "one", "none", "two") if truth in ("in care", "nobody's") else pick("one", "one", "none")); truths.append(truth)
    for who, name in ((M, "she reports"), (X, "he reports")):
        if chance(.7): d.P[who]["own"] = sum(who in p["of"] for p in d.P); d.note.append(name)
    d.note.append(" + ".join(sorted(truths))); return d.done()


def with_status():
    """A mother who reports the right number, beside minors with one id each; one of them gets SSI, or is a Compact resident who qualifies from March 2024. Only TEA is worked out."""
    q = pick(2, 2, 3); d = Draw("minors alone, one with SSI or from a Compact country (TEA only)"); a = R.randint(35, 54); M = d.add("m", a, wages=pick(0, 0, 300), saved=pick(0, 0, 500, 1500)); k = d.add("m", R.randint(1, 15), of=[M]); d.ids(k, "hers", M); truths = []
    for j in range(q):
        truth = pick("hers", "hers", "in care", "nobody's"); s = d.add(f"s{j}", R.randint(12, 17), of=[M] if truth == "hers" else [], care=[M] if truth == "in care" else [], saved=pick(*SAVED)); d.ids(s, "one"); extra = pick("ssi", "cofa") if j == 0 else None
        if extra: d.P[s][extra] = True
        truths.append(f"{truth} {extra}" if extra else truth)
    d.P[M]["own"] = sum(M in p["of"] for p in d.P); d.note.append(" + ".join(sorted(truths))); return d.done()


def draw():
    out = []
    for make, n in ((with_man, 4500), (minors, 700), (counts, 500), (lambda: minors(True), 700)):
        some = []
        while len(some) < n:
            f = make()
            if len(f["people"]) <= 10: some.append(f)
        out += some
    return out


def elsewhere():
    """The same kinds of homes in other states: nothing may move."""
    out = []
    while len(out) < 240:
        f = pick(minors, counts, lambda: couples(2024))(); f["state"] = pick("TX", "OK", "TN", "MS", "MO", "LA", "CA", "NY")
        if len(f["people"]) <= 10: out.append(f)
    return out


def one(name, people, returns, by_hand, couples=(), year=2024, state="AR", settled=False):
    married = {i for x in couples for i in x}
    return dict(group="single", note=name, year=year, state=state, people=people, returns=returns, couples=[list(x) for x in couples], marital=[list(x) for x in couples] + [[i] for i in range(len(people)) if i not in married], settled=settled, by_hand=by_hand)


s = someone
def boys(saved, last=None, settled=False):  # mother 43, child 9, three boys who file alone; by law two of them are hers
    return [s(43, own=0), s(9, of=[0], ids=(1, 0)), s(17, of=[0], saved=saved), s(15, of=[0], saved=saved), s(14, saved=saved if last is None else last)]


def reports(own, saved, second, ids=((101, 0), (102, 0)), mother=1200):  # mother 43 who reports, child 9 with her id, boys of 17 and 15 who file alone
    return [s(43, own=own, saved=mother), s(9, of=[0], ids=(1, 0)), s(17, of=[0], ids=ids[0]), s(15, of=[0] if second else [], ids=ids[1], saved=saved)]


def kin(saved, his=True, settled=False, name="mother 41 with 200, child 7 with her id, her brother 45, "):
    """By law the brother and his son are a family of their own; or nobody is responsible for the boy."""
    people = [s(41, saved=200), s(7, of=[0], ids=(1, 0)), s(45), s(14, of=[2] if his else [], saved=saved)]
    law = "s1 938 s10 942" if his else "s1 0 s10 975" if saved > 2750 else "s1 973 s10 975"
    return one(name + f"{'his son' if his else 'nobody is responsible for the boy'} 14 alone with {saved}" + (", false entered" if settled else ""), people, ALONE(4), law, settled=settled)


def shared(saved, together, last=(101, 102)):
    """Nobody is responsible for the two boys, and that is entered. They share a return or not."""
    people = [s(40), s(8, of=[0], ids=(1, 0)), s(17, saved=saved), s(15, ids=last)]
    return one(f"mother 40, child 8, nobody's boys 17 with {saved} and 15 with ids {last}, {'one return' if together else 'two returns'}, false entered", people, [[0, 1], [2, 3]] if together else ALONE(4), "s1 973 s10 975" if saved <= 2750 else "s1 0 s10 975", settled=True)


ALONE = lambda n: [[0, 1]] + [[i] for i in range(2, n)]
OLD = lambda saved, a=57, b=49: [s(a, care=[]), s(b, saved=saved), s(5, care=[0, 1], ids=(101, 102))]
def two(wage, saved=0, his=(2, 2), father=False, second=0):
    """Mother 36 who reports two: her child of 5 with her id, and her son of 14. A man of 42 who reports two. The boys file alone, one id of each names a parent elsewhere."""
    boys = [s(age, of=[2] if x == 2 else [], ids=(102 + n, 0)) for n, (age, x) in enumerate(zip((15, 13), his))]
    return [s(36, own=2), s(5, of=[0, 2] if father else [0], ids=(1, second)), s(42, own=2, wages=wage), s(14, of=[0], ids=(101, 0), saved=saved), *boys]


SINGLE = [
    *[one(f"mother 36 reports two, child 5 with her id, his father 42 reports two, her son 14 with {x} and his son 15 alone with one id each elsewhere", two(0, x, his=(2,), father=True), ALONE(5), h) for x, h in ((0, "t1 286 s1 1142"), (3000, "t1 286 s1 1142"), (3000.01, "t1 0 s1 0"))],
    *[one(f"mother 36 reports two, child 5 with her id, her brother 42 reports two and earns {w}, her son 14 and his sons 15 and 13 alone with one id each elsewhere", two(w), ALONE(6), h) for w, h in ((0, "t1 408 s1 1347"), (641.25, "t1 408 s1 1193"), (641.26, "t1 204 s1 1254"), (1800, "t1 204 s1 976"))],
    one("the same entries with 641.26, but he is the father of the children of 5 and 15, and the boy of 13 is nobody's", two(641.26, his=(2, 0), father=True), ALONE(6), "t1 0 s1 1315"),
    one("the same father, the second id of the child of 5 names him", two(641.26, his=(2, 0), father=True, second=3), ALONE(6), "t1 0 s1 1315"),
    one("the brother with 641.26, the second id of the child of 5 names a father elsewhere", two(641.26, second=109), ALONE(6), "t1 204 s1 1254"),
    one("case 2: the father with 641.26, her son of 14 with 3000.01", two(641.26, 3000.01, his=(2, 0), father=True), ALONE(6), "t1 0 s1 0"),
    one("case 3: the same, the second id of the child of 5 names him", two(641.26, 3000.01, his=(2, 0), father=True, second=3), ALONE(6), "t1 0 s1 0"),
    *[kin(x) for x in (2799.99, 2800, 2800.01, 2900)], *[kin(x, False) for x in (2750, 2750.01, 2900)], kin(2900, False, True),
    one("the largest drawn home: mother 46 with 200, child 3, son 15 with 1500.01, a man of 51, his son 12 with 2000, nobody's boy 17 with 1500.01", [s(51), s(17, saved=1500.01, ids=(101, 0)), s(15, saved=1500.01, of=[5], ids=(103, 0)), s(12, saved=2000, of=[0], ids=(102, 0)), s(3, of=[5], ids=(0, 6)), s(46, saved=200)], [[5, 4], [0], [1], [3], [2]], "t1 366 s1 1359 s10 1367"),
    *[shared(x, y) for x in (2750, 2750.01) for y in (True, False)], shared(2750.01, True, (0, 0)),
]
