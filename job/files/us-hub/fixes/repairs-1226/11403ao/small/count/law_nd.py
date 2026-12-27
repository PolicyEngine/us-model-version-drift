"""North Dakota's cash aid for one home in one month, worked out from the rules, not from the model.

Sources: N.D.A.C. chapter 75-02-01.2 (sections 1, 14, 15, 18, 22, 30, 31, 37, 40, 42 to 45, 51, 53) and TANF Manual 400-19
(45-05, 45-15, 45-25-05, 45-25-20, 45-30, 55-15-30, 55-20-15-02, 55-30-05, 55-30-10, 55-30-20, 105-25, 105-35, 105-40-55, 110-05, 110-10, 110-15, 110-20).

A home is {"people": [person], "care": {"amount", "by": id} (a month's cost of care for paid work), "good_cause": bool}. A person:
  id, age; parents: ids of the parents who live here; caretaker: id of a relative who raises the child when no parent lives here;
  spouse: id; pregnant; unborn_father: id; ssi (gets a payment above $0); incapacitated; student (18, will finish by 19); alien (disqualified);
  wages, other (pension and the like), alimony_in: a month's dollars; gets: [{"amount", "for": id or "away", "state": bool}]
  (state: a child support agency collects it); pays: [{"amount", "ordered": bool}] (child or spousal support); assets.
Convention, as in the description and the model: the time-limited share of wages goes by the calendar month, support that no agency
collects is paid directly to the family, and care costs stay under the care program's rate."""
import os
from fractions import Fraction as F
from math import floor

STANDARD = {  # caretakers -> amounts for 0 to 10 children; Manual 400-19-110-05, from the month named
    (2025, 10): ((0, 366, 536, 697, 866, 1028, 1197, 1361, 1528, 1692, 1859), (523, 739, 962, 1175, 1393, 1612, 1830, 2049, 2267, 2485, 2702),
                 (739, 962, 1175, 1393, 1612, 1830, 2049, 2267, 2485, 2702, 2922)),
    (2015, 10): ((0, 166, 243, 316, 393, 466, 543, 617, 693, 767, 843), (237, 335, 436, 533, 632, 731, 830, 929, 1028, 1127, 1225),
                 (335, 436, 533, 632, 731, 830, 929, 1028, 1127, 1225, 1325))}  # the second one is used for 2020 only
LIMITS = {(2026, 4): (9000, 15000, 500), (1997, 7): (3000, 6000, 25)}  # section 22 and its earlier edition


def money(x):
    return F(str(x or 0))


def standard(month, caretakers, children):
    table = next(v for k, v in STANDARD.items() if k <= month)
    return F(table[min(caretakers, 2)][min(children, 10)])


def expense(wages):
    return min(wages, max(wages * F(27, 100), F(180)))


def counted_wages(wages, month):
    share = F(50, 100) if month[1] <= 6 else F(35, 100) if month[1] <= 9 else F(25, 100)
    return (wages - expense(wages)) * (1 - share)


class Home:
    def __init__(self, home, month):
        self.month, self.home = month, home
        self.p = {q["id"]: q for q in home["people"]}
        self.notes = []

    get = lambda self, i, key, default=0: self.p[i].get(key) or default
    parents = lambda self, i: [x for x in self.get(i, "parents", []) if x in self.p]
    kids_of = lambda self, i: [k for k in self.p if i in self.parents(k)]
    ssi = lambda self, i: bool(self.get(i, "ssi"))
    out = lambda self, i: self.ssi(i) or bool(self.get(i, "alien"))

    def child_age(self, i):
        return (self.p[i]["age"] < 18 and not self.get(i, "spouse")) or (self.p[i]["age"] == 18 and bool(self.get(i, "student")))

    def incapacitated(self, i):  # section 18: a condition, Social Security's finding of disability, or 65
        return bool(self.get(i, "incapacitated")) or self.ssi(i) or self.p[i]["age"] >= 65

    def deprived(self, i):  # sections 14, 15 and 18
        two = self.parents(i)
        return len(two) < 2 or any(self.incapacitated(x) for x in two)

    # ---- income
    def own_income(self, i, wages_out=False):
        q = self.p[i]
        total = F(0) if wages_out else counted_wages(money(q.get("wages")), self.month)
        total += money(q.get("other")) + money(q.get("alimony_in"))
        return total

    def support_for(self, members):
        """Support is the income of the child it is for; for a child elsewhere, of the member who gets it. What an agency collects stays out."""
        total = F(0)
        for i, q in self.p.items():
            for g in q.get("gets") or []:
                owner = i if g["for"] == "away" else g["for"]
                if not g.get("state") and owner in members:
                    total += money(g["amount"])
        return total

    def paid(self, i):
        return sum((money(x["amount"]) for x in self.get(i, "pays", []) if x.get("ordered", True)), F(0))

    LAST = os.environ.get("LASTCHILD", "code")
    WIFE = "manual"  # a parent on SSI in the stepparent's standard: "manual" counts the spouse (a legal duty to support), "code" doesn't (dependents only)

    def deemed(self, adults, others, step=False):
        """What a stepparent, or a minor parent's own parents, must give: income less the work expense, their own needs and support paid."""
        adults = [a for a in adults if not self.ssi(a)]
        if not adults:
            return F(0)
        total = sum((money(self.get(a, "wages")) - expense(money(self.get(a, "wages"))) + money(self.get(a, "other")) + money(self.get(a, "alimony_in")) for a in adults), F(0))
        total += self.support_for(adults)
        total -= standard(self.month, len(adults), len(others)) + sum((self.paid(a) for a in adults), F(0))
        care = self.home.get("care") or {}
        if step and care and care["by"] in adults:  # "child care expenses not paid by any other source" (Manual 105-40-55, for a stepparent only)
            total -= money(care["amount"])
        if step:  # "Health insurance premiums" (Manual 105-40-55 and 55-30-20)
            total -= sum((money(self.get(a, "premiums")) for a in adults), F(0))
        return max(total, F(0))

    # ---- one household's grant
    def grant(self, caretakers, children, deem=F(0), label=""):
        """caretakers and children: everybody whose income counts. SSI recipients drop out with their income; a disqualified alien's income stays."""
        care_in, kid_in = [c for c in caretakers if not self.ssi(c)], [k for k in children if not self.ssi(k)]
        need = standard(self.month, sum(not self.out(c) for c in care_in), sum(not self.out(k) for k in kid_in))
        if need == 0:
            return 0
        income = deem + self.support_for(set(care_in) | set(kid_in))
        for x in care_in + kid_in:  # a pupil's wages stay out (section 45), also those of a pregnant girl or a brother of 17 on their own,
            pupil = self.child_age(x) and self.get(x, "pupil", self.p[x]["age"] >= 5)  # but not a minor parent's, unless a relative raises them (55-15-30)
            income += self.own_income(x, wages_out=pupil and (x in kid_in or not self.kids_of(x)))
        size = max(sum(not self.out(x) for x in care_in + kid_in), 1)
        one, two, more = next(v for k, v in LIMITS.items() if k <= self.month)
        if sum((money(self.get(x, "assets")) for x in care_in + kid_in), F(0)) > (one if size == 1 else two + more * (size - 2)):
            return 0
        if income >= need:
            return 0
        less = sum((self.paid(x) for x in care_in + kid_in), F(0))  # "paid child or spousal support by a TANF household member" (110-20, step 6)
        care = self.home.get("care") or {}
        if care and care["by"] in care_in and money(self.get(care["by"], "wages")) > 0 and any(self.p[k]["age"] < 13 for k in kid_in):
            less += money(care["amount"])
        amount = floor(need - max(income - less, F(0)))
        amount = amount if amount >= 10 else 0
        self.notes.append((label, amount))
        return amount

    # ---- who files together
    def families(self):
        """Groups of children with the grown-ups who answer for them."""
        todo, groups = [k for k in self.p if self.child_age(k)], []

        def root(k, seen=()):
            two = [x for x in self.parents(k) if x not in seen]
            if not two:
                r = self.get(k, "caretaker", None)
                return frozenset([r]) if r in self.p else frozenset()
            minors = [x for x in two if self.child_age(x) and self.p[x]["age"] < 18]
            if len(minors) == len(two):  # a parent under 18: with a parent or relative of their own, a child of that household
                for x in minors:
                    up = root(x, (*seen, *two))
                    if up:
                        return up
            return frozenset(two)

        for k in todo:
            if any(k in self.parents(j) for j in self.p if self.child_age(j)) and not root(k):
                continue  # a minor parent on their own is the caretaker, not a child
            grown = root(k)
            wed = {self.get(x, "spouse", None) for x in grown} - {None}
            groups.append([set(grown) | {x for x in wed if x in self.p}, {k}])
        merged = True
        while merged:
            merged = False
            for a in range(len(groups)):
                for b in range(a + 1, len(groups)):
                    if groups[a][0] & groups[b][0]:
                        groups[a][0] |= groups[b][0]; groups[a][1] |= groups[b][1]; del groups[b]; merged = True
                        break
                if merged:
                    break
        return groups

    def family_grant(self, grown, kids):
        grown, kids = sorted(grown), sorted(kids)
        if not grown:
            return 0  # nobody within the degrees of kinship raises them
        if all(self.p[g]["age"] < 18 for g in grown) and not self.home.get("good_cause", True):
            return 0  # section 31(9) and (10)
        needy = [k for k in kids if self.deprived(k)]
        parents = [g for g in grown if any(g in self.parents(k) for k in kids)]
        # Three generations: the child whose own child is here.
        young_parents = [k for k in kids if any(k in self.parents(j) for j in kids)]
        if not parents:  # a relative who may stay out (110-10), or a brother or sister of 16 or older
            legal = any(self.get(k, "stepparent", None) in grown for k in kids)
            r = [g for g in grown if any(self.get(k, "caretaker", None) == g for k in kids)] or grown
            if any(self.get(g, "spouse", None) in self.p for g in r) and not legal:
                return self.grant([], needy, label="children only, the relative's spouse is at home")  # section 63(1); Manual 400-19-05
            opt_in = self.with_caretakers(r, needy, kids, "relative")
            return opt_in if legal else max(opt_in, self.grant([], needy, label="children only"))
        apart = [k for k in young_parents if not self.deprived(k)]
        if apart:  # both parents of a minor parent live here and are able: a case for the minor parent and child, with the parents' income deemed (45-25-05, note 1)
            total = 0
            for m in apart:
                own = [m] + [j for j in kids if m in self.parents(j) and self.deprived(j)]
                if len(own) > 1:
                    others = [k for k in kids if k not in own and not self.ssi(k)]
                    total += self.grant([], own, deem=self.deemed(self.parents(m), others), label="minor parent in the home of both parents")
            return total
        if not needy:
            return 0
        counted = [k for k in needy if not self.ssi(k)] or needy  # a stepparent is a second caretaker only with a child of their own in the household (45-05)
        eligible = [g for g in grown if any(g in self.parents(k) for k in counted)]
        step = [g for g in grown if g not in eligible and any(self.get(x, "spouse", None) == g for x in eligible)]
        return self.with_caretakers(eligible, needy, kids, "parent", step)

    def with_caretakers(self, eligible, needy, kids, label, step=()):
        able = [g for g in eligible if not self.ssi(g)]
        fed = [k for k in needy if not self.ssi(k)]
        deem = F(0)
        for s in step:
            if self.home.get("six_months"):  # section 60(2): married while on aid, the first six months
                continue
            others = [k for k in kids if k not in fed]  # also the parent's own child on SSI (section 44(5)(a)(2); Manual 105-40-55)
            if self.WIFE == "manual":
                others += [g for g in eligible if self.ssi(g) and self.get(g, "spouse", None) == s]
            deem += self.deemed([s], others, step=True)
        if fed:
            return self.grant(eligible, fed, deem, label=label)
        only = needy if self.LAST == "manual" else kids  # Manual 45-05: "the only dependent child in the household"; section 1(6)(c): the "last child in the home"
        last = len(only) == 1 and self.p[only[0]]["age"] < 18
        if needy and able and (last or any(self.get(g, "pregnant") for g in able)):
            who = eligible if last else [g for g in able if self.get(g, "pregnant")]
            return self.grant(who, [], deem, label="last child on SSI")
        return 0

    def pregnant_alone(self, w):
        """A pregnant woman with no child here (section 30; 45-30)."""
        q = self.p[w]
        if self.ssi(w):
            return 0
        mate = q.get("spouse") if q.get("spouse") in self.p else None
        if q["age"] < 18 and not mate:
            up = self.parents(w)
            if up:
                if self.deprived(w):
                    return 0  # she is a child of her parent's household, and is counted there
                others = [k for k in self.p if k != w and self.child_age(k) and set(self.parents(k)) & set(up)]
                return self.grant([w], [], self.deemed(up, others), label="pregnant minor in the home of both parents")
            if not self.home.get("good_cause", True):
                return 0
        if mate:
            return self.grant([w, mate], [], label="pregnant, with her husband") if self.incapacitated(w) or self.incapacitated(mate) else 0
        return self.grant([w], [], label="pregnant")

    def total(self):
        got = 0
        for grown, kids in self.families():
            got += self.family_grant(grown, kids)
        for w, q in self.p.items():
            if q.get("pregnant") and not self.kids_of(w) and not (self.child_age(w) and q["age"] >= 18 and self.parents(w)):
                if q["age"] >= 18 or not self.get(w, "caretaker", None):
                    got += self.pregnant_alone(w)
        return got


def by_law(home, month):
    h = Home(home, month)
    return h.total(), h.notes


def why_nothing(home):
    """True if no child here is deprived of a parent's support, because both able parents of every child live here (sections 14 and 15)."""
    h = Home(home, (2026, 4))
    kids = sorted({k for _, group in h.families() for k in group})  # without minor parents on their own
    return bool(kids) and not any(h.deprived(k) for k in kids)
