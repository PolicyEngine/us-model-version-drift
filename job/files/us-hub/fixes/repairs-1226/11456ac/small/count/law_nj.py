"""New Jersey's cash aid (WFNJ/TANF) for one home in one month, worked out from the state's rules, not from the model.

Source: N.J.A.C. 10:90 as published through June 16, 2025. Sections: 2.7 (who is in the unit), 2.8 (who isn't), 2.10 (aliens), 2.17 (parents under 18),
3.1 to 3.3 (tests, Schedules I and II), 3.8 (disregards, support), 3.12 (income of people outside the unit), 3.13 and 3.14 (stepparents), 3.16 (formula for
income of people outside), 3.19 (exempt income), 3.20 (savings). Pregnant women without children: the state plan gives them General Assistance, so 0 here.

A home is {"people": [person], "good_cause": bool}. A person:
  id, age; turns18: the first month of 2026 in which somebody entered as 18 is 18; parents: ids of the parents who live here; caretaker: id of a relative who
  raises the child when no parent lives here; spouse: id; student: at 18 in secondary school and done before 19; pupil (False: a child of 5 to 17 out of school);
  ssi; status: "citizen", "lpr" or "undocumented"; years in the US; veteran; pregnant; wages, profit, ss (Social Security), other (pension, benefits,
  spousal support): a month's dollars; hours: a week's hours of wage work, None if nobody knows; paid: a month's child or spousal support paid;
  gets: [{"amount", "for": id}]: child support received; savings.
by_law(home, (year, month), enrolled): a new applicant passes the initial test first. The earnings disregard follows the calendar year, as in the description.
READINGS (keyword "how"): support "counts" (what is above $100 or $200 lowers the grant) or "state" (the state keeps it, and it doesn't lower the grant);
relative "best" (the family takes the better choice) or "in" (a needy relative goes in); step "3.14" or "in" (no rule for stepparents who aren't needy)."""
from fractions import Fraction as F

TEST = [0, 321, 638, 839, 966, 1092, 1221, 1341, 1442]  # Schedule I
MOST = [0, 214, 425, 559, 644, 728, 814, 894, 961]  # Schedule II
FEDERAL, STATE = F(725, 100), F(1592, 100)  # minimum wages, 2026
POVERTY = lambda n: F(15960 + 5680 * (n - 1), 12)
SAVINGS = 2000
HOW = dict(support="counts", relative="best", step="3.14", savings=True)
test = lambda n: TEST[n] if n < 9 else TEST[8] + 99 * (n - 8)
most = lambda n: MOST[n] if n < 9 else MOST[8] + 66 * (n - 8)


def money(x):
    return F(str(x or 0))


class Home:
    def __init__(self, home, month, enrolled=False, how=None):
        self.month, self.enrolled, self.home, self.how, self.notes = month[1], enrolled, home, {**HOW, **(how or {})}, []
        self.p = {q["id"]: q for q in home["people"]}
        self.dependents = [i for i in self.p if self.dependent(i)]

    def get(self, i, key, default=0):
        v = self.p[i].get(key)
        return default if v is None else v

    parents = lambda self, i: [x for x in self.get(i, "parents", []) if x in self.p]
    kids_of = lambda self, i: [k for k in self.p if i in self.parents(k)]

    def spouse(self, i):
        s = self.get(i, "spouse", None)
        return s if s in self.p else None

    def ssi(self, i):
        v = self.get(i, "ssi")
        return bool(v[self.month - 1]) if isinstance(v, list) else bool(v)

    def minor(self, i):
        q = self.p[i]
        return q["age"] < 18 or q["age"] == 18 and self.month < (q.get("turns18") or 0)

    def dependent(self, i):  # a child; not somebody of 18 with a child of their own
        return self.minor(i) or self.p[i]["age"] == 18 and bool(self.get(i, "student")) and not self.kids_of(i)

    def barred(self, i):  # an alien who isn't eligible (10:90-2.10)
        s = self.get(i, "status", "citizen")
        if s == "undocumented":
            return True
        if s != "lpr" or self.get(i, "years", 99) >= 5 or self.get(i, "veteran"):
            return False
        mate = self.spouse(i)
        if mate and self.get(mate, "veteran"):
            return False
        above = self.parents(i); above += [self.spouse(x) for x in above if self.spouse(x)]  # a child of the veteran or of the veteran's spouse
        return not (mate is None and self.p[i]["age"] < 21 and any(self.get(x, "veteran") for x in above))

    eligible = lambda self, i: not self.ssi(i) and not self.barred(i)

    # ---- one person's income
    def kept(self, i):  # the share of earnings that counts
        if self.month == 1:
            return F(0)
        wages, profit, hours = money(self.get(i, "wages")), money(self.get(i, "profit")), self.p[i].get("hours")
        by_profit = profit * 12 / 52 / FEDERAL
        if wages and profit or hours is None:  # wage hours can't be more than the state's minimum wage allows
            most_hours = wages * 12 / 52 / STATE
            hours = most_hours if hours is None else min(money(hours), most_hours)
        return F(1, 4) if self.month <= 7 and (money(hours) if wages else 0) + by_profit >= 20 else F(1, 2)

    def income(self, i, gross):
        earned = money(self.get(i, "wages")) + money(self.get(i, "profit"))
        if self.dependent(i) and self.get(i, "pupil", True):  # 3.19(a)7
            earned = F(0)
        return earned * (1 if gross else self.kept(i)) + money(self.get(i, "ss")) + money(self.get(i, "other"))

    outside = lambda self, i, gross: max(self.income(i, gross) - money(self.get(i, "paid")), F(0))  # 3.16(b)

    def support(self, kids, inside, gross):
        got = sum((money(g["amount"]) for q in self.p.values() for g in q.get("gets") or [] if g["for"] in inside), F(0))
        if gross:
            return got
        return F(0) if self.how["support"] == "state" else max(got - (200 if len(kids) > 1 else 100), F(0))

    # ---- one unit
    def unit(self, adults, kids, deemers=(), nothing=(), label="unit"):
        """adults: parents or relatives of the case. deemers: a minor parent's own parents outside the unit. nothing: whose income is left out."""
        people = list(dict.fromkeys([*adults, *kids])); inside = [i for i in people if self.eligible(i)]
        if not any(k in inside for k in kids) and not (kids and any(a in inside for a in adults)):
            return F(0)
        n = len(inside); amounts = []
        for gross in (True, False):
            total = sum((self.income(i, gross) for i in inside if i not in nothing), F(0)) + self.support(kids, inside, gross)
            total = max(total - sum((money(self.get(i, "paid")) for i in inside), F(0)), F(0))
            for i in people:
                if i not in inside and i not in nothing and (any(i in self.parents(k) and self.minor(k) and k in inside for k in kids) or self.spouse(i) in inside):
                    total += self.outside(i, gross)
            total += sum((self.outside(i, gross) for i in deemers), F(0))
            amounts.append(total)
        if self.how["savings"] and sum((money(self.get(i, "savings")) for i in people if i in inside or any(i in self.parents(k) for k in inside) or self.spouse(i) in inside), F(0)) > SAVINGS:
            return F(0)
        if not self.enrolled and amounts[0] > test(n):
            return F(0)
        got = max(most(n) - amounts[1], F(0))
        self.notes.append((label, sorted(map(str, inside)), float(amounts[0]), float(amounts[1]), float(got)))
        return got

    def not_needy(self, a, s, kids):
        """The children alone, when a stepparent isn't needy (3.14). a: the parent, s: the stepparent, kids: the parent's children."""
        theirs = [k for k in self.kids_of(s) if self.dependent(k)]
        mine = [k for k in kids if self.eligible(k)]
        if not mine:
            return F(0)
        size = len([i for i in {a, s, *kids, *theirs} if not self.ssi(i)])
        gross = sum((self.income(i, True) for i in {a, s, *kids, *theirs}), F(0)) + self.support(kids, kids, True) - sum((money(self.get(i, "paid")) for i in (a, s)), F(0))
        if gross >= F(3, 2) * POVERTY(size):
            return F(0)
        counts = max(self.outside(a, False) - most(1), F(0)) + sum((self.income(k, False) for k in mine), F(0)) + self.support(kids, mine, False)
        got = max(most(len(mine)) - counts, F(10))
        self.notes.append(("stepparent isn't needy", sorted(map(str, mine)), float(gross), float(counts), float(got)))
        return got

    # ---- who files together
    def family(self, adults, kids):
        """Parents with their children. A stepparent who isn't needy and a parent under 18 have rules of their own."""
        for a in adults:
            s = self.spouse(a)
            if s in adults and not any(a in self.parents(k) and s in self.parents(k) for k in kids) and self.how["step"] == "3.14":
                got = self.unit(adults, kids, label="with a stepparent")
                if got:
                    return got
                best = F(0)
                for one, two in ((a, s), (s, a)):
                    own = [k for k in kids if one in self.parents(k) or any(one in self.parents(m) for m in self.parents(k) if m in kids)]
                    if own and self.unit(adults, kids, nothing=(two,), label="without the stepparent's income"):
                        best = max(best, self.not_needy(one, two, own))
                return best
        got = self.unit(adults, kids, label="parents")
        young = [m for m in kids if self.minor(m) and any(k in kids for k in self.kids_of(m))]
        if got or not young or not adults:
            return got
        total, left = F(0), list(kids)
        for m in young:  # her own parents aren't eligible: a unit of her and her child, with their income (2.17(e), 3.16)
            own = [k for k in left if m in self.parents(k)]; left = [k for k in left if k != m and k not in own]
            total += self.unit([m], own, deemers=[x for x in self.parents(m) if x in adults], label="parent under 18")
        return total + (self.unit(adults, left, label="the others") if left else 0)

    def total(self):
        up = {i: i for i in self.p}

        def root(i):
            while up[i] != i:
                i = up[i]
            return i

        for k in self.dependents:
            for x in self.parents(k):
                up[root(k)] = root(x)
        for a in self.p:  # husband and wife, if one of them has a child here
            s = self.spouse(a)
            if s and any(k in self.dependents for k in self.kids_of(a)):
                up[root(a)] = root(s)
        families = {}
        for k in self.dependents:
            families.setdefault(root(k), [[], []])[1].append(k)
        for i in self.p:
            if i not in self.dependents and root(i) in families:
                families[root(i)][0].append(i)
        got, raised = F(0), {}
        for adults, kids in families.values():
            if adults:
                continue
            c = next((self.get(k, "caretaker", None) for k in kids if self.get(k, "caretaker", None) in self.p), None)
            if c:
                raised.setdefault(c, []).extend(kids)
            else:  # a parent under 18 without a grown-up
                young = [m for m in kids if self.kids_of(m)]
                if young and self.home.get("good_cause", True):
                    got += self.unit(young, [k for k in kids if k not in young], label="parents under 18 alone")
        grown = [adults for adults, _ in families.values() if adults]
        self.parts = len(grown) + len([c for c in raised if not any(c in adults for adults in grown)])  # sets of people who file apart
        done = set()
        for c, kids in raised.items():
            f = next((r for r, (adults, _) in families.items() if c in adults), None)
            own = families[f] if f is not None else [[], []]
            done.add(f)
            best = self.relative(c, kids, own)
            got += best
        for r, (adults, kids) in families.items():
            if adults and r not in done:
                got += self.family(adults, kids)
        return got

    def relative(self, c, kids, own):
        """A relative who raises children may stay out, or go in if needy (2.7(a)3i, 2.8(a)1, 3.12(e)). With children of their own, they are a parent already."""
        mate = self.spouse(c); adults = list(dict.fromkeys([c, *([mate] if mate else []), *own[0]]))
        out = self.unit([], kids, label="children only") + (self.family(*own) if own[1] else 0)
        paid = [k for k in kids if self.get(k, "ss")]
        if paid and len(paid) < len(kids):  # 2.7(a)1iv
            out = max(out, self.unit([], [k for k in kids if k not in paid], label="children without Social Security") + (self.family(*own) if own[1] else 0))
        if not self.eligible(c) and not (mate and self.eligible(mate)):
            return out
        if sum((self.income(i, True) for i in adults), F(0)) > F(3, 2) * POVERTY(len(adults) + len(kids) + len(own[1])):
            return out
        inn = self.unit(adults, [*kids, *own[1]], label="with a relative")
        return inn if self.how["relative"] == "in" and inn else max(inn, out)


def by_law(home, month, enrolled=False, how=None):
    h = Home(home, month, enrolled, how)
    return round(float(h.total()), 2), h.notes
