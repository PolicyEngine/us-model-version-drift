"""Made-up Michigan homes with a child in care: who the people are is drawn first, what somebody enters about them afterwards. Uses no model."""
import random

RATE = {"infant": 1394.25, "pre": 984.75, "school": 955.50}
WAGE = [0, 0, 6000, 9600, 12000, 14400, 18000, 21600, 24000, 27000, 30000, 33600, 36000, 40000, 42000, 45000, 48000, 54000, 60000, 72000]


def person(name, age, wage=0, parents=(), spouse=None, care=False, tu=None, role="DEPENDENT", hours=None):
    return dict(name=name, age=age, wage=wage, parents=list(parents), spouse=spouse, care=care, tu=tu, role=role, hours=40 if hours is None and age >= 18 else hours or 0, ids=[], own=0)


def finish(people, kind, entries, rnd=None, own="none", year=2026):
    """entries: all, children, partial, one, none. 'children' = only the children's ids; 'one' = everybody names only the mother-side parent; 'partial' = each id with a chance of one half."""
    names = [p["name"] for p in people]
    for p in people:
        at_home = [q for q in p["parents"] if q in names]
        if entries == "all":
            p["ids"] = at_home
        elif entries == "children":
            p["ids"] = at_home if p["age"] < 18 else []
        elif entries == "one":
            p["ids"] = at_home[:1]
        elif entries == "partial":
            p["ids"] = [q for q in at_home if rnd.random() < 0.5]
        else:
            p["ids"] = []
        count = sum(p["name"] in q["parents"] and q["age"] < 18 for q in people)
        p["own"] = count if own == "all" else 0
    return dict(kind=kind, entries=entries, own=own, people=people, year=year)


def drawn(rnd):
    """One ordinary home: a mother with a child in care, and by chance a husband or partner, her parents, her brothers and sisters, grown children, another adult."""
    w = lambda: rnd.choice(WAGE)  # noqa: E731
    people = []
    mother_age = rnd.choice([18, 19, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42, 44])
    couple = rnd.choices(["none", "married", "father", "boyfriend"], [48, 27, 17, 8])[0]
    partner = {"none": None, "married": "partner", "father": "partner", "boyfriend": "partner"}[couple]
    is_father = couple == "father" or couple == "married" and rnd.random() < 0.85
    mother = person("mother", mother_age, w(), spouse=partner if couple == "married" else None, tu="m", role="HEAD")
    people.append(mother)
    if partner:
        people.append(person("partner", max(18, mother_age + rnd.randint(-2, 6)), w(), spouse="mother" if couple == "married" else None, tu="m" if couple == "married" else "f", role="SPOUSE" if couple == "married" else "HEAD"))
    kids = rnd.choices([1, 2, 3, 4], [40, 38, 17, 5])[0]
    oldest = min(17, mother_age - 16)
    ages = sorted((rnd.randint(0, max(0, oldest)) for _ in range(kids)))
    if ages[0] > 12:
        ages[0] = rnd.randint(1, 8)
    parents = ["mother"] + (["partner"] if is_father else [])
    for i, a in enumerate(sorted(ages)):
        care = a <= 12 and (i == 0 or a <= 5 or rnd.random() < 0.35)
        people.append(person(f"kid{i}", a, 0, parents if i == 0 or rnd.random() < 0.8 else ["mother"], care=care, tu="m"))
    if mother_age >= 34 and rnd.random() < 0.40:
        for i in range(rnd.choices([1, 2], [80, 20])[0]):
            a = rnd.randint(18, min(24, mother_age - 16))
            dep = a == 18 or rnd.random() < 0.5
            people.append(person(f"grown{i}", a, w() if rnd.random() < 0.6 else 0, ["mother"], tu="m" if dep else f"g{i}", role="DEPENDENT" if dep else "HEAD", hours=20))
    grand = rnd.choices(["none", "grandmother", "grandfather", "both", "apart"], [45, 27, 5, 20, 3])[0]
    elders = {"none": [], "grandmother": ["grandmother"], "grandfather": ["grandfather"]}.get(grand, ["grandmother", "grandfather"])
    for i, e in enumerate(elders):
        a = min(64, max(mother_age + 17, 36) + rnd.randint(0, 12))
        joint = grand == "both"
        people.append(person(e, a, w(), spouse=([x for x in elders if x != e][0] if joint else None), tu="e" if joint or i == 0 else "e2", role="SPOUSE" if joint and i else "HEAD", hours=20 if rnd.random() < 0.5 else 40))
        mother["parents"].append(e)
    if elders:
        if rnd.random() < 0.30:
            a = rnd.randint(18, max(19, mother_age + 5))
            dep = a == 18 or a < 24 and rnd.random() < 0.4
            wife = a >= 22 and rnd.random() < 0.15
            people.append(person("brother", a, w(), list(elders), spouse="brotherswife" if wife else None, tu="e" if dep else "b", role="DEPENDENT" if dep else "HEAD"))
            if wife:
                people.append(person("brotherswife", a, w(), spouse="brother", tu="b" if not dep else "bw", role="SPOUSE" if not dep else "HEAD"))
            if a >= 22 and rnd.random() < 0.15:
                people.append(person("niece", rnd.randint(1, a - 18) if a > 19 else 1, 0, ["brother"], tu="b" if not dep else "e"))
        if rnd.random() < 0.12:
            people.append(person("minoraunt", rnd.randint(8, 17), 0, list(elders), tu="e"))
    if rnd.random() < 0.05:
        people.append(person("lodger", rnd.randint(20, 60), w(), tu="l", role="HEAD"))
    if rnd.random() < 0.05 and mother_age <= 23 and elders and couple == "none":  # the grandparents claim the young mother and her children
        for p in people:
            if p["tu"] == "m":
                p["tu"], p["role"] = "e", "DEPENDENT"
    entries = rnd.choices(["none", "children", "all", "one", "partial"], [34, 12, 30, 8, 16])[0]
    own = rnd.choices(["none", "all"], [80, 20])[0]
    return finish(people, "drawn", entries, rnd, own)


def blended(rnd):
    """The mother's partner is the father of a brother or sister who isn't in care, not of the children in care; a grandparent lives with them."""
    while True:
        h = drawn(rnd)
        people = h["people"]
        by = {p["name"]: p for p in people}
        kids = [p for p in people if p["name"].startswith("kid")]
        if "partner" in by and by["partner"]["spouse"] is None and {"grandmother", "grandfather"} & set(by) and any(not k["care"] for k in kids):
            for k in kids:
                k["parents"] = ["mother"] if k["care"] else ["mother", "partner"]
            return finish(people, "drawn", h["entries"], rnd, h["own"])


def draw(count, seed=13583):
    rnd = random.Random(seed)
    return [drawn(rnd) for _ in range(count)]


def wide(rnd):
    """Less common shapes: the husband's own mother, brothers and sisters with a wife or a child of their own, two families with a child in care, four generations."""
    w = lambda: rnd.choice(WAGE)
    ma = rnd.choice([20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 44])
    couple = rnd.choices(["none", "married", "father", "boyfriend"], [35, 40, 17, 8])[0]
    has = couple != "none"
    isf = couple == "father" or couple == "married" and rnd.random() < .6
    ppl = [person("mother", ma, w(), spouse="partner" if couple == "married" else None, tu="m", role="HEAD")]
    if has: ppl.append(person("partner", ma + rnd.randint(-2, 6) if ma > 20 else 20, w(), spouse="mother" if couple == "married" else None, tu="m" if couple == "married" else "f", role="SPOUSE" if couple == "married" else "HEAD"))
    for i in range(rnd.choices([1, 2, 3], [50, 35, 15])[0]):
        a = rnd.randint(0, max(0, min(17, ma - 17)))
        par = rnd.choices([["mother"] + ["partner"] * isf, ["mother"], ["partner"] if couple == "married" else ["mother"]], [70, 20, 10])[0]
        ppl.append(person(f"kid{i}", a, 0, par, care=a <= 12 and rnd.random() < .6, tu="m"))
    if ma >= 36 and rnd.random() < .4:
        par = rnd.choice([["mother"], ["partner"], ["mother", "partner"]]) if has else ["mother"]
        wed = rnd.random() < .25
        ppl.append(person("grown0", rnd.choice([18, 18, 19, 20]), w() if rnd.random() < .6 else 0, par, spouse="grown0wife" if wed else None, tu="g" if wed or rnd.random() < .4 else "m", role="HEAD", hours=20))
        if ppl[-1]["tu"] == "m": ppl[-1]["role"] = "DEPENDENT"
        if wed: ppl.append(person("grown0wife", 20, w(), spouse="grown0", tu="g", role="SPOUSE"))
        if rnd.random() < .25: ppl.append(person("grandkid", rnd.choice([0, 1]), 0, ["grown0"] + (["grown0wife"] if wed and rnd.random() < .7 else []), care=rnd.random() < .6, tu=[p for p in ppl if p["name"] == "grown0"][0]["tu"]))
    def side(who, tag):
        me = [p for p in ppl if p["name"] == who][0]
        both = rnd.random() < .35; joint = both and rnd.random() < .8
        ga = min(66, max(ma + 18, 38) + rnd.randint(0, 8)); G, F = tag + "gm", tag + "gf"
        ppl.append(person(G, ga, w(), spouse=F if joint else None, tu=tag + "e", role="HEAD", hours=20)); me["parents"].append(G)
        step = both and rnd.random() < .3
        if both:
            ppl.append(person(F, ga + 1, w(), spouse=G if joint else None, tu=tag + "e" if joint else tag + "e2", role="SPOUSE" if joint else "HEAD"))
            if not step: me["parents"].append(F)
        eld = [G] + ([F] if both else [])
        if rnd.random() < .45:
            b = tag + "sib"; a = rnd.randint(18, ma + 4); wed = rnd.random() < .3
            ppl.append(person(b, a, w(), eld if not step else [G], spouse=b + "wife" if wed else None, tu=b, role="HEAD"))
            if wed: ppl.append(person(b + "wife", a, w(), spouse=b, tu=b, role="SPOUSE"))
            if a >= 20 and rnd.random() < .45: ppl.append(person(b + "kid", rnd.randint(0, min(14, a - 18)), 0, [b] if not wed else rnd.choice([[b], [b, b + "wife"], [b + "wife"]]), care=rnd.random() < .5, tu=b))
            if ppl[-1]["name"] == b + "kid" and ppl[-1]["age"] > 12: ppl[-1]["care"] = False
        if rnd.random() < .2:
            a = rnd.randint(3, 17); ppl.append(person(tag + "minor", a, 0, eld if not step else [G], care=a <= 12 and rnd.random() < .5, tu=tag + "e"))
        if rnd.random() < .08:
            ppl.append(person(tag + "greatgm", min(90, ga + 20), w(), tu=tag + "gg", role="HEAD", hours=20)); [p for p in ppl if p["name"] == G][0]["parents"].append(tag + "greatgm")
    r = rnd.random()
    if r < .45 or not has: 
        if rnd.random() < .7: side("mother", "m")
    elif r < .85: side("partner", "p")
    else: side("mother", "m"); side("partner", "p")
    if rnd.random() < .04: ppl.append(person("lodger", rnd.randint(20, 60), w(), tu="l", role="HEAD"))
    if not any(p["care"] for p in ppl):
        k = [p for p in ppl if p["name"].startswith("kid")]; k[0]["care"] = True; k[0]["age"] = min(k[0]["age"], 9)
    return finish(ppl, "drawn", rnd.choices(["none", "children", "all", "one", "partial"], [15, 10, 45, 10, 20])[0], rnd, rnd.choices(["none", "all"], [80, 20])[0])
