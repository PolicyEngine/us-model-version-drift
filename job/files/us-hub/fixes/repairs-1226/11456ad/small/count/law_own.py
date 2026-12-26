"""The lawful grant for the homes of own_homes.py, worked out from N.J.A.C. 10:90 and not from the model. It builds on law_nj.py and changes three things:
support paid is read as 10:90-3.16(b)3-4 and 3.8(g)1 word it (off the joint income of parents outside the unit, and off the unit's total income);
the $100 or $200 of 3.8(h) goes by the children in the unit; and a student of 18 who has a child is read in two ways: "child", as 2.7(a)1 words it (children up to 19
who are full-time students in secondary school), or "parent" (somebody of 18 with a child files for that child)."""
from fractions import Fraction as F
import law_nj as L
money, most, test = L.money, L.most, L.test


class Own(L.Home):
    def __init__(self, home, month, enrolled, reading):
        self.reading = reading; super().__init__(home, month, enrolled)

    def dependent(self, i):
        return self.minor(i) or self.p[i]["age"] == 18 and bool(self.get(i, "student")) and (self.reading == "child" or not self.kids_of(i))

    def support(self, kids, inside, gross):
        got = sum((money(g["amount"]) for q in self.p.values() for g in q.get("gets") or [] if g["for"] in inside), F(0))
        return got if gross else max(got - (200 if sum(k in inside for k in kids) > 1 else 100), F(0))

    def unit(self, adults, kids, deemers=(), nothing=(), label="unit"):
        people = list(dict.fromkeys([*adults, *kids])); inside = [i for i in people if self.eligible(i)]; paid = lambda i: money(self.get(i, "paid"))
        if not any(k in inside for k in kids) and not (kids and any(a in inside for a in adults)): return F(0)
        out = [i for i in people if i not in inside and i not in nothing and (any(i in self.parents(k) and self.minor(k) and k in inside for k in kids) or self.spouse(i) in inside)] + list(deemers); amounts = []
        for gross in (True, False):
            total = sum((self.income(i, gross) for i in inside if i not in nothing), F(0)) + self.support(kids, inside, gross)
            joint = max(sum((self.income(i, gross) - paid(i) for i in out), F(0)), F(0))
            amounts.append(max(total + joint - sum((paid(i) for i in inside), F(0)), F(0)))
        if sum((money(self.get(i, "savings")) for i in people if i in inside or any(i in self.parents(k) for k in inside) or self.spouse(i) in inside), F(0)) > L.SAVINGS: return F(0)
        if not self.enrolled and amounts[0] > test(len(inside)): return F(0)
        got = max(most(len(inside)) - amounts[1], F(0)); self.notes.append((label, sorted(inside), float(amounts[0]), float(amounts[1]), float(got))); return got


def by_law(home, month, reading="child"):
    h = Own(home, (2026, month), month > 1, reading); return float(h.total()), h.notes


def cent_law(home, month):
    """The families of the group "a cent", new applicants in January and enrolled afterwards: pay after the disregard, plus the rest, less support paid, if the yearly income is within the limit."""
    if home["cent"] > 0 and month == 1: return 0.0
    if "sums" not in home:  # support paid is more than three quarters of the pay, so nothing is left after the disregard of half or more
        row = home["people"][0]["row"]; pay = money(row["employment_income_before_lsr"]) + money(row["self_employment_income_before_lsr"]); assert pay / 2 < money(row["alimony_expense"]); return 425.0
    s = home["sums"]; share = F(0) if month == 1 else F(1, 2)  # 12 and 9 hours a week
    counts = s["earned"] * share + s["unearned"] + max(s["support"] - 12 * 20000, 0) - s["paid"]
    return float(max(644 - max(F(counts), F(0)) / 1200, F(0)))
