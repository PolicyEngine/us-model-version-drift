"""The rules by hand, from the true family and without the model: 42 CFR 435.603(d) and (f), 435.4, ARM 37.82.701 and HAR 17-1717-10(a)(1)."""
AGE = 19


def magi(c):
    return c["wages"] + c["interest"]


class Law:
    def __init__(self, h, files):
        """files: for each return, whether its filers expect to file."""
        self.h, self.p = h, h["people"]
        self.ret = {x: i for i, t in enumerate(h["returns"]) for x in t["filers"] + t["dependents"]}
        self.dep = {x for t in h["returns"] for x in t["dependents"]}
        self.files = files

    def parents(self, x):
        own = set(self.p[x]["parents"])
        return own | {self.p[q]["spouse"] for q in own if self.p[q]["spouse"] in self.p}

    def children(self, x):
        return {c for c in self.p if x in self.parents(c)}

    def filers(self, x):
        return self.h["returns"][self.ret[x]]["filers"]

    def claimed(self, x):
        return x in self.dep and self.files[self.ret[x]]

    def required(self, x):
        """Must a dependent file a return? 26 U.S.C. 6012(a)(1) and (f)(2), 63(c)(5)."""
        c, year = self.p[x], self.h["year"]
        floor, more, single = {2016: (1_050, 350, 6_300), 2025: (1_350, 450, 15_750), 2026: (1_350, 450, 16_100)}[year]
        deduction = lambda earned, top: min(top, max(floor, earned + more))
        s = c["spouse"]
        if s in self.dep and x in self.dep:
            if year not in range(2018, 2026):
                return True
            both = [c, self.p[s]]
            apart = sum(map(magi, both)) > deduction(sum(q["wages"] for q in both), 2 * single) or any(q["interest"] > floor for q in both)
            return apart and magi(c) > 0
        if s is not None and year not in range(2018, 2026):
            return True  # the spouse files a return of their own
        return c["interest"] > floor or c["wages"] > single or magi(c) > deduction(c["wages"], single)

    def by_f3(self, x):
        p, out = self.p, {x}
        if p[x]["spouse"] in p:
            out.add(p[x]["spouse"])
        out |= {c for c in self.children(x) if p[c]["age"] < AGE}
        if p[x]["age"] < AGE:
            mine = self.parents(x)
            out |= mine | {c for c in p if p[c]["age"] < AGE and self.parents(c) & mine}
        return out

    def by_return(self, x):
        t = self.h["returns"][self.ret[x]]
        out = set(t["filers"]) | set(t["dependents"])
        return out | {self.p[f]["spouse"] for f in t["filers"] if self.p[f]["spouse"] in self.p}

    def household(self, x):
        p = self.p
        if not self.files[self.ret[x]]:
            return self.by_f3(x)
        if x not in self.dep:
            return self.by_return(x)
        mine, claim = self.parents(x), set(self.filers(x))
        if not claim & mine:
            return self.by_f3(x)
        joint = any(mine <= set(t["filers"]) for t in self.h["returns"])
        if p[x]["age"] < AGE and len(mine) > 1 and not joint:
            return self.by_f3(x)
        out = self.by_return(x)
        return out | ({p[x]["spouse"]} if p[x]["spouse"] in p else set())

    def counts(self, m):
        """Does m's income count? 435.603(d)(2)(i): not if m is in a parent's household and need not file."""
        if m not in self.dep or self.required(m):
            return True
        mine = self.parents(m)
        in_parents = bool(mine & set(self.filers(m))) if self.claimed(m) else False
        return not (in_parents or (self.p[m]["age"] < AGE and mine))

    def size(self, x):
        return len(self.household(x))

    def income(self, x):
        # (d)(2)(ii): a dependent under (f)(2)(i), claimed by somebody other than a parent, who need not file, doesn't count for that taxpayer.
        out = {m for m in self.household(x) if self.claimed(m) and x in self.filers(m) and not self.parents(m) & set(self.filers(m)) and not self.required(m)}
        return sum(magi(self.p[m]) for m in self.household(x) - out if self.counts(m))

    def child_covered(self, c):
        """An eligible child under 19: lawful status and income up to 148% of the guideline in Montana, 313% in Hawaii in 2016."""
        base, step = {("MT", 2025): (15_650, 5_500), ("MT", 2026): (15_960, 5_680), ("HI", 2016): (13_670, 4_760)}[(self.h["state"], self.h["year"])]
        limit = {"MT": 1.48, "HI": 3.13}[self.h["state"]]
        return self.p[c]["age"] < AGE and not self.p[c]["undocumented"] and self.income(c) <= limit * (base + step * (self.size(c) - 1))

    def group(self, x):
        """Montana, and Hawaii in 2016: a filer who claims a child under 19 and cares for a covered one at home: their own, their spouse's or one they claim."""
        if x in self.dep:
            return False
        mine = {c for c in self.h["returns"][self.ret[x]]["dependents"] if self.p[c]["age"] < AGE}
        if not mine:
            return False
        return any(self.child_covered(c) for c in mine | self.children(x))
