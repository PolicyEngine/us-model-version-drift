"""An independent reader's invented Arkansas homes for 2024, and the lawful TEA and SNAP amounts, worked out apart from the model."""
import math, random
from decimal import Decimal as D, ROUND_HALF_UP
from itertools import product

R = random.Random(2712)
pick = lambda *a: R.choice(a)
chance = lambda x: R.random() < x
d = lambda x: D(str(x))
cents = lambda x: x.quantize(D("0.01"), ROUND_HALF_UP)
whole = lambda x: int(x.quantize(D("1"), ROUND_HALF_UP))
# 20 CAR part 502: payments by size, $513 and $3,000. FNA tables for fiscal years 2024 and 2025, 48 states.
PAY = [0, 81, 162, 204, 247, 286, 331, 373, 415, 457]
TABLE = {
    2024: dict(most=[0, 291, 535, 766, 973, 1155, 1386, 1532, 1751], off=[0, 198, 198, 198, 208, 244, 279, 279, 279], gross=[0, 1580, 2137, 2694, 3250, 3807, 4364, 4921, 5478], net=[0, 1215, 1644, 2072, 2500, 2929, 3357, 3785, 4214], save=2750, save_old=4250),
    2025: dict(most=[0, 292, 536, 768, 975, 1158, 1390, 1536, 1756], off=[0, 204, 204, 204, 217, 254, 291, 291, 291], gross=[0, 1632, 2215, 2798, 3380, 3963, 4546, 5129, 5712], net=[0, 1255, 1704, 2152, 2600, 3049, 3497, 3945, 4394], save=3000, save_old=4500),
}


def person(age, **k):
    return {**dict(age=age, id1=0, id2=0, own=0, support=0, wages=0, assets=0, k12=age < 18, parents=[], care=[]), **k}


def wage(p, m):
    return d(p["months"][m] if p.get("months") else p["wages"])


def tea_units(f, choice):
    """Each child under 18 with the parents and stepparents in the home, or else with the one relative who joins. A shared adult joins two children's families (§ 502-402(b) and (f)(3))."""
    P = f["people"]; mate = {a: b for a, b in f["couples"]} | {b: a for a, b in f["couples"]}; out = []
    for i, p in enumerate(P):
        if p["age"] >= 18: continue
        adults = set(p["parents"]) | {mate[j] for j in p["parents"] if j in mate}
        if not adults and p["care"]: adults = {p["care"][min(choice, len(p["care"]) - 1)]}
        if not adults: continue
        new = {i} | adults
        for u in [u for u in out if u & new]: out.remove(u); new |= u
        out.append(new)
    return out


def month_law(f, m, choice):
    P = f["people"]; support = [cents(d(p["support"]) / 12) for p in P]; total = 0; cash = set()
    for u in tea_units(f, choice):
        earned = sum((wage(P[i], m) for i in u if P[i]["age"] >= 18), D(0))
        if cents(earned * d("0.8") + sum((support[i] for i in u), D(0))) > 513: continue
        if sum((cents(d(P[i]["assets"])) for i in u), D(0)) > 3000: continue
        total += PAY[min(len(u), 9)]; cash |= u
    t = TABLE[2025 if m >= 9 else 2024]; n = len(P); old = any(p["age"] >= 60 for p in P)
    earned = sum((wage(p, m) for p in P if not (p["age"] < 18 and p["k12"])), D(0)); gross = earned + sum(support, D(0)) + total
    net = max(whole(gross - earned * d("0.2") - t["off"][n]), 0)
    saved = sum((cents(d(p["assets"])) for i, p in enumerate(P) if i not in cash), D(0))
    ok = len(cash) == n or (net <= t["net"][n] and (old or gross <= t["gross"][n]) and saved <= t["save_old" if old else "save"])
    return total, max(t["most"][n] - math.ceil(d("0.3") * net), 23 if n <= 2 else 0) if ok else 0


def laws(f):
    """[choice][program][month]; the second choice differs only where two relatives can be the caretaker."""
    out = []
    for c in (0, 1):
        months = [month_law(f, m, c) for m in range(12)]; out.append([[a for a, _ in months], [b for _, b in months]])
    return out


class Home:
    def __init__(s, group): s.P = []; s.returns = {}; s.pairs = []; s.kind = []; s.group = group; s.far = 90
    def add(s, ret, age, **k): s.P.append(person(age, **k)); s.returns.setdefault(ret, []).append(len(s.P) - 1); return len(s.P) - 1
    def elsewhere(s): s.far += 1; return s.far
    def ids(s, i, how):
        own = [j + 1 for j in s.P[i]["parents"]]
        a, b = dict(none=lambda: (0, 0), hers=lambda: (own[0], 0), all=lambda: (own[0], own[1] if len(own) > 1 else s.elsewhere()), one=lambda: (s.elsewhere(), 0), two=lambda: (s.elsewhere(), s.elsewhere()))[how]()
        s.P[i]["id1"], s.P[i]["id2"] = a, b
    def end(s):
        months = any(p.get("months") for p in s.P)
        if months:
            for p in s.P: p.setdefault("months", [p["wages"]] * 12)
        single = [[i] for i in range(len(s.P)) if not any(i in c for c in s.pairs)]
        return dict(group=s.group, kind="; ".join(s.kind), people=s.P, returns=list(s.returns.values()), couples=s.pairs, marital=[list(c) for c in s.pairs] + single, by_month=months)


def by_month(p, low=(0, 0, 400), high=(1000, 1500, 2000)):
    a, b = (pick(*low), pick(*high)) if chance(.5) else (pick(*high), pick(*low)); c = R.randint(1, 11); p["months"] = [a] * c + [b] * (12 - c)


SAVED = (0, 0, 500, 1000, 1400, 1500, 2000, 2750, 2750.01, 2900, 3000, 3000.01)


def minors(n=None):
    """A mother, her children, and one to three people under 18 with returns of their own, who are hers, in her care, or nobody's."""
    n = n or pick(1, 2, 2, 3); h = Home(f"{n} under 18 on their own returns"); a = R.randint(35, 52)
    M = h.add("m", a, wages=pick(0, 0, 0, 0, 400, 641.25), assets=pick(0, 0, 0, 500, 1500, 2900, 3000))
    man = pick(None, None, None, "father", "lodger"); k = R.randint(1, 2)
    for _ in range(k): c = h.add("m", R.randint(1, 14), parents=[M]); h.ids(c, pick("hers", "hers", "hers", "all"))
    if man:
        X = h.add("x", R.randint(30, 55), wages=pick(0, 0, 0, 400, 900), assets=pick(0, 0, 1000, 1400, 2700, 2800)); h.kind.append(man)
        if man == "father": h.P[1]["parents"] = [M, X]; h.ids(1, "hers"); h.P[X]["own"] = pick(0, 1)
    if chance(.15): g = h.add("g", R.randint(18, max(18, a - 17)), parents=[M], wages=pick(0, 900, 2000), assets=pick(0, 1000, 2900)); h.ids(g, "hers"); h.kind.append("grown child")
    together = n > 1 and chance(.25); truths = []
    for q in range(n):
        truth = pick("hers", "hers", "in care", "nobody's"); school = chance(.7)
        s = h.add("s" if together else f"s{q}", R.randint(13, 17), parents=[M] if truth == "hers" else [], care=[M] if truth == "in care" else [], k12=school, wages=0 if school else pick(500, 1300, 2000, 2700, 3300), support=pick(0, 0, 0, 0, 0, 0, 2400, 7200), assets=pick(*SAVED))
        how = pick("none", "none", "one", "one", "hers", "two") if truth == "hers" and chance(.4) else pick("none", "none", "one", "one", "two"); how = "none" if truth == "hers" and how == "two" else how; h.ids(s, how); truths.append(f"{truth}/{how}")
    if chance(.4): h.P[M]["own"] = sum(M in p["parents"] for p in h.P); h.kind.append("count")
    if chance(.15): by_month(h.P[M])
    h.kind.append(" + ".join(sorted(truths))); return h.end()


def one_more(n=None):
    """A mother reports one own child more than the ids show, beside two or three people under 18 whose one id names somebody elsewhere. One of them is hers."""
    n = n or pick(1, 2, 2, 3); h = Home(f"she reports one more child beside {n} with one id each"); a = R.randint(35, 52); M = h.add("m", a, wages=pick(0, 0, 0, 400, 641.25), assets=pick(0, 0, 0, 500, 1500)); c = h.add("m", R.randint(1, 14), parents=[M]); h.ids(c, pick("hers", "all"))
    truths = []
    for q in range(n):
        truth = "hers" if q == 0 else pick("in care", "nobody's")
        s = h.add(f"s{q}", R.randint(12, min(17, a - 14)), parents=[M] if q == 0 else [], care=[M] if truth == "in care" else [], support=pick(0, 0, 0, 0, 2400, 7200), assets=pick(0, 0, 0, 500, 1400, 2000, 2900, 3000.01)); h.ids(s, "one"); truths.append(truth)
    h.P[M]["own"] = 2; h.kind.append(" + ".join(sorted(truths))); return h.end()


def grandparents():
    """A married couple raises one or two grandchildren whose ids name parents elsewhere. Either may join."""
    h = Home("two grandparents"); a = R.randint(45, 64); b = min(64, max(42, a + R.randint(-9, 9))); two = chance(.25); money = lambda: dict(wages=pick(0, 0, 0, 0, 400, 641.25, 641.26, 700, 1500), assets=pick(0, 0, 0, 1000, 1500, 2000, 2750, 2750.01, 2900, 3000, 3000.01, 4250, 4250.01))
    G = h.add("g", a, **money()); H = h.add("h" if two else "g", b, **money()); h.pairs.append([G, H])
    for _ in range(pick(1, 1, 2)): c = h.add("g", R.randint(1, 16), care=[G, H]); h.ids(c, "two")
    if two: h.group = "two grandparents on two returns"
    if chance(.2): s = h.add("s", R.randint(15, 17), care=pick([G, H], []), assets=pick(*SAVED)); h.ids(s, pick("none", "one", "two")); h.kind.append("under 18 alone, " + ("in care" if h.P[s]["care"] else "nobody's"))
    if chance(.15): h.add("u", R.randint(20, 40), wages=pick(0, 900, 2000), assets=pick(0, 1000, 2900)); h.kind.append("somebody grown")
    if chance(.25): by_month(h.P[pick(G, H)])
    if max(a, b) >= 60: h.kind.append("60 or older")
    return h.end()


def homes():
    out = []
    for make, n in ((minors, 1500), (one_more, 600), (grandparents, 500)):
        k = 0
        while k < n:
            f = make()
            if len(f["people"]) <= 8: out.append(f); k += 1
    return out


p = person
alone = lambda n: [[0, 1]] + [[i] for i in range(2, n)]


def hand(name, people, returns, by_hand, couples=(), **k):
    months = any(q.get("months") for q in people)
    if months:
        for q in people: q.setdefault("months", [q["wages"]] * 12)
    c = [list(x) for x in couples]; return dict(group="hand", kind=name, people=people, returns=returns, couples=c, marital=c + [[i] for i in range(len(people)) if not any(i in x for x in c)], by_month=months, hand=by_hand, **k)


mother, child = lambda **k: p(40, **k), lambda **k: p(8, id1=1, **k)
HAND = [
    *[hand(f"mother 40, child 8, boy 17 alone with {s}", [mother(), child(), p(17, assets=s)], alone(3), dict(t1="204|162", s1=x, s9=x, s10=y)) for s, x, y in ((2750, "764|766", "768"), (2750.01, "764|0", "768"), (3000, "764|0", "768"), (3000.01, "0", "0"))],
    *[hand(f"the same, entered that nobody is responsible, {s}", [mother(), child(), p(17, assets=s, not_hers=True)], alone(3), dict(t1="162", s1=x, s9=x, s10=y)) for s, x, y in ((2750, "766", "768"), (2750.01, "0", "768"), (3000, "0", "768"), (3000.01, "0", "0"))],
    *[hand(f"boy 17 out of school earns {w}", [mother(), child(), p(17, wages=w, k12=False)], alone(3), dict(t1="204|162", s1=x)) for w, x in ((2532, "156|169"), (2532.01, "156|0"))],
    *[hand(f"grandparents 52 and 50, child 6, the younger one has {s}", [p(52), p(50, assets=s), p(6, id1=91, id2=92)], [[0, 1, 2]], dict(t1="162", s1=x, s10=y), [[0, 1]]) for s, x, y in ((2750, "766", "768"), (2750.01, "766", "768"), (3000, "766", "768"), (3000.01, "0", "0"))],
    *[hand(f"grandparents 61 and 50, child 6, the younger one has {s}", [p(61), p(50, assets=s), p(6, id1=91, id2=92)], [[0, 1, 2]], dict(t1="162", s1=x), [[0, 1]]) for s, x in ((4250, "766"), (4250.01, "0"))],
    hand("grandparents 52 and 50 on two returns, child 6, the younger one has 2900", [p(52), p(50, assets=2900), p(6, id1=91, id2=92)], [[0, 2], [1]], dict(t1="162", s1="766|0"), [[0, 1]]),
    *[hand(f"mother 40 reports two, child 11, boys 17 and 16 with one id each elsewhere, the younger one is not hers and has {s}", [p(40, own=2), p(11, id1=1), p(17, id1=91), p(16, id1=92, assets=s)], alone(4), dict(t1="204", s1=x)) for s, x in ((0, "973"), (2750, "973"), (2750.01, "0"), (3000, "0"), (3000.01, "0"))],
    hand("the same with 600 of support for the one who is not hers", [p(40, own=2), p(11, id1=1), p(17, id1=91), p(16, id1=92, support=7200)], alone(4), dict(t1="204", s1="794")),
    hand("the same, one boy only", [p(40, own=2), p(11, id1=1), p(17, id1=91)], alone(3), dict(t1="204", s1="764")),
    hand("the same, both are hers and she reports three", [p(40, own=3), p(11, id1=1), p(17, id1=91), p(16, id1=92)], alone(4), dict(t1="247", s1="961")),
    hand("the same, the elder one's id names her", [p(40, own=2), p(11, id1=1), p(17, id1=1), p(16, id1=92)], alone(4), dict(t1="204", s1="973")),
    hand("mother 40, child 8, boys 17, 16 and 15 alone with 1400 each, two are hers", [mother(), child(), p(17, assets=1400), p(16, assets=1400), p(15, assets=1400)], alone(5), dict(t1="247", s1="1154")),
    hand("the same, only two boys, both hers", [mother(), child(), p(17, assets=1400), p(16, assets=1400)], alone(4), dict(t1="247", s1="961")),
    hand("mother 40, child 8, her man 42 the father with 1400, boy 17 hers with 1400, boy 16 nobody's with 2000", [mother(), child(), p(42, assets=1400), p(17, assets=1400), p(16, assets=2000)], alone(5), dict(t1="247", s1="1154")),
    hand("mother 36, child 7, nothing: must not move", [p(36), p(7, id1=1)], [[0, 1]], dict(t1="162", t12="162", s1="535", s12="536")),
    hand("mother 36, child 7, Compact child 5: starts in March", [p(36), p(7, id1=1), p(5, id1=1, cofa=True)], [[0, 1, 2]], dict(t2="162", t3="204")),
    # second round
    *[hand(f"mother 36, child 7, father 31 who reports one, boy 16 alone with one id elsewhere, nobody's, with {s}", [p(36), p(7, id1=1), p(31, own=1), p(16, id1=92, assets=s)], alone(4), dict(t1="204", s1=x, s10=y)) for s, x, y in ((0, "973", "975"), (2750, "973", "975"), (3000.01, "0", "0"))],
    *[hand(f"mother 36, child 7, father 31 who reports one and has {a}, boy 16 alone with one id elsewhere, nobody's, with {s}", [p(36), p(7, id1=1), p(31, own=1, assets=a), p(16, id1=92, assets=s)], alone(4), dict(t1="204", s1="973")) for a, s in ((1500, 1500), (1500, 1500.01), (2000, 2000))],
    *[hand(f"mother 40 reports two and has {a}, child 11, son 17 and boy 16 with one id each elsewhere, the boy is nobody's and has {s}", [p(40, own=2, assets=a), p(11, id1=1), p(17, id1=91), p(16, id1=92, assets=s)], alone(4), dict(t1="204", s1="973")) for a, s in ((1500, 1500), (1500, 1500.01))],
]
