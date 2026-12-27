"""Compares main with the change and with the law, worked out here apart from the model."""
import collections, json, sys
from fractions import Fraction as F

import homes

main, now = (json.load(open(p)) for p in sys.argv[1:3])
num = lambda row: [float.fromhex(x) for x in row]
ROWS = {int(y): {int(k): v for k, v in q.items()} for y, q in json.load(open(sys.argv[3])).items()}
LIMIT = {False: [30, 30, 30, 30, 14], True: [75, 75, 75, 75, 35]}
losers = 0


def sort(name, facts, m, n, law, tolerance=0.011):
    global losers
    c, further, most = collections.Counter(), 0, 0
    for f, a, b, l in zip(facts, m, n, law, strict=True):
        ra, rb = abs(a - l) <= tolerance, abs(b - l) <= tolerance
        c["both" if ra and rb else "now" if rb else "main" if ra else "neither"] += 1
        if abs(b - l) > abs(a - l) + tolerance:
            further += 1
            most = max(most, abs(b - l))
            if losers < 200:
                losers += 1
                print("  LOSER", name, f, "main", a, "now", b, "law", l)
    print(f"{name} ({len(facts)}): right in both {c['both']}, only now {c['now']}, only on main {c['main']}, in neither {c['neither']} | further from the law {further}, most {most}")
    return c


def discount(cost, tribal):
    return float(sum(min(F(x), F(cost) / 12) for x in LIMIT[tribal]))


def moves(name):
    a, b = num(main[name]["acp|2024"]), num(now[name]["acp|2024"])
    na, nb = num(main[name]["net"]), num(now[name]["net"])
    d = [y - x for x, y in zip(a, b)]
    off = [abs((y - x) - e) for x, y, e in zip(na, nb, d)]
    pairs = collections.Counter((round(x, 2), round(y, 2)) for x, y in zip(a, b))
    print("  moves: up", sum(x > 0.01 for x in d), "at most", max(d), "| down", sum(x < -0.01 for x in d), "at most", min(d), "| net income beside the benefit, most", max(off), "| most common", pairs.most_common(6))


print("BROADBAND, 2024")
for name, grant in (("parents, zero", 0), ("parents, grant", 1000)):
    facts = homes.parents(grant)[1]
    law = [discount(600, False) if grant else 0.0 for _ in facts]
    sort(name, facts, num(main[name]["acp|2024"]), num(now[name]["acp|2024"]), law)
    moves(name)
name = "parents, nothing"
print(name)
moves(name)
for name, earlier in (("families, earlier year", True), ("families, no earlier year", False)):
    facts = homes.families(1200, earlier)[1]
    other = now[name + ", other routes"]
    routes, cost = num(other["is_acp_eligible|2024"]), num(other["broadband_cost_after_lifeline|2024"])
    assert cost == num(now[name]["broadband_cost_after_lifeline|2024"]) == num(main[name]["broadband_cost_after_lifeline|2024"])
    law = [discount(c, f["tribal"]) if f["grant"] > 0 or r else 0.0 for f, r, c in zip(facts, routes, cost)]
    a, b = num(main[name]["acp|2024"]), num(now[name]["acp|2024"])
    sort(name, facts, a, b, law)
    for t in (False, True):
        pick = [i for i, f in enumerate(facts) if f["tribal"] == t]
        sort(f"  {'Tribal land' if t else 'elsewhere'}", [facts[i] for i in pick], [a[i] for i in pick], [b[i] for i in pick], [law[i] for i in pick])
    print("  main less law: most", max(x - l for x, l in zip(a, law)), "least", min(x - l for x, l in zip(a, law)), "| now less law: most", max(abs(x - l) for x, l in zip(b, law)))
    moves(name)
    for y in (2022, 2023):
        p, q = main[name][f"acp|{y}"], now[name][f"acp|{y}"]
        print(f"  {y}: benefit above zero for {sum(float.fromhex(x) > 0 for x in q)}, different in any bit {sum(x != z for x, z in zip(p, q))}")

rnd = lambda v: int(F(v) + F(1, 2)) if v >= 0 else -int(-F(v) + F(1, 2))
STANDARD = {2022: (12950, 19400), 2023: (13850, 20800), 2024: (14600, 21900)}
POVERTY = {2022: (13590, 18310), 2023: (14580, 19720), 2024: (15060, 20440)}
PROTECTED = {2024: (17310, 51960), 2025: (17890, 53710), 2026: (18310, 54950)}
WORK = {2024: 4730, 2025: 4890, 2026: 5000}
TABLE = {
    2024: [(20600, 0, 22), (25800, 4532, 25), (31000, 5832, 29), (36300, 7340, 34), (41500, 9142, 40), (None, 11222, 47)],
    2025: [(21300, 0, 22), (26700, 4686, 25), (32000, 6036, 29), (37500, 7573, 34), (42900, 9443, 40), (None, 11603, 47)],
    2026: [(21800, 0, 22), (27300, 4796, 25), (32800, 6171, 29), (38400, 7766, 34), (43900, 9670, 40), (None, 11870, 47)],
}


def award(f):
    """The Student Aid Index worksheets (Formulas B and C) with Form 6251 and the printed Tax Table."""
    y, w, parent = f["year"], f["wages"], f["kind"] == "parent"
    ty, x = y - 2, max(0, w - STANDARD[y - 2][parent])
    assert 3000 <= x < 100000
    printed = ROWS[ty][x // 50 * 50][3 if parent else 0]
    tentative = F(26, 100) * max(0, f["amt_income"] - homes.EXEMPTION[ty])
    tax = rnd(max(0, max(F(printed), tentative) - (2000 if parent else 0)))
    pay = rnd(F(145, 10000) * w) + rnd(F(62, 1000) * w)
    available = w - tax - pay - PROTECTED[y][parent] - (min(rnd(F(35, 100) * w), WORK[y]) if parent else 0)
    if not parent:
        sai = max(-1500, rnd(F(available, 2)))
    elif available < 0:
        sai = max(-1500, rnd(F(22, 100) * available))
    else:
        low = 0
        for top, base, rate in TABLE[y]:
            if top is None or available <= top:
                sai = rnd(base + F(rate, 100) * (available - low))
                break
            low = top
    line = F(w, POVERTY[ty][parent])
    if line <= (F(225, 100) if parent else F(175, 100)):
        return tax, 7395, printed, tentative
    a = 5 * rnd(F(7395 - max(sai, 0), 5)) if sai < 7395 else 0
    if a < 740:
        a = 740 if line <= (4 if parent else F(275, 100)) and not (y >= 2026 and sai >= 14790) else 0
    return tax, a, printed, tentative


print("ALTERNATIVE MINIMUM TAX, entered income from the exemption to twice the exemption")
total = {}
for kind in ("single", "parent"):
    F_, M, N, L, TM, TN, TL, older = [], [], [], [], [], [], [], 0
    for y, n in ((2024, 134 if kind == "single" else 100), (2025, 133 if kind == "single" else 100), (2026, 133 if kind == "single" else 100)):
        facts, name = homes.minimum(y, n, kind, 500 if kind == "single" else 900)[1], f"minimum {kind} {y}"
        laws = [award(f) for f in facts]
        F_ += facts
        L += [l[1] for l in laws]
        TL += [l[0] for l in laws]
        M += num(main[name]["pell"])
        N += num(now[name]["pell"])
        TM += num(main[name]["tax"])
        TN += num(now[name]["tax"])
        for f, l in zip(facts, laws):
            f["minimum tax"] = l[3] > l[2]
    print("return with a minimum tax:", sum(f["minimum tax"] for f in F_), "of", len(F_))
    sort(f"award, {kind}", F_, M, N, L)
    # Main keeps the tax's cents, so it is right within half a dollar.
    sort(f"tax, {kind}, within 0.50", F_, TM, TN, TL, 0.501)
    wrong = [(f, a, b, l) for f, a, b, l in zip(F_, M, N, L) if abs(b - l) > 0.01]
    old = [t for t in wrong if kind == "single" and F(175, 100) < F(t[0]["wages"], POVERTY[t[0]["year"] - 2][0]) <= F(225, 100)]
    print("  wrong now:", len(wrong), "| of these single students without children between 175% and 225%:", len(old), "| the others:", [t for t in wrong if t not in old][:20])
    print("  tax off by more than a cent now:", sum(abs(a - b) > 0.01 for a, b in zip(TN, TL)), "| on main by more than half a dollar:", sum(abs(a - b) > 0.501 for a, b in zip(TM, TL)))

print("MINIMUM TAX AND INCOME TAX OF EVERY FILER, main against now")
for y in (2022, 2024, 2026):
    a, b = main[f"filers {y}"], now[f"filers {y}"]
    print(y, "filers", len(a["amt"]), "with a minimum tax", sum(float.fromhex(x) > 0 for x in b["amt"]), "| minimum tax different in any bit", sum(x != z for x, z in zip(a["amt"], b["amt"])), "| income tax different in any bit", sum(x != z for x, z in zip(a["tax"], b["tax"])))
print("DONE")
