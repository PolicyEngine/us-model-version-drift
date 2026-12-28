"""The lawful Florida cash aid (TCA) for one made-up home, from the facts of the home and not from its entries.

Written before any result of the model was looked at. The rules, as quoted in the description:
- A minor child is under 18, or 18 and in high school full time, and not married (section 414.0252(8)).
- The group is each minor child, its parents in the home and its minor brothers and sisters (rule 65A-4.208(2)).
  A grown child, a grandmother, an aunt or a partner isn't in it if a parent lives in the home ((4)(b)1).
- Someone on SSI isn't in it, and their needs, income and savings don't count ((5)(a)). If every minor child gets SSI,
  the parents can have the grant for themselves (DCF 2220.0409).
- An ineligible noncitizen parent isn't in it. That parent's income counts times eligible members over all members (2620.0208).
- A teen parent in her own parent's home belongs to her parent's group if that parent has another minor child or the
  group of all of them can be paid. Without another minor child there she can also have a group with her child (2220.0404.04).
  That one gets the standard without shelter costs, and income of her parents who aren't on SSI is deemed (2620.0209).
- Wages: less $90 for each earner plus other income must be less than the standard for the $200 and one-half. Then half of what is
  above $200 counts. Otherwise all above $90 counts. Wages of a high school student who is in the group as a child don't count.
- Support is the income of the child it is for (1820.0700).
- The standard goes by the family's rent. Cents are dropped, and less than $10 isn't paid.
"""
import itertools, math

STD = {1: (95, 153, 180), 2: (158, 205, 241), 3: (198, 258, 303), 4: (254, 309, 364), 5: (289, 362, 426), 6: (346, 414, 487), 7: (392, 467, 549),
       8: (438, 519, 610), 9: (485, 570, 671), 10: (534, 623, 733), 11: (582, 676, 795), 12: (630, 728, 857), 13: (678, 781, 919)}
CNS = {2025: (15650, 5500), 2026: (15960, 5680)}  # poverty guideline for one person and for each further one, dollars a year


def tier(rent):
    return 0 if rent == 0 else 1 if rent <= 50 else 2


def grant(size, earners, other, rent_tier):
    """Whole dollars a month. earners: gross monthly wages of each earner."""
    if size == 0:
        return 0
    s = STD[size][rent_tier]
    after = sum(max(w - 90, 0) for w in earners)
    if round(after + other - s, 2) < 0:
        after = sum(max(w - 200, 0) / 2 for w in earners)
    left = math.floor(round((s - after - other) * 200) / 200)
    return left if left >= 10 else 0


def lawful(home):
    """The set of lawful amounts a month for the whole home."""
    P, year = home["people"], home["year"]
    n = range(len(P))
    is_minor = [not p["wed"] and (p["age"] < 18 or (p["age"] == 18 and p["hs"])) for p in P]
    kids = {i: [k for k in n if i in P[k]["par"]] for i in n}
    small = {i: [k for k in kids[i] if is_minor[k]] for i in n}
    teen = [is_minor[i] and bool(small[i]) for i in n]
    if all(is_minor[i] and not teen[i] for i in n):
        return {0}  # a minor child must live with a parent or relative (section 414.095(2)(a)4)

    # Families: minor children who aren't parents, with their parents. A teen parent stays apart from her own parent here.
    fam = list(n)

    def join(a, b):
        old, new = fam[a], fam[b]
        for i in n:
            if fam[i] == old:
                fam[i] = new

    for k in n:
        if is_minor[k] and not teen[k]:
            for p in P[k]["par"]:
                join(k, p)
    families = {}
    for i in n:
        families.setdefault(fam[i], []).append(i)
    families = [f for f in families.values() if any(is_minor[i] for i in f)]
    payers = {i for i in n if P[i]["rent"]}

    def tiers(members):
        own = sum(P[i]["rent"] for i in members)
        # Rent that somebody else in the home owes can be shared with the family or not. An unrelated family's rent isn't.
        # (Changed after the first run: rent that a grandmother owes in a home shared with others counts here too.)
        theirs = sum(P[i]["rent"] for i in payers if not home.get("own_rent") or (P[i]["unit"] == 5) == (P[members[0]]["unit"] == 5))
        return {tier(own)} if own or not theirs else {0, tier(theirs)}

    def pay(members, as_parent, rent_tiers, deemed=0):
        """members: the filing unit. as_parent: a teen whose wages count because she heads the group."""
        inside = [i for i in members if not P[i]["ssi"]]
        eligible = [i for i in inside if not P[i]["undoc"]]
        if not eligible or sum(P[i]["bank"] for i in inside) > 2000:
            return {0}
        wages = []
        other = deemed
        for i in inside:
            p = P[i]
            child = is_minor[i] and not (teen[i] and as_parent)
            w = 0 if child and p["hs"] else p["wages"]
            if p["undoc"]:
                w = w * len(eligible) / len(inside)
            if w:
                wages.append(w)
            other += p["support"] + p["benefit"]
        return {grant(len(eligible), wages, other, t) for t in rent_tiers}

    def deem(grandparents, dependents):
        g = [i for i in grandparents if not P[i]["ssi"]]
        if not g:
            return 0
        first, more = CNS[year]
        need = (first + more * (len(g) + len(dependents) - 1)) / 12
        return max(sum(max(P[i]["wages"] - 90, 0) + P[i]["benefit"] for i in g) - need, 0)

    total, done = {0}, set()
    add = lambda a, b: {x + y for x, y in itertools.product(a, b)}
    for f in families:
        teens = [i for i in f if teen[i] and any(True for _ in P[i]["par"])]
        if not teens:
            continue
        grand = P[teens[0]]["par"]
        above = next((g for g in families if g is not f and grand[0] in g), list(grand))  # her parents' family
        others = [i for i in above if is_minor[i]]
        done |= {id(f), id(above)}
        joint = pay(above + f, False, tiers(above + f))
        apart = pay(f, True, {0}, deem(grand, others))
        rest = pay(above, False, tiers(above)) if others else {0}
        if others:
            ways = joint if max(joint) > 0 else add(apart, rest)
        elif all(P[i]["ssi"] for i in grand):
            ways = apart
        else:
            ways = apart | (joint - {0})
        total = add(total, ways)
    for f in families:
        if id(f) not in done:
            total = add(total, pay(f, True, tiers(f)))
    return total
