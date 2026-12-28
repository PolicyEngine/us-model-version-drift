"""The lawful result for a California home, from the regulation's text. Written before any result was seen; knows nothing of the model.

A home: year, county, people {name: age, wages, interest, pregnant, student, parents (true ones at home), absent (true parent elsewhere), spouse}, returns [{filers, dependents}], outside [names whom somebody in another home claims].
42 CFR 435.603(b), (d)(1), (d)(2), (f)(1) to (f)(5); 26 USC 6012; the state's monthly charts (guideline rounded up, percentage, rounded up again).
"""
import math

GUIDE = {2025: (15_650, 5_500), 2026: (15_960, 5_680)}
DEDUCTION = {2025: (15_750, 23_625, 31_500), 2026: (16_100, 24_150, 32_200)}  # single, head of household, joint
FLOOR = {2025: 1_350, 2026: 1_350}  # a dependent's unearned income; earned plus 450
CCHIP = {"SANTA_CLARA_COUNTY_CA", "SAN_MATEO_COUNTY_CA", "SAN_FRANCISCO_COUNTY_CA"}
MEDI = {"adult": 138, "pregnant": 213, "child": 266}


def limit(year, size, percent):
    """The published monthly limit in dollars."""
    first, more = GUIDE[year]
    month = -(-(first + more * (size - 1)) // 12)
    return -(-(month * percent) // 100)


def limit_once(year, size, percent):
    first, more = GUIDE[year]
    return -(-((first + more * (size - 1)) * percent) // 1200)


class Law:
    def __init__(self, home):
        self.h, self.p, self.y = home, home["people"], home["year"]
        self.claimed = {d: r for r in home["returns"] for d in r["dependents"]}
        self.files = {f: r for r in home["returns"] for f in r["filers"]}
        self.house = {n: self.household(n) for n in self.p}
        self.must = {n: self.must_file(n) for n in self.p}

    def young(self, n):  # (f)(3)(iv), with the state's choice of students under 21
        c = self.p[n]
        return c["age"] < 19 or (c["student"] and c["age"] < 21)

    def parents(self, n):  # natural, adopted and step parents at home
        own = [x for x in self.p[n]["parents"]]
        return set(own) | {self.p[x]["spouse"] for x in own if self.p[x]["spouse"]}

    def children(self, n):
        return {m for m in self.p if n in self.parents(m)}

    def spouse(self, n):
        return {self.p[n]["spouse"]} - {None}

    def without_return(self, n):  # (f)(3)
        found = {n} | self.spouse(n) | {c for c in self.children(n) if self.young(c)}
        if self.young(n):
            up = self.parents(n)
            found |= up | {s for q in up for s in self.children(q) if self.young(s)}
        return found

    def household(self, n):
        if n in self.h["outside"]:
            # A parent elsewhere claims the child: (f)(2)(iii). Another relative elsewhere: (f)(2)(i).
            return self.without_return(n)
        if n in self.claimed:
            filers = set(self.claimed[n]["filers"])
            up = self.parents(n)
            if not filers & (up | self.spouse(n)):  # (f)(2)(i)
                return self.without_return(n)
            if self.young(n) and len(up) > 1 and not up <= filers:  # (f)(2)(ii)
                return self.without_return(n)
            return self.of_filer(next(iter(self.claimed[n]["filers"]))) | self.spouse(n)
        if n in self.files:
            return self.of_filer(n)
        return self.without_return(n)

    def of_filer(self, n):  # (f)(1) and (f)(4)
        r = self.files[n]
        return set(r["filers"]) | self.spouse(n) | set(r["dependents"])

    def must_file(self, n):  # 26 USC 6012(a)(1)
        c = self.p[n]
        wages, interest = c["wages"], c["interest"]
        single, head, joint = DEDUCTION[self.y]
        if n in self.claimed or n in self.h["outside"]:
            return wages > single or interest > FLOOR[self.y] or wages + interest > max(FLOOR[self.y], min(wages + 450, single))
        if n not in self.files:
            return wages + interest >= single
        r = self.files[n]
        if len(r["filers"]) == 2:
            return sum(self.p[f]["wages"] + self.p[f]["interest"] for f in r["filers"]) >= joint
        if c["spouse"]:
            return wages + interest >= 5
        kids = [d for d in r["dependents"] if n in self.parents(d) or self.p[d]["age"] < 19]
        return wages + interest >= (head if kids else single)

    def counted(self, n):
        """Who in the household of n brings income, (d)(2)."""
        out = []
        taxpayer = n in self.files
        for m in self.house[n]:
            if not self.must[m]:
                # (d)(2)(i): in a parent's household, also that of a parent elsewhere who claims the child
                if m in self.h["outside"] or any(m in self.house[q] for q in self.parents(m)):
                    continue
                if taxpayer and m in self.files[n]["dependents"]:  # (d)(2)(ii)
                    continue
            out.append(m)
        return out

    def income(self, n):
        return round(sum(self.p[m]["wages"] + self.p[m]["interest"] for m in self.counted(n)), 2)

    def size(self, n):  # (b): each pregnant member counts with the children she expects
        return len(self.house[n]) + sum(self.p[m]["pregnant"] for m in self.house[n])

    def result(self, n):
        c, y, size = self.p[n], self.y, self.size(n)
        month = lambda pct: 12 * limit(y, size, pct)
        cents = self.income(n)
        group = "child" if c["age"] < 19 else "adult"
        medi = c["age"] < 65 and (cents <= month(MEDI[group]) or (c["pregnant"] and cents <= month(MEDI["pregnant"])))
        if medi:
            return "Medi-Cal"
        if c["pregnant"] and cents <= month(322):
            return "Access Program"
        if c["age"] < 19 and self.h["county"] in CCHIP and cents <= month(322):
            return "County program"
        return "none"
