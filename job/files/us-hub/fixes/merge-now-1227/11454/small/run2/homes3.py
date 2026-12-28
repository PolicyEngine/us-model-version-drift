"""Made-up Massachusetts homes with a child in care for the new commit of 11454: facts, entries, and the year's aid by law worked out from the facts alone. Imports nothing of the model.
Law. 606 CMR 10.04(2)(a)3: the income of the parents who live with the child in care counts, not that of caregivers or other adult family members. 10.02: the family is the parents, their dependent children and their dependent relatives at home. A prize of the four weeks before the authorization counts at one twelfth a month (manual of September 30, 2021, 4.1.1(B)), installments at their monthly amount.
The fee is at most 7% of the family's income since July 1, 2024 (M.G.L. c. 15D, s. 2(e); St. 2024, c. 140, ss. 26 and 264), which main doesn't have. Without CAP the rule follows the fee chart as main holds it.
Fee chart: income over the poverty line (whole dollars, guideline in effect on October 1) times the share of its level; half more for a second child in care, a quarter more for each further one. Over 85% of the state median there is no aid. Work in cents.
A person is [age, return, role, facts]; role H filer, S spouse on the return, D dependent."""
import random
LINE = {"2024": (15060, 5380), "2025": (15650, 5500), "2026": (15960, 5680)}
STEP = {"2024": [218, 268, 317, 367, 417, 412, 408], "2025": [231, 283, 336, 389, 442, 438, 434], "2026": [231, 283, 336, 389, 442, 438, 434]}
TOP = {"2024": [7595, 9382, 11169, 12956, 14743, 15078, 15413], "2025": [7994, 9874, 11755, 13636, 15517, 15869, 16222], "2026": [8273, 10219, 12166, 14112, 16059, 16424, 16789]}
STEP27 = [240, 294, 349, 403, 458, 454, 450]  # the chart from October 2026
FEE = 110000  # cents a month for a child in care


def month_aid(chart, size, cents, kids, cap=True):
    """Aid for one month in cents; cents = countable income of the month."""
    size = min(max(size, 2), 8); base, more = LINE[chart]; line = (base + more * (size - 1) + 6) // 12 * 100
    if cents > TOP[chart][size - 2] * 100: return 0
    over = max(cents - line, 0); step = (STEP27 if cap and chart == "2026" else STEP[chart])[size - 2] * 100; level = 1
    while level < 28 and over > (level - 1) * step: level += 1
    share = {1: 0, 28: 1560}.get(level, 400 + 45 * (level - 2)); weight = 4 * bool(kids) + 2 * (kids > 1) + max(kids - 2, 0)
    fee = over * share * weight / 40000; return max(FEE * kids - (min(fee, cents * .07) if cap else fee), 0)


def year_aid(year, size, cents, kids, cap=True): return round(sum(month_aid(str(year if m > 9 else year - 1), size, cents, kids, cap) for m in range(1, 13)) / 100, 2)


class H:
    def __init__(self, kind, group): self.kind, self.group, self.p, self.parent = kind, group, [], []
    def add(self, age, unit="F", role="H", **k): self.p.append(dict(age=age, unit=unit, role=role, mar=None, pay=0, stu=False, win=0, inst=0, days=0, own=None, isp=None, ids=None) | k); return len(self.p) - 1
    def kid(self, age, parents, days=0, unit="F", **k): i = self.add(age, unit, "D", days=days, stu=age >= 5, **k); self.parent += [(q, i) for q in parents]; return i
    def children(self, q): return [c for a, c in self.parent if a == q]
    def mates(self, q): return [j for j, r in enumerate(self.p) if j != q and r["mar"] and r["mar"] == self.p[q]["mar"]]
    def judge(self, year):
        care = {i for i, r in enumerate(self.p) if r["days"]}; who = {q for q, c in self.parent if c in care}; who |= {m for q in who for m in self.mates(q)}
        family = who | care | {c for q in who for c in self.children(q) if self.p[c]["role"] == "D"} | {i for i, r in enumerate(self.p) for q in who if r["role"] == "D" and self.p[q]["role"] != "D" and r["unit"] == self.p[q]["unit"]}
        prize = sum(self.p[q]["win"] * 100 / 12 + self.p[q]["inst"] * 100 for q in who); wages = sum(self.p[q]["pay"] * 100 / 12 for q in who)
        self.due = round(prize / 100, 2); self.law, self.chart = (year_aid(year, len(family), round(wages + prize, 4), len(care), c) if who else 12 * FEE / 100 * len(care) for c in (True, False)); self.luck = any(r["win"] or r["inst"] for r in self.p); return self


def pay(r, a=16, b=64): return 12 * r.randint(a * 1000 // 12, b * 1000 // 12)
def some(r, share, a=16, b=64): return pay(r, a, b) if r.random() < share else 0


ORDINARY = {"one parent": 33, "couple": 26, "one parent with a grown student": 4, "unmarried parents, two returns": 8, "unmarried parents, one return": 4, "parent, own mother on her own return": 6, "parent, brother or sister on their own return": 3, "parent, partner who isn't a parent": 4,
            "one parent who claims their mother or father": 4, "couple who claim a mother or father": 2, "grandparent claims a student and the baby": 3, "grandparent claims the child, parent on their own return": 1.5, "relative alone with the child": 1.5}
CLAIMED = {"one parent who claims their mother or father": 34, "couple who claim a mother or father": 26, "the claimed grandparent has a second grown child, own return": 12, "the claimed grandparent has a teenager on the return": 10, "parent claims the other parent, 9 to 24 years older": 10, "daughter claims her father and his child in care": 8}


def make(r, kind, group):
    h = H(kind, group); a = r.randint(22, 43); care = [r.randint(1, 4) for _ in range(r.choices((1, 2), (.83, .17))[0])]; older = [x for x in (r.randint(6, 15) for _ in range(r.choices((0, 1, 2), (.58, .3, .12))[0])) if a - x >= 18]
    def nest(ps): [h.kid(x, ps, 20) for x in care]; [h.kid(x, ps) for x in older]
    old = lambda gap=(18, 38): dict(age=a + r.randint(*gap), role="D")
    if kind.startswith("couple"):
        q = h.add(a, mar="m", pay=pay(r)); s = h.add(max(20, a + r.randint(-8, 8)), role="S", mar="m", pay=some(r, .7, 12, 46)); nest([q, s])
        if "claim" in kind: g = h.add(**old()); h.parent.append((g, r.choice((q, s))))
    elif kind.startswith("unmarried"):
        two = "two" in kind; q = h.add(a, pay=pay(r)); s = h.add(max(20, a + r.randint(-8, 8)), "X" if two else "F", "H" if two else "D", pay=some(r, .85, 12, 44) if two else 0); nest([q, s])
    elif kind.startswith("grandparent claims a student"):
        d = r.randint(17, 23); g = h.add(d + r.randint(17, 33), pay=pay(r)); s = h.kid(d, [g]); h.kid(r.randint(1, max(1, min(4, d - 16))), [s], 20); r.random() < .3 and h.kid(r.randint(6, 16), [g])
    elif kind.startswith("grandparent claims the child"):
        d = r.randint(21, 34); g = h.add(d + r.randint(17, 33), pay=pay(r)); s = h.add(d, "X", pay=pay(r, 12, 34)); h.parent.append((g, s)); [h.kid(x, [s], 20) for x in care]
    elif kind.startswith("relative"): h.add(r.randint(45, 71), pay=some(r, .7)); [h.kid(x, [], 20) for x in care]
    elif kind.startswith("daughter"):
        a = r.randint(22, 34); q = h.add(a, pay=pay(r)); f = h.add(a + r.randint(18, 32), role="D"); h.parent.append((f, q)); h.kid(care[0], [f], 20)
    elif "claims the other parent" in kind: q = h.add(a, pay=pay(r)); s = h.add(a + r.randint(9, 24), role="D"); nest([q, s])
    else:
        if "grown" in kind and "claimed" not in kind: a = r.randint(38, 50)
        if "brother" in kind: a = r.randint(26, 45)
        q = h.add(a, pay=some(r, .88)); nest([q])
        if "grown student" in kind: h.kid(r.randint(18, 22), [q])
        if "own mother" in kind: g = h.add(a + r.randint(18, 36), "X", pay=some(r, .55)); h.parent.append((g, q))
        if "brother" in kind: h.add(max(19, a - r.randint(-6, 20)), "X", pay=some(r, .85))
        if "partner" in kind: h.add(max(20, a + r.randint(-8, 8)), "X", pay=some(r, .8))
        if "claims their" in kind or "claimed" in kind:
            g = h.add(**old()); h.parent.append((g, q))
            if "second" in kind: h.parent.append((g, h.add(max(20, min(h.p[g]["age"] - 18, a + r.randint(-8, 8))), "Y", pay=some(r, .85))))
            if "teenager" in kind: h.p[g]["age"] = min(h.p[g]["age"], a + 24, 62); h.kid(max(8, min(17, h.p[g]["age"] - 40)), [g])
    return h


def enter(h, mode):
    """Counts: own children at home, those of the spouse included. ids: places in the list from 1, 99 a parent elsewhere."""
    for i, r in enumerate(h.p):
        mine = sorted({c for q in (i, *h.mates(i)) for c in h.children(q)}); r["own"] = None
        if mode in ("counts", "ids and counts"): r["own"] = len(mine)
        if mode == "counts of children under 18": r["own"] = sum(h.p[c]["age"] < 18 for c in mine)
        if mode == "counts, no zeros": r["own"] = len(mine) or None
        if mode == "count of the filer only": r["own"] = len(mine) if r["role"] == "H" else None
        if mode == "is_parent": r["isp"] = bool(mine)
        named = [a + 1 for a, c in h.parent if c == i]
        if mode in ("ids", "ids and counts") and (named or r["age"] < 18): r["ids"] = (named + [99, 99])[:2]
    h.mode = mode; return h


MODES = {"counts": 40, "counts of children under 18": 12, "counts, no zeros": 8, "count of the filer only": 8, "ids": 8, "ids and counts": 8, "is_parent": 8, "nothing": 8}


def drawn(year):
    r = random.Random(f"11454 {year}"); out = []
    for group, kinds, n in (("ordinary", ORDINARY, 300), ("a filer claims an older adult", CLAIMED, 100)):
        for _ in range(n):
            h = make(r, r.choices(list(kinds), list(kinds.values()))[0], group); adults = [q for q in h.p if q["age"] >= 18]; luck = r.random()
            claimed = [q for q in adults if q["role"] == "D"]; w = r.choice(claimed if group != "ordinary" and claimed and r.random() < .65 else adults)
            if luck < .7: w["win"] = r.choice((600, 1800, 3600, 6000, 9000, 12000, 12000, 15000, 24000, 48000))
            elif luck < .82: w["inst"] = r.choice((40, 125, 250, 600, 1000))
            out.append(enter(h, r.choices(list(MODES), list(MODES.values()))[0]).judge(year))
    return out


def fixed(year):
    """Homes with amounts worked out by hand for 2026: (main, dc71ccaf49, new)."""
    out = []; W = {"win": 12000}; J = {"pay": 48000}; m = 11780.94; w = 10529.01
    def h(name, rows, want=None, mode="counts", law=None):
        x = H(name, "fixed"); [x.add(age, unit, role, **facts) for age, unit, role, facts, _ in rows]; x.parent = [(q, i) for i, row in enumerate(rows) for q in row[4]]; enter(x, mode).judge(year); x.want = want; out.append(x); return x
    child = lambda *ps: (3, "F", "D", {"days": 20}, ps)
    h("parent claims mother of 66, she wins", [(35, "F", "H", J, (2,)), child(0), (66, "F", "D", W, ())], (m, w, m)); h("the same, is_parent for both", [(35, "F", "H", J, (2,)), child(0), (66, "F", "D", W, ())], (m, w, m), "is_parent"); h("the same, ids", [(35, "F", "H", J, (2,)), child(0), (66, "F", "D", W, ())], (m, m, m), "ids")
    h("the same, the parent wins", [(35, "F", "H", J | W, (2,)), child(0), (66, "F", "D", {}, ())], (m, w, w)); h("the same, is_parent for both, the parent wins", [(35, "F", "H", J | W, (2,)), child(0), (66, "F", "D", {}, ())], (m, w, w), "is_parent"); h("the same, both win", [(35, "F", "H", J | W, (2,)), child(0), (66, "F", "D", W, ())])
    h("couple claims his mother of 66, she wins", [(35, "F", "H", J | {"mar": "m"}, (3,)), (34, "F", "S", {"pay": 36000, "mar": "m"}, ()), child(0, 1), (66, "F", "D", W, ())], (8345.93, 6358.81, 8345.93))
    for age in (49, 50, 51): h(f"claimed mother of {age}, {age - 35} years older, student", [(35, "F", "H", J, (2,)), child(0), (age, "F", "D", W | {"stu": True}, ())], (m, w, w if age < 50 else m))
    h("claimed mother with a second child of 30 on his own return, count 2", [(35, "F", "H", J, (2,)), child(0), (66, "F", "D", W, ()), (30, "X", "H", {"pay": 30000}, (2,))], (m, w, m))
    h("claimed mother of 58 with a teenager of 15 on the return, count 2", [(35, "F", "H", J, (2,)), child(0), (58, "F", "D", W | {"stu": True}, ()), (15, "F", "D", {}, (2,))], (12363.31, 11348.19, 12363.31))
    h("parent claims the other parent, 16 years older, who wins", [(34, "F", "H", J, ()), child(0, 2), (50, "F", "D", W | {"stu": True}, ())], (m, w, m)); h("parent claims the other parent, 14 years older, who wins", [(34, "F", "H", J, ()), child(0, 2), (48, "F", "D", W | {"stu": True}, ())], (m, w, w))
    h("daughter claims her father of 60 and his child in care, count 2, he wins", [(30, "F", "H", J, (2,)), child(2), (60, "F", "D", W | {"stu": True}, ())], (m, w, w)); h("the same, count 1 for the child under 18", [(30, "F", "H", J, (2,)), child(2), (60, "F", "D", W | {"stu": True}, ())], (m, w, m), "counts of children under 18")
    h("grandparent of 45 claims student and child, wins", [(45, "F", "H", J | W, ()), (20, "F", "D", {"stu": True}, (0,)), child(1)], (m, m, m)); h("one parent wins", [(35, "F", "H", J | W, ()), child(0)], (11048.72, 9254.59, 9254.59)); h("claimed mother, count for her only", [(35, "F", "H", J, (2,)), child(0), (66, "F", "D", W, ())], None, "counts")
    out[-1].p[0]["own"] = 0; return out


def homes(year): return drawn(year) + fixed(year)
def group_of(h): return "is_parent" if any(r["isp"] is not None for r in h.p) else "ids" if any(r["ids"] for r in h.p) else "none"
def text(h): return " ; ".join(f"{r['age']}{r['unit']}{r['role']}" + "".join(f" {k}{r[k]}" for k in ("pay", "win", "inst", "days", "own") if r[k]) + (f" ids{r['ids']}" if r["ids"] else "") + (" isp" if r["isp"] else "") for r in h.p)


if __name__ == "__main__":
    import collections
    for y in (2025, 2026): X = homes(y); print(y, len(X), collections.Counter(x.group for x in X), sum(x.luck for x in X), "with a prize;", sum(any(r["role"] == "D" and r["age"] > 30 and (r["win"] or r["inst"]) for r in x.p) for x in X), "with a prize of a claimed adult over 30"); print(collections.Counter(x.kind for x in X if x.group != "fixed"), collections.Counter(x.mode for x in X))
    for x in fixed(2026): print(f"{x.kind[:75]:75} want {x.want} law {x.law} chart {x.chart}")
    print(year_aid(2026, 2, 400000, 1), year_aid(2026, 2, 500000, 1), year_aid(2026, 3, 800000, 1), year_aid(2025, 4, 700000, 2))
