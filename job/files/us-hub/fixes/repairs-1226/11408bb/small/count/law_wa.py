"""Washington's cash aid (TANF, SFA and, for refugees without children, RCA) for one home in one month, worked out from the state's rules and the department's
manual, not from the model.

WAC 388-404-0005 (age, school), 408-0015 to 0030 (who is in the unit, who may stay out), 412-0005 (whole dollars, $10), 422-0005 and 422-0030 (support is
assigned once aid starts), 424-0001 to 0015 (status), 450-0070 (a child's wages), 450-0085 (losses), 450-0095 to 0130 (whose income counts, the difference between
two payment standards), 450-0162 (amount), 450-0165 and 478-0035 (limit on gross wages), 450-0170 ($500 and half, care costs), 462-0010 (pregnancy), 470-0005 and
0045 ($12,000, not a person on SSI's), 478-0015 (need), 478-0020 (payment), 486-0005 (parents under 18). Manual: dshs.wa.gov/{cash-assistance-programs,
allocation-and-deeming,income-special-types,tanfsfa-minor-parent,child-support}.

A home is {"people": [person], "care": {"amount", "by": id, "for": [ids]}, "good_cause": bool (a parent under 18 alone lives in an approved home),
"vehicles": the countable value of vehicles}. A person:
  id, age; parents: ids of the parents who live here; caretaker: id of a relative who raises the child when no parent lives here; spouse: id;
  turns18: month of 2026 of the birthday of somebody entered as 18; student: "full" or "part" (18 to 20, high school or the like); pupil (False: under 18 out of school);
  pregnant; ssi (a payment above $0; a list of 12 is allowed); alien (undocumented); newcomer (SFA only: five-year bar, temporary protected status); refugee (RCA);
  barred (out of the unit for another reason); incapacitated; unrelated (raises the child in the place of a parent, so never goes in, WAC 388-408-0020(1)(c)); wages, business (net, can be a loss), other (Social Security, pension), alimony_in: a month's dollars;
  hours: of work in a month; gets: [{"amount", "for": id, "to": id}] (child support); paid: ordered support paid to a child elsewhere, paid_for: how many; savings.
Phase: in January the family is a new applicant. In the other months it has aid already: support for a child in the unit then belongs to the state, and care costs no longer count.
READINGS (keyword "how"): ssi_child "rule" (WAC 388-408-0020(2): the needs of a child on SSI count and so does its income) or "manual" (neither does);
ssi_size "unit" (only people on SSI who would be in the unit otherwise count in the household size for income deductions) or "anyone" (every person on SSI in the home, as WAC 388-408-0020(2)(a) can be read);
difference "all" (for an adult who can't be in, the difference between the standards comes off the income of every responsible adult) or "spouses" (only off the income of that adult and a husband or wife, WAC 388-450-0130);
support "law" or "counts" (in every month); owner "child" (support is the income of the child it is for) or "parent" (of the one who gets it); choice "best" (the family takes the best
unit that WAC 388-408-0025 allows) or "all" (everybody who may be in is in); phase None (by the month), "new" or "enrolled"."""
from fractions import Fraction as F
from itertools import combinations
from math import floor

PAY = [0, 450, 570, 706, 833, 959, 1090, 1258, 1392, 1529, 1662]
GROSS = [0, 1400, 1640, 1912, 2166, 2418, 2680, 3016, 3284, 3558, 3824]
NEED = {0: [0, 3816, 6044, 7433, 9579, 11481, 13399, 15335, 17220, 19314, 22379], 1: [0, 3942, 6276, 7678, 9907, 11846, 13822, 15831, 17687, 19947, 23046]}  # from July 2025, from July 2026
CARE = [(40, 50, F("43.75")), (80, 100, F("87.5")), (120, 150, F("131.25")), (10 ** 9, 200, 175)]
SAVINGS = 12000
HOW = dict(limit="unit", ssi_child="rule", ssi_size="unit", support="law", owner="child", choice="best", difference="all", phase=None)
of = lambda table, n: F(table[min(n, 10)])


def money(x):
    return F(str(x or 0))


class Home:
    def __init__(self, home, month, how=None):
        self.month, self.home, self.how, self.notes = month[1], home, {**HOW, **(how or {})}, []
        self.p = {q["id"]: q for q in home["people"]}
        self.new = (self.how["phase"] or ("new" if self.month == 1 else "enrolled")) == "new"
        self.need = lambda n: of(NEED[self.month >= 7], n)

    get = lambda self, i, key, default=0: self.p[i].get(key) or default
    parents = lambda self, i: [x for x in self.get(i, "parents", []) if x in self.p]
    kids_of = lambda self, i: [k for k in self.p if i in self.parents(k)]
    mate = lambda self, i: self.get(i, "spouse", None) if self.get(i, "spouse", None) in self.p else None

    def ssi(self, i):
        v = self.get(i, "ssi")
        return bool(v[self.month - 1]) if isinstance(v, list) else bool(v)

    def minor(self, i):  # the age on the first of the month counts (manual on WAC 388-450-0070)
        q = self.p[i]
        return q["age"] < 18 or q["age"] == 18 and self.month <= (q.get("turns18") or 0)

    pupil = lambda self, i: self.get(i, "student", "") == "full" or self.get(i, "student", "") == "part" and (self.ssi(i) or bool(self.get(i, "incapacitated")))  # (3)(a): school because of a disability
    child = lambda self, i: self.minor(i) or self.p[i]["age"] < 21 and self.pupil(i) and not self.kids_of(i)  # WAC 388-404-0005(1) and (3)
    out = lambda self, i: self.ssi(i) or bool(self.get(i, "alien") or self.get(i, "barred"))
    sibling = lambda self, i, j: i != j and bool(set(self.parents(i)) & set(self.parents(j)))

    # ---- one unit
    def unit(self, adults, kids, mates=(), pregnant=None, deemed=F(0), out=(), refugee=False, head=False, label=""):
        """adults: parents and stepparents, or the relative who goes in; kids: the children the family asks for, those on SSI too; mates: a husband or wife who doesn't go in
        but whose income counts (WAC 388-450-0130); out: kept out although the rules above let them in; head: a parent under 18 without a grown-up, whose wages count."""
        manual = self.how["ssi_child"] == "manual"
        everyone = list(dict.fromkeys([*adults, *kids])); gone = [x for x in everyone if self.out(x) or x in out]; inside = [x for x in everyone if x not in gone]
        if not refugee and not pregnant and not any(k in inside or self.ssi(k) for k in kids):
            return 0  # no child who can get aid; a child on SSI counts as one (manual on WAC 388-408-0025)
        n = len(inside)
        if not n: return 0
        sick = [k for k in kids if self.ssi(k)]; counted = [x for x in gone if not (manual and x in sick)] + list(mates)
        if self.how["ssi_size"] == "anyone": counted += [x for x in self.p if self.ssi(x) and x not in everyone and x not in mates]
        if sum((money(self.get(x, "savings")) for x in [*everyone, *mates] if not self.ssi(x)), F(0)) + (money(self.home.get("vehicles")) if adults else 0) > SAVINGS: return 0
        less = of(PAY, n + len(counted)) - of(PAY, n)
        grown = [*[a for a in adults], *mates]; young = [k for k in kids if not (manual and k in sick)]
        works = lambda x: max(money(self.get(x, "wages")), F(0)) + max(money(self.get(x, "business")), F(0))
        school = lambda k: self.p[k].get("pupil", True) if self.minor(k) else self.pupil(k)
        wages = {**{x: works(x) for x in grown}, **{k: F(0) if school(k) else works(k) for k in young}}  # a pupil's wages don't count, however many hours
        if head: wages.update({x: works(x) for x in adults})
        paid = sum((min(money(self.get(x, "paid")), self.need(1) * max(self.get(x, "paid_for", 1), 1)) for x in grown), F(0))
        family = len(everyone) + (1 + bool(self.mate(pregnant)) if pregnant else sum(bool(self.get(x, "pregnant")) for x in everyone))
        if self.how["limit"] == "wide":  # WAC 388-450-0165(1)(a): brothers and sisters of 18 who can't get aid only because they go to school part time are in the family for this limit, with their wages
            more = [x for x in self.p if x not in everyone and self.p[x]["age"] == 18 and not self.child(x) and self.get(x, "student", "") == "part" and any(self.sibling(x, k) for k in kids)]; family += len(more); extra = sum((works(x) for x in more), F(0))
        else: extra = F(0)
        if sum((w for x, w in wages.items() if x not in mates or pregnant), F(0)) + extra - paid >= of(GROSS, family): return 0
        free = F(500); part = {}
        for x in [*grown, *young]:  # the grown-ups' wages use the $500 first; the rule doesn't say whose do
            use = min(free, wages[x]); free -= use; part[x] = (wages[x] - use) / 2
        ours = sum((part[x] + self.other(x) for x in grown), F(0)); theirs = sum((part[k] + self.other(k) for k in young), F(0)); held = F(0)
        for i, q in self.p.items():
            for g in q.get("gets") or []:
                c, to, a = g["for"], g.get("to", i), money(g["amount"])
                if c in inside and c in kids:
                    if self.new or self.how["support"] == "counts":
                        if self.how["owner"] == "parent" and to in grown: ours += a
                        else: theirs += a
                    else: held += a
                elif c in kids:  # a child of the family who can't be in the unit: nothing is assigned (manual)
                    if c in young: theirs += a
                elif to in grown and (c not in self.p or not self.child(c)): ours += a
        care = self.home.get("care") or {}
        if self.new and care and care["by"] in grown:
            hours = self.get(care["by"], "hours"); mine = [k for k in care["for"] if k in inside]; each = money(care["amount"]) / max(len(care["for"]), 1)
            ours -= min(sum((min(each, F(next(a if self.p[k]["age"] < 2 else b for h, a, b in CARE if hours <= h))) for k in mine), F(0)), works(care["by"]))
        if self.how["difference"] == "spouses":
            barred = [x for x in counted if x not in kids]; tied = {y for x in barred for y in (x, self.mate(x))}; own = sum((part[x] + self.other(x) for x in grown if x in tied), F(0))
            first = of(PAY, n + len(counted)) - of(PAY, n + len(counted) - len(barred)); ours, less = max(own - first, F(0)) + ours - own, less - first
        total = max(ours - less - paid, F(0)) + theirs + deemed; most = of(PAY, n)
        if total >= most: return 0
        amount = floor(most - total); amount = amount if amount >= 10 else 0
        if held > amount and self.month >= 5 and not self.how["phase"] == "new": amount = 0  # the state collects more than the grant: aid stops after the third month (WAC 388-422-0030)
        if amount:
            old = [k for k in kids if (k in inside or k in sick) and not self.get(k, "newcomer") and (self.minor(k) or self.p[k]["age"] < 19)]  # a child of TANF's own age and status, here or on SSI
            tanf = not refugee and bool(old or pregnant and not self.get(pregnant, "newcomer"))
            self.notes.append((label, sorted(map(str, inside)), sorted(map(str, counted)), "RCA" if refugee else "TANF" if tanf else "SFA", amount))
        return amount

    other = lambda self, x: max(money(self.get(x, "other")), F(0)) + money(self.get(x, "alimony_in"))

    # ---- who asks together
    def best(self, choices):
        """choices: functions that work a unit out. The notes of the best one stay."""
        found = []
        for f in choices:
            before = len(self.notes); a = f(); found.append((a, self.notes[before:])); del self.notes[before:]
        a, notes = max(found, key=lambda x: x[0], default=(0, [])); self.notes += notes
        return a

    def total(self):
        kids = [k for k in self.p if self.child(k)]
        young = {x for k in kids for x in self.parents(k) if self.minor(x)}  # parents under 18
        inner = {k for k in kids if any(x in young for x in self.parents(k))}  # their babies
        left, got = [k for k in kids if k not in inner], 0
        groups = []
        for k in left:
            above = set(self.parents(k)); above |= {self.mate(x) for x in above} - {None}
            if not above:
                r = self.get(k, "caretaker", None)
                if r not in self.p:
                    if k in young: groups.append([set(), {k}])
                    continue
                above = {r} | ({self.mate(r)} - {None})
            mine, rest = [above, {k}], []
            for g in groups:
                if g[0] & mine[0]: mine = [mine[0] | g[0], mine[1] | g[1]]
                else: rest.append(g)
            groups = [*rest, mine]
        merged = []  # two parents under 18 with one baby
        for g in groups:
            m = next((h for h in merged if not g[0] and not h[0] and set().union(*[self.kids_of(x) for x in g[1]]) & set().union(*[self.kids_of(x) for x in h[1]])), None)
            if m: m[1] |= g[1]
            else: merged.append(g)
        for above, mine in merged: got += self.family(sorted(above, key=str), sorted(mine, key=str), young)
        for w in self.p:  # pregnant, no child of her own here, not a child of the unit: only she is in (WAC 388-408-0015(2))
            if self.get(w, "pregnant") and not self.minor(w) and not self.child(w) and not self.kids_of(w) and not (self.mate(w) and self.kids_of(self.mate(w))) and not any(self.get(k, "caretaker", None) == w for k in kids):
                got += self.unit([w], [], [self.mate(w)] if self.mate(w) else [], pregnant=w, label="pregnant")
        if not kids and not got:
            for x in [q for q in self.p if self.get(q, "refugee") and not self.minor(q)]:
                m = self.mate(x)
                if m and self.get(m, "refugee") and str(m) < str(x): continue
                got += self.unit([x] + ([m] if m else []), [], refugee=True, out=[m] if m and not self.get(m, "refugee") else [], label="refugee")
        return got

    def family(self, above, mine, young):
        """The children who live with the same grown-ups. Which of them go in is the family's choice only where WAC 388-408-0025 says so."""
        babies = lambda ks: [b for b in self.p if any(x in ks and x in young for x in self.parents(b)) and self.child(b)]
        own = [k for k in mine if self.parents(k)]; raised = [k for k in mine if not self.parents(k)]
        if not above:  # parents under 18 without a grown-up
            bs = babies(mine); fine = self.home.get("good_cause", True)
            return self.unit(mine, bs, out=() if fine else mine, head=True, label="a parent under 18 alone")
        sick, able = [k for k in mine if self.ssi(k)], [k for k in mine if not self.ssi(k)]

        def pick(ks):  # the parents and stepparents who come with these children
            ps = {x for k in ks for x in self.parents(k)}; ps |= {self.mate(x) for x in ps} - {None}
            return sorted(ps, key=str)

        def may_stay_out(k, s):  # WAC 388-408-0025
            if k in raised or not any(j in own for j in s) and not any(j in own for j in sick): return True  # a relative's choice; a parent who asks for nobody of her own
            if any(self.sibling(k, j) for j in sick) or not self.new and self.common(k) and len(own) > 1: return True  # beside a child on SSI; the common child of unmarried parents who have aid
            return not set(self.parents(k)) & set(pick([j for j in [*s, *sick] if j in own]))  # a stepchild comes with the stepparent (manual, Susan and Doug)
        choices = []
        for s in [list(s) for n in range(len(able), -1, -1) for s in combinations(able, n)]:
            if any(not may_stay_out(k, s) for k in able if k not in s) or not s and not any(k in own for k in sick): continue
            bs = babies(s)
            if any(k in own for k in s) or any(k in own for k in sick):
                whole = [k for k in [*s, *sick] if k in own or k in s]; ps = pick([k for k in whole if k in own])
                choices.append(lambda w=whole, b=bs, ps=ps: self.unit(ps, [*w, *b], label="parents"))
            if any(k in raised for k in s) and not any(k in own for k in s):
                r = [k for k in [*s, *sick] if k in raised]
                for x in above:
                    if not self.out(x) and not self.get(x, "unrelated"): choices.append(lambda x=x, r=r, b=bs: self.unit([x], [*r, *b], [m for m in [self.mate(x)] if m], label="with a relative"))
                choices.append(lambda r=r, b=bs: self.unit([], [*r, *b], label="children only"))
        if any(m in mine for m in young):  # the grandparent doesn't ask: only the parent under 18 and the baby, with what the grandparent has above the need standard
            ms = [m for m in mine if m in young and self.parents(m)]
            if ms:
                gp = [x for x in pick(ms) if not self.ssi(x)]; rest = [k for k in mine if k not in ms]
                has = sum((max(max(money(self.get(x, "wages")), F(0)) + max(money(self.get(x, "business")), F(0)) - 90, F(0)) + self.other(x) - min(money(self.get(x, "paid")), self.need(1) * max(self.get(x, "paid_for", 1), 1)) for x in gp), F(0))
                d = max(has - self.need(len(gp) + len([k for k in rest if not self.ssi(k)])), F(0))
                choices.append(lambda: self.unit([], [*ms, *babies(ms)], deemed=d, label="a parent under 18, the grandparent doesn't ask"))
        if self.how["choice"] == "all": choices = choices[:1]  # everybody who may be in is in
        return self.best(choices)

    def common(self, k):
        two = self.parents(k)
        return len(two) == 2 and self.mate(two[0]) != two[1]


def by_law(home, month, how=None):
    h = Home(home, month, how)
    return h.total(), h.notes
