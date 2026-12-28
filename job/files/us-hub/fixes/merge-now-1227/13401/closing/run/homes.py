"""1,200 made-up Wyoming homes, every third with a member on SSI, and the lawful POWER grant of each month worked out from the state's text and tables,
without the model. Used by one_tree.py (a tree's amounts) and count.py (the comparison)."""
import random

# Table II, one, two, three-four, five-six, seven and more people: (shelter included, shelter supplied)
TABLE = {
    2014: ((362, 597, 635, 673, 712), (213, 381, 438, 495, 551)),
    2015: ((371, 613, 652, 691, 731), (218, 391, 449, 508, 565)),
    2016: ((374, 618, 657, 697, 737), (219, 394, 453, 512, 570)),
    2025: ((512, 847, 902, 959, 1015), (298, 541, 620, 702, 783)),
    2026: ((533, 882, 939, 999, 1057), (310, 563, 646, 731, 815)),
}


def homes(n=1200, seed=1340127):
    r, out = random.Random(seed), []
    for i in range(n):
        couple = r.random() < 0.4
        kids = [r.randint(0, 17) for _ in range(r.choices((0, 1, 2, 3, 4, 6), (4, 42, 30, 14, 7, 3))[0])]
        people = [["parent", r.randint(20, 55)]] + ([["parent", r.randint(20, 55)]] if couple else []) + [["child", a] for a in kids]
        if r.random() < 0.08:
            people.append(["grown", r.randint(19, 24)])
        wages = [0] * len(people)
        for k in range(2 if couple else 1):
            if r.random() < 0.55:
                wages[k] = r.randint(1, 45) * 40
        survivor = r.choice((0, 0, 0, 0, 0, 0, 0, 0, 100, 250))
        first = 2 if couple else 1
        ssi = [0] * len(people)
        if i % 3 == 0:
            way = r.choices(("child", "all children", "parent", "both parents", "everybody"), (40, 25, 22, 6, 7))[0]
            ks = [k for k, p in enumerate(people) if p[0] == "child"]
            if not ks and "child" in way:
                way = "parent"
            pick = {"child": ks and [r.choice(ks)], "all children": ks, "parent": [r.randrange(first)], "both parents": list(range(first)), "everybody": list(range(first)) + ks}[way]
            for k in pick:
                ssi[k] = r.choice((60, 200, 450, 900))
        x = r.random()
        months = 12 if x < 0.35 else r.randint(1, 11) if x < 0.5 else 0  # subsidized months from January on
        out.append(dict(people=people, couple=couple, wages=wages, survivor=survivor, ssi=ssi, months=months))
    return out


def law(h, year):
    """Sections 503, 507, 905(B), 906, 1101 and W.S. 42-2-104(b): the twelve monthly grants."""
    got = []
    children = [k for k, p in enumerate(h["people"]) if p[0] == "child"]
    parents = [k for k, p in enumerate(h["people"]) if p[0] == "parent"]
    for m in range(1, 13):
        start = year if m > 6 else year - 1
        unit = [k for k in parents + children if not h["ssi"][k]]
        if not children or not unit:
            got.append(0)
            continue
        in_unit = [k for k in parents if k in unit]
        supplied = m <= h["months"] or len(unit) < len(parents + children)
        n = len(unit)
        amount = TABLE[start][supplied][0 if n == 1 else 1 if n == 2 else 2 if n < 5 else 3 if n < 7 else 4]
        one = 200 if start < 2015 else 600
        off = one * (2 if len(in_unit) == 2 else 1)
        counted = max(0, sum(h["wages"][k] for k in in_unit) - off) + (h["survivor"] if 0 in in_unit else 0)
        got.append(max(0, amount - counted))
    return got


def situation(hs, year):
    t = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    y = str(year)
    for i, h in enumerate(hs):
        ids = [f"h{i}p{k}" for k in range(len(h["people"]))]
        for k, (role, age) in enumerate(h["people"]):
            t["people"][ids[k]] = {
                "age": {y: age},
                "employment_income_before_lsr": {y: 12 * h["wages"][k]},
                "ssi": {y: 12 * h["ssi"][k]},
                "survivor_benefits": {y: 12 * h["survivor"] if k == 0 else 0},
            }
        joint = [x for x, p in zip(ids, h["people"]) if p[0] != "grown"]
        t["tax_units"][f"t{i}"] = {"members": joint}
        n = 2 if h["couple"] else 1
        t["marital_units"][f"m{i}"] = {"members": ids[:n]}
        for x, p in zip(ids[n:], h["people"][n:]):
            t["marital_units"]["m" + x] = {"members": [x]}
            if p[0] == "grown":
                t["tax_units"]["t" + x] = {"members": [x]}
        for e, z in (("families", "f"), ("households", "h"), ("spm_units", "s")):
            t[e][f"{z}{i}"] = {"members": ids}
        t["households"][f"h{i}"]["state_code"] = {y: "WY"}
        s = t["spm_units"][f"s{i}"]
        s["receives_housing_assistance"] = {y: h["months"] > 0}
        s["wy_power_shelter_qualified"] = {f"{y}-{m:02}": not m <= h["months"] for m in range(1, 13)}
    return t


def P(role, age):
    return [role, age]


EXAMPLES = {
    "one parent, only child on SSI, subsidy": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[0, 0], survivor=0, ssi=[0, 200], months=12),
    "two parents, only child on SSI, subsidy": dict(people=[P("parent", 35), P("parent", 36), P("child", 8)], couple=True, wages=[0, 0, 0], survivor=0, ssi=[0, 0, 200], months=12),
    "one parent, only child on SSI, no subsidy": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[0, 0], survivor=0, ssi=[0, 200], months=0),
    "one parent, child, subsidy in January only": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[0, 0], survivor=0, ssi=[0, 0], months=1),
    "one parent, child, no subsidy": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[0, 0], survivor=0, ssi=[0, 0], months=0),
    "one parent, child, subsidy all year": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[0, 0], survivor=0, ssi=[0, 0], months=12),
    "one parent on SSI, child, subsidy": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[0, 0], survivor=0, ssi=[200, 0], months=12),
    "married, $1,400 a month, child, subsidy in January only": dict(people=[P("parent", 35), P("parent", 36), P("child", 8)], couple=True, wages=[1400, 0, 0], survivor=0, ssi=[0, 0, 0], months=1),
    "one parent, $900 a month, only child on SSI": dict(people=[P("parent", 35), P("child", 8)], couple=False, wages=[900, 0], survivor=0, ssi=[0, 200], months=0),
}
