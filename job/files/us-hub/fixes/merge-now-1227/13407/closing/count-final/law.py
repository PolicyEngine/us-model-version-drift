"""Mississippi's cash aid (TANF) for one home in one month, worked out from the state's manual, not from the model.

Source: TANF Policy Manual, Miss. Admin. Code tit. 18, pt. 13 (00000330c.pdf). Pages: 152-155, 192-196 (who is in the case), 204-207 and 228-235
(deprivation), 239 (age), 255 and 481 (ineligible aliens), 262-264 (caretakers, parents under 18), 402-403 and 420-421 (savings), 445 and 469 (tests,
disregards), 456-458 (number of cases, income), 459 (amount), 471-472 (relatives), 473 (minor mothers), 474-478 (stepparents), 482-485 (support), 969-970 (tables).

A home is {"people": [person], "care": {"amount", "by": id, "for": [ids]}, "good_cause": bool}. A person:
  id, age; parents: ids of the parents who live here; caretaker: id of a relative who raises the child when no parent lives here; spouse: id;
  turns18: month of 2026 in which somebody entered as 18 has the birthday; pregnant; ssi (a payment above $0); incapacitated; alien (no eligible status);
  pupil (False: a child of 16 or 17 out of school); wages, other (pension and the like), alimony_in: a month's dollars; hours: of work in a month;
  history (False: no work history for the unemployed-parent rule); gets: [{"amount", "for": id}] (child support, in the hands of the person of the entry or
  of "to"); paid: a month's support paid to somebody outside; savings.
READINGS (keyword "how"): support "direct" (paid to the family, counts) or "agency" (the case is a IV-D case: tested, not budgeted); up "history" (two able
parents qualify if the main earner works under 100 hours and has a work history) or "never"; grown "payee" (support for a child of 18 or older outside
the case is income of a payee in the case) or "child" (it stays out); relative "best" (the family takes the better choice) or "in" (a needy relative goes in)."""
from fractions import Fraction as F
from math import floor

ERA = [(2026, 1)]  # the month that is worked out
NEED = lambda n: (F(339 + 121 * (n - 1)) if ERA[0] >= (2024, 12) else F(218 + 75 * (n - 1))) if n else F(0)  # page 969, and page 887 of the 2019 manual
FIRST = lambda: 200 if ERA[0] >= (2021, 4) else 110
MOST = lambda n: 0 if n == 0 else FIRST() if n == 1 else FIRST() + 36 + 24 * (n - 2)  # page 970, and page 888 of the 2019 manual


def pay(unmet, n):
    """60% of unmet need up to the maximum. From April 2021 to November 2024 the state raised only families at the old maximum (the model's reading; the law is unclear)."""
    got = floor(F(60, 100) * unmet)
    if (2021, 4) <= ERA[0] < (2024, 12) and got >= MOST(n) - 90:
        return MOST(n)
    return min(got, MOST(n))

SAVINGS, FULL_TIME = 2000, 100
HOW = dict(support="direct", up="history", grown="payee", relative="best", care=True)


def money(x):
    return F(str(x or 0))


class Home:
    def __init__(self, home, month, how=None):
        self.month, self.home, self.how, self.notes = month[1], home, {**HOW, **(how or {})}, []
        self.p = {q["id"]: q for q in home["people"]}

    get = lambda self, i, key, default=0: self.p[i].get(key) or default
    parents = lambda self, i: [x for x in self.get(i, "parents", []) if x in self.p]
    kids_of = lambda self, i: [k for k in self.p if i in self.parents(k)]
    alien = lambda self, i: bool(self.get(i, "alien"))

    def ssi(self, i):
        v = self.get(i, "ssi")
        return bool(v[self.month - 1]) if isinstance(v, list) else bool(v)

    def minor(self, i):  # under 18 on at least one day of the month
        q = self.p[i]
        return q["age"] < 18 or q["age"] == 18 and self.month <= (q.get("turns18") or 0)

    child_age = lambda self, i: self.minor(i) and (not self.get(i, "spouse", None) or bool(self.parents(i)))  # page 159: "regardless of marital status" in the home of a parent; otherwise marriage emancipates

    def deprived(self, k):
        two = self.parents(k)
        if len(two) < 2 or any(self.get(x, "incapacitated") or self.ssi(x) and self.p[x]["age"] < 65 for x in two):
            return True
        if self.how["up"] == "never":
            return False
        main = max(two, key=lambda x: money(self.get(x, "wages")))  # the parent who earned more
        young = all(self.p[x]["age"] < 21 for x in two)
        return self.get(main, "hours") < FULL_TIME and (young or self.p[main].get("history", True))

    # ---- income of one person
    def wages(self, x, kids, share=F(1), inside=()):
        q, w = self.p[x], money(self.get(x, "wages"))
        if x in kids and q.get("pupil", True):
            return F(0), F(0)  # the wages of a pupil at least half-time stay out of both tests (page 469); not those of a payee under 18
        less = F(90)
        care = self.home.get("care") or {}
        if self.how["care"] and care and care["by"] == x:
            less += money(care["amount"]) * len([k for k in care["for"] if k in inside]) / max(len(care["for"]), 1)  # only care for a child "included in the assistance budget" (page 469)
        return w * share, max(w * share - less, F(0))

    other = lambda self, x: money(self.get(x, "other")) + money(self.get(x, "alimony_in"))

    def support(self, inside, barred, kids, share):
        """Support is the income of the child it is for. For a child of 18 or older outside the case it is income of a payee who is in the case."""
        total = F(0)
        for i, q in self.p.items():
            for g in q.get("gets") or []:
                child, payee, n = g["for"], g.get("to", i), money(g["amount"])
                if child not in self.p:
                    total += n if payee in inside else n * share if payee in barred else 0
                elif child in inside:
                    total += n
                elif child in barred:
                    total += n * share
                elif not self.ssi(child) and not self.minor(child) and self.how["grown"] == "payee" and payee != child and payee in inside:
                    total += n
        return total

    def deem(self, s, own):
        """What the parent's husband or wife, or the parents of a minor mother, must give (pages 474 to 478)."""
        s = [x for x in s if not self.ssi(x)]
        if not s:
            return F(0)
        own = [k for k in own if not self.ssi(k)]
        need = NEED(len(s) + len(own))
        total = sum((max(money(self.get(x, "wages")) - 90, F(0)) + self.other(x) - money(self.get(x, "paid")) for x in s), F(0))
        theirs = sum((money(g["amount"]) for q in self.p.values() for g in q.get("gets") or [] if g["for"] in own), F(0))
        total += min(theirs, need * len(own) / max(len(s) + len(own), 1)) - need
        return max(total, F(0))

    # ---- one case
    def case(self, adults, kids, deemed=F(0), extra_savings=F(0), label="", replaced=None):
        """adults: parents (or one relative) of the case; kids: its deprived children, those on SSI included. replaced: a relative's income after the trial budget."""
        people = [x for x in dict.fromkeys([*adults, *kids]) if not self.ssi(x)]
        inside, barred = [x for x in people if not self.alien(x)], [x for x in people if self.alien(x)]
        if not inside or not any(not self.alien(k) for k in kids):
            return 0
        n = len(inside); share = F(n, n + len(barred)); need = NEED(n)
        gross = net = deemed
        for x in people:
            part = F(1) if x in inside else share
            if replaced and x in replaced:
                gross += replaced[x]; net += replaced[x]
                continue
            g, w = self.wages(x, kids, part, inside)
            gross += g + self.other(x) * part; net += w + self.other(x) * part
        support = self.support(inside, barred, kids, share)
        if sum((money(self.get(x, "savings")) for x in people), F(0)) + extra_savings > SAVINGS:
            return 0
        if gross + support > floor(need * F(185, 100)) or net + support >= need:
            return 0
        if self.how["support"] == "direct":
            net += support
        amount = pay(need - net, n)
        amount = amount if amount >= 10 else 0
        self.notes.append((label, sorted(map(str, inside)), sorted(map(str, barred)), amount))
        return amount

    # ---- who files together
    def roots(self, k, seen=()):
        """The grown-ups who answer for a child: its parents; for a parent under 18, that parent's own parents or relative; else the relative."""
        two = [x for x in self.parents(k) if x not in seen]
        if not two:
            r = self.get(k, "caretaker", None)
            return {r} if r in self.p else set()
        found = set()
        for x in two:
            if self.child_age(x):
                found |= self.roots(x, (*seen, k)) or {x}
            else:
                found.add(x)
        return found

    def total(self):
        kids = [k for k in self.p if self.child_age(k)]
        payees = {x for k in kids for x in self.roots(k)}
        kids = [k for k in kids if k not in payees]  # a parent under 18 without a grown-up of their own is the payee
        needy = [k for k in kids if self.deprived(k)]; groups = []
        for k in needy:
            mine, rest = [set(self.roots(k)), {k}], []
            if not mine[0]:
                continue
            for g in groups:
                if g[0] & mine[0]:
                    mine[0] |= g[0]; mine[1] |= g[1]
                else:
                    rest.append(g)
            groups = [*rest, mine]
        # A parent of 17 who isn't deprived herself (both of her parents live here and work) and whose child is: a case of the two, with her parents' income deemed
        apart = {m for k in needy for m in self.parents(k) if m in kids and m not in needy}
        cases = []
        for grown, group in groups:
            m = [x for x in apart if any(x in self.parents(k) for k in group)]
            if m:
                above = {x for y in m for x in self.parents(y)}; own = [k for k in group if any(x in self.parents(k) for x in m)]
                others = [k for k in kids if k not in own and k not in m and set(self.parents(k)) & above]
                cases.append(dict(kind="minor parent in the home of both parents", adults=m, kids=own, above=sorted(above, key=str), others=others))
                group = {k for k in group if k not in own}; grown = {g for g in grown if any(g in self.roots(k) for k in group)}
            if group:
                cases.append(dict(kind="case", adults=sorted(grown, key=str), kids=sorted(group, key=str)))
        alone = {}
        for i, c in enumerate(cases):
            alone[i] = self.amount(c, {})
        got = 0
        for i, c in enumerate(cases):
            fed = {x for j, d in enumerate(cases) if j != i and alone[j] > 0 for x in d["adults"]}  # a husband with a case of his own gives nothing
            got += self.amount(c, fed, final=True)
        return got

    def amount(self, c, fed, final=False):
        before = len(self.notes); grown, kids = c["adults"], c["kids"]
        if c["kind"] != "case":
            return self.case(grown, kids, self.deem(c["above"], c["others"]), label=c["kind"])
        if any(self.minor(g) for g in grown) and not any(not self.minor(g) for g in grown) and not self.home.get("good_cause", True):
            return 0  # parents under 18 must live with a parent or relative (pages 152, 194, 195)
        parents = [g for g in grown if any(g in self.parents(k) for k in kids)]
        if not parents:
            best = self.relative(grown[0], kids)
        else:
            # Not named as a parent of a child here: the husband or wife of a parent
            deemed, savings = F(0), F(0)
            for s in {self.get(g, "spouse", None) for g in [*parents, *kids]} - {None}:
                if s in self.p and s not in parents and s not in kids and s not in fed and not self.ssi(s):
                    own = [k for k in self.kids_of(s) if self.minor(k) and k not in kids]
                    deemed += self.deem([s], own); savings += money(self.get(s, "savings")) / 2
            best = self.case(parents, kids, deemed, savings, label="parents")
        if not final:
            del self.notes[before:]
        return best

    def relative(self, r, kids):
        """One relative may go in if needy, or all of them stay out (pages 263, 264, 471 and 472). With more than one grown-up relative the family chooses which."""
        choice = [self.case([], kids, label="children only")]
        for x in dict.fromkeys([r, self.get(r, "spouse", None), *self.home.get("relatives", [])]):
            if x not in self.p or self.ssi(x) or self.alien(x) or self.minor(x) or any(self.minor(k) for k in self.kids_of(x)):
                continue  # somebody with a child of their own here is in that child's case
            mate = self.get(x, "spouse", None); mate = [mate] if mate in self.p and not self.ssi(mate) else []
            net = lambda y: max(money(self.get(y, "wages")) - 90, F(0)) + self.other(y)
            if sum((money(self.get(y, "savings")) for y in [x, *mate]), F(0)) > SAVINGS or sum(map(net, [x, *mate]), F(0)) >= NEED(1 + len(mate)):
                continue
            replaced = {x: max(sum(map(net, [x, *mate]), F(0)) - NEED(1), F(0))} if mate else None
            choice.append(self.case([x], kids, label="with a relative", replaced=replaced))
            if self.how["relative"] == "in":
                return choice[-1]
        return max(choice)


def by_law(home, month, how=None):
    ERA[0] = tuple(month)
    h = Home(home, month, how)
    return h.total(), h.notes
