"""Made-up Massachusetts homes with a child in care, drawn and judged by the checker of dc71ccaf49, apart from the author's homes. Facts first, entries second, the law from the facts.
Law: 606 CMR 10.02 and 10.04(2)(a)3 (income of the parents, stepparents included, who live with the child in care; family = these parents, their dependents), a prize of the four weeks before the authorization at one twelfth a month, fee charts and income tables FY2025 to FY2027."""
import random
from fractions import Fraction as F
FPG = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
WIDE = {2024: (0, 0, 218, 268, 317, 367, 417, 412, 408), 2025: (0, 0, 231, 283, 336, 389, 442, 438, 434)}
FULL = {2024: (0, 0, 7595, 9382, 11169, 12956, 14743, 15078, 15413), 2025: (0, 0, 7994, 9874, 11755, 13636, 15517, 15869, 16222), 2026: (0, 0, 8273, 10219, 12166, 14112, 16059, 16424, 16789)}
RATIO = (0, F(1), F(3, 2), F(7, 4), F(2), F(9, 4)); COST = 1100


NEW = (0, 0, 240, 294, 349, 403, 458, 454, 450)  # the chart from October 2026


def aid(year, size, monthly, kids):
    total = F(0); size = max(2, min(size, 8)); monthly = F(str(round(monthly, 6)))
    for m in range(1, 13):
        f = year if m > 9 else year - 1; a, b = FPG[f]; floor = int(F(a + b * (size - 1), 12) + F(1, 2)); w = NEW[size] if f == 2026 else WIDE[f][size]
        if monthly > FULL[f][size] + F(1, 200): continue
        over = max(monthly - floor, F(0)); level = min(1 + (-(-over // w)), 28); share = F(1) if level < 2 else F(156, 1000) if level == 28 else F(400 + 45 * (level - 2), 10000)
        total += max(COST * kids - min(over * share * RATIO[kids], monthly * F(7, 100)), F(0))  # M.G.L. c. 15D, s. 2(e)
    return round(float(total), 2)


class Home:
    def __init__(self, kind): self.kind, self.p, self.kin = kind, [], []
    def add(self, age, unit="F", role="H", **k): self.p.append(dict(age=age, unit=unit, role=role, mar=None, pay=0, stu=False, win=0, inst=0, days=0, own=None, isp=None, **{}) | k); return len(self.p) - 1
    def child(self, age, parents, unit="F", days=0, **k):
        i = self.add(age, unit, "D", days=days, stu=age >= 5, **k); self.kin += [(q, i) for q in parents]; return i
    def kids(self, q): return [c for a, c in self.kin if a == q]
    def spouses(self, q): m = self.p[q]["mar"]; return [j for j, r in enumerate(self.p) if m and r["mar"] == m and j != q]
    def lawful(self):
        """Parents of the children in care (their spouses are stepparents), the family, the income a month with and without the prize."""
        care = [i for i, r in enumerate(self.p) if r["days"]]; par = {q for q, c in self.kin if c in care}; par |= {s for q in par for s in self.spouses(q)}
        fam = par | set(care)
        for q in par: fam |= {i for i, r in enumerate(self.p) if r["role"] == "D" and (r["unit"] == self.p[q]["unit"] and self.p[q]["role"] != "D" or i in self.kids(q))}
        wages = sum(self.p[q]["pay"] for q in par) / 12; prize = sum(self.p[q]["win"] / 12 + self.p[q]["inst"] for q in par); return care, par, len(fam), wages, prize


def wage(r, lo=18, hi=62): return 600 * r.randint(lo * 1000 // 600, hi * 1000 // 600)


KINDS = {"one parent": 34, "one parent, grown student at home": 6, "couple": 24, "couple, elderly parent claimed": 2, "stepparent couple": 4, "unmarried parents, two returns": 8, "unmarried parents, one return": 4, "parent, own mother apart": 5, "parent, younger sibling or housemate apart": 4,
         "parent, partner without child": 3, "parent, partner with child": 2, "two families, all children in care": 1, "grandparent claims student and baby": 3, "grandparent claims child, parent apart": 1.5, "carer alone": 1, "carer with own teenager": .5, "carer with grown child apart": .7, "parent also claims a niece": 1}
RARE = {k: 1 for k in ("stepparent couple", "parent, own mother apart", "parent, younger sibling or housemate apart", "parent, partner with child", "two families, all children in care", "grandparent claims student and baby", "grandparent claims child, parent apart", "carer alone", "carer with own teenager", "carer with grown child apart", "parent also claims a niece", "couple, elderly parent claimed")}


def draw(r, kind):
    h = Home(kind); a = r.randint(22, 44); sib = [x for x in (r.randint(5, 16) for _ in range(r.choices((0, 1, 2), (.55, .33, .12))[0])) if a - x >= 17]; care = [r.randint(1, 4) for _ in range(r.choices((1, 2, 3), (.8, .17, .03))[0])]; work = lambda: wage(r) if r.random() < .85 else 0
    def nest(par, unit="F"): [h.child(x, par, unit, 20) for x in care]; [h.child(x, par, unit) for x in sib]
    if kind in ("one parent", "one parent, grown student at home", "parent, own mother apart", "parent, younger sibling or housemate apart", "parent, partner without child", "parent, partner with child", "two families, all children in care", "parent also claims a niece"):
        if "grown" in kind: a = r.randint(39, 50)
        if "younger" in kind: a = r.randint(34, 45)
        q = h.add(a, pay=work()); nest([q])
        if "grown" in kind: h.child(r.randint(18, 22), [q])
        if "mother" in kind: g = h.add(a + r.randint(18, 34), "X", pay=work()); h.kin.append((g, q))
        if "younger" in kind: h.add(a - r.randint(10, 22), "X", pay=work())
        if "partner" in kind: s = h.add(max(20, a + r.randint(-9, 9)), "X", pay=work()); "with child" in kind and h.child(r.randint(2, 15) if h.p[s]["age"] > 32 else 3, [s], "X")
        if "two families" in kind: s = h.add(max(20, a + r.randint(-9, 9)), "X", pay=work()); h.child(r.randint(1, 4), [s], "X", 20)
        if "niece" in kind: h.child(r.randint(2, 15), [], days=r.choice((0, 0, 20)))
    elif kind.startswith("couple"): q = h.add(a, mar="c", pay=wage(r)); s = h.add(max(20, a + r.randint(-7, 7)), role="S", mar="c", pay=wage(r, 12, 45) if r.random() < .7 else 0); nest([q, s]); "elderly" in kind and h.kin.append((h.add(a + r.randint(22, 36), role="D"), q))
    elif kind.startswith("step"): q = h.add(a, mar="c", pay=wage(r)); s = h.add(max(20, a + r.randint(-9, 9)), role="S", mar="c", pay=wage(r, 12, 45) if r.random() < .7 else 0); nest([r.choice((q, s))])
    elif kind == "unmarried parents, two returns": q = h.add(a, pay=wage(r)); s = h.add(max(20, a + r.randint(-7, 7)), "X", pay=work()); nest([q, s])
    elif kind == "unmarried parents, one return": q = h.add(a, pay=wage(r)); s = h.add(max(20, a + r.randint(-7, 7)), role="D", stu=True); nest([q, s])
    elif kind == "grandparent claims student and baby": d = r.randint(17, 23); g = h.add(d + r.randint(16, 32), pay=wage(r)); s = h.child(d, [g]); h.child(r.randint(1, max(1, min(4, d - 16))), [s], days=20); r.random() < .3 and h.child(r.randint(5, 16), [g]); r.random() < .15 and h.kin.append((g, h.add(d + r.randint(1, 4), "Y", pay=wage(r))))
    elif kind == "grandparent claims child, parent apart": d = r.randint(21, 34); g = h.add(d + r.randint(16, 32), pay=wage(r)); s = h.add(d, "X", pay=wage(r, 12, 35)); h.kin.append((g, s)); [h.child(x, [s], days=20) for x in care]
    else:
        g = h.add(r.randint(44, 72), pay=work()); [h.child(x, [], days=20) for x in care[:2]]
        if "teenager" in kind: h.p[g]["age"] = r.randint(38, 56); h.child(r.randint(8, 17), [g])
        if "grown" in kind: h.kin.append((g, h.add(h.p[g]["age"] - r.randint(17, 32) if h.p[g]["age"] > 55 else 21, "Y", pay=work())))
    return h


def enter(h, mode):
    for i, q in enumerate(h.p):
        kids = h.kids(i); step = [c for s in h.spouses(i) for c in h.kids(s) if c not in kids]
        if mode in ("counts", "ids and counts"): q["own"] = len(kids) + len(step)
        if mode == "counts of minors": q["own"] = sum(h.p[c]["age"] < 18 for c in kids + step)
        if mode == "count of one parent": q["own"] = len(kids) if q["role"] == "H" else 0
        if mode == "is_parent" and (kids or step): q["isp"] = True
        q["ids"] = ([a + 1 for a, c in h.kin if c == i] + [99, 99])[:2] if mode in ("ids", "ids and counts") and (q["role"] == "D" and q["age"] < 18 or any(c == i for _, c in h.kin)) else None


def homes(year):
    r = random.Random(77001 + year); out = []
    for label, kinds, n in (("ordinary", KINDS, 620), ("rarer kinds", RARE, 300)):
        for _ in range(n):
            h = draw(r, r.choices(list(kinds), list(kinds.values()))[0]); h.set, h.year = label, year; grown = [q for q in h.p if q["age"] >= 18]; w = r.choice(grown); luck = r.random()
            if luck < .72: w["win"] = r.choice((600, 1200, 3000, 6000, 9000, 12000, 18000, 30000, 60000))
            elif luck < .85: w["inst"] = r.choice((50, 100, 250, 500, 900))
            h.mode = r.choices(("counts", "counts of minors", "count of one parent", "ids", "ids and counts", "is_parent", "nothing"), (.42, .15, .06, .1, .09, .08, .1))[0]; enter(h, h.mode)
            care, par, size, wages, prize = h.lawful(); h.care, h.due = len(care), round(prize, 2); h.law = aid(year, size, wages + prize, len(care)) if par else round(12.0 * COST * len(care), 2); h.luck = sum(q["win"] / 12 + q["inst"] for q in h.p); out.append(h)
    return out


def text(h): return " ; ".join(f"{q['age']}{q['unit']}{q['role']}" + "".join(f" {k}{q[k]}" for k in ("pay", "win", "inst", "days", "own") if q[k]) + (f" ids{q['ids']}" if q["ids"] else "") + (" isp" if q["isp"] else "") for q in h.p)


if __name__ == "__main__":
    import collections
    H = homes(2026); print(len(H), collections.Counter(h.kind for h in H), collections.Counter(h.mode for h in H), aid(2026, 2, 4000, 1), aid(2026, 2, 5000, 1), aid(2026, 3, 8000, 1)); print(text(H[0]), H[0].law)
