"""More invented Arkansas families, for what the first 6,000 (../../../11393u/small/fuzz) don't hold: wages that change during the year,
second parents who report no child, savings and wages near SNAP's limits, and support that is for one child only.
The rules come from gen.py there. Two things differ: SNAP counts the TEA grant of the month itself (7 CFR 273.10(c)(2)(i)), and support on a
parent on SSI is for the children in `support_for`. Writes families2.json and fuzz2.yaml, and law6000.json (the first families' amounts with the month's own grant)."""
import copy, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OLD = os.path.join(HERE, "../../../11393u/small/fuzz")
sys.path.insert(0, OLD); sys.dont_write_bytecode = True
import gen
from gen import C, PAY, LIMIT, TRIGGER, cents, dollars, person, base, ids_for, count_own
R = gen.R

def at(f, m):
    """The family with the wages of one month."""
    g = copy.deepcopy(f)
    for p in g["people"]:
        if p.get("months"): p["wages"] = p["months"][m - 1]
    return g

def tea(f, year, m):
    g = at(f, m); P = g["people"]
    src = [j for j, p in enumerate(P) if p["ssi"] and p["age"] >= 18 and p["support"] and "support_for" in p]
    if not src: return gen.tea(g, year, m)
    # The support counts for the children it is for. Put it on them: a child's own support counts when the child is in the case, and a child on SSI has none.
    for j in src:
        whose = P[j]["support_for"]
        for i in whose: P[i]["support"] = P[i]["support"] + P[j]["support"] / len(whose)
        P[j]["support"] = 0
    return gen.tea(g, year, m)

def law(f, year, months=(1, 7)):
    out = {}
    for m in months:
        grant = tea(f, year, m); same = {k: grant for k in range(1, 13)}
        out[f"tea{m}"] = grant[0]; out[f"snap{m}"] = gen.snap(at(f, m), year, m, same)
        out[f"unit{m}"] = sorted(grant[1])
    return out

SAVINGS = [0, 0, 0, 0, 1000, 2500, 2700, 2749, 2800, 2900, 3000, 3000.01, 3500, 17000]
def near(n):  # wages: small ones, TEA's limits, and SNAP's gross limit for n people in 2024 less up to $220
    limit = {2: 2137, 3: 2694, 4: 3250, 5: 3807, 6: 4364}[min(max(n, 2), 6)]
    return R.choice([0, 0, 0, 400, 641.25, 641.26, 900, 1026, 1500, 2000] + [limit - R.randint(0, 220) for _ in range(4)] + [limit + 40])

def touch(f, who):
    """New savings and wages for one adult and small savings for the mother."""
    P = f["people"]; P[who]["assets"] = R.choice(SAVINGS)
    if not P[who]["ssi"]: P[who]["wages"] = near(len(P))
    return f

def second_parent():
    f = gen.two_parents() if R.random() < .75 else gen.older_father(); f["taxes"] = [[0] + list(range(2, len(f["people"]))), [1]]; P = f["people"]
    P[0]["assets"] = R.choice([0, 0, 0, 100, 1000]); touch(f, 1); f["kind"] = "second parent, " + ("12 or more years older" if P[1]["age"] - P[0]["age"] >= 12 else "1-11 years older" if P[1]["age"] > P[0]["age"] else "same age or younger")
    if any(not (q["id1"] and q["id2"]) for q in P[2:]):
        if R.random() < .3: P[1]["own"] = 0; f["kind"] += ", reports no child"
    else: f["kind"] = "second parent, both ids"
    if R.random() < .2:  # a grown child of the mother's who is shown by an id
        a = P[0]["age"]
        if a >= 36: P.append(person(R.randint(18, a - 16), parents=[0], id1=1, id2=91, wages=R.choice([0, 0, 1000]), assets=R.choice([0, 0, 1000]))); f["taxes"].append([len(P) - 1]); f["marital"].append([len(P) - 1]); f["kind"] += ", grown half-sibling"; P[0]["own"] += P[0]["own"] > 0
    return f

def relative(make, who):
    def one():
        f = make(); return touch(f, who)
    return one

def stepgrand():
    m = R.randint(24, 40); g = m + R.randint(1, 20); k = R.randint(0, max(0, min(17, m - 17)))
    P = [person(g, own=1), person(m), person(k, parents=[1])]; f = base("stepparent of the mother, " + ("under 12" if g - m < 12 else "12 or more") + " years older", P, [[0], [1, 2]])
    ids_for(f, 2, R.choice(["first", "both"]), 93); P[1]["own"] = R.choice([0, 1])
    how = R.choice(["none", "none", "none", "names", "both elsewhere"])
    if how == "names": P[1]["id1"] = 1; f["kind"] += ", named by an id"
    return touch(f, 0)

def support():
    while True:
        f = gen.ssi_parent() if R.random() < .7 else gen.ssi_with_other_parent(); P = f["people"]
        kids = [i for i, q in enumerate(P) if q["age"] < 18 and 0 in q["parents"]]
        if len(kids) > 1 and any(P[i]["ssi"] for i in kids) and not all(P[i]["ssi"] for i in kids): break
    for i in kids: P[i]["support"] = 0
    P[0]["support"] = R.choice([1200, 3600, 4800, 5352, 5376, 7200, 9600, 12312, 12336, 15000]); inn = [i for i in kids if not P[i]["ssi"]]; out = [i for i in kids if P[i]["ssi"]]
    who = R.choice(["all the children", "the children in the unit", "the children on SSI"]); P[0]["support_for"] = {"all the children": kids, "the children in the unit": inn, "the children on SSI": out}[who]
    f["kind"] = "parent on SSI with support for " + who
    if R.random() < .25:  # entered on each child
        for i in P[0]["support_for"]: P[i]["support"] = P[0]["support"] / len(P[0]["support_for"])
        P[0]["support"] = 0; f["kind"] += ", entered on each child"
    return f

def months():
    f = R.choice([gen.single, gen.single, gen.two_parents, gen.married, gen.grown_sibling, gen.grown_sibling, second_parent, gen.partner])(); P = f["people"]
    for p in P: p["support"] = 0
    adults = [i for i, p in enumerate(P) if p["age"] >= 18 and not p["ssi"]]; who = 0 if R.random() < .6 else R.choice(adults)
    if P[0]["ssi"]: who = adults[0]
    a, b = near(len(P)), near(len(P)); change = R.randint(2, 11)
    for i, p in enumerate(P): p["months"] = [p["wages"]] * 12
    P[who]["months"] = [a] * change + [b] * (12 - change)
    if R.random() < .5: P[who]["assets"] = R.choice([0, 0, 0, 2900])
    f["kind"] = "wages by month: " + f["kind"].split(",")[0]; return f

KINDS = [(second_parent, 17), (stepgrand, 4), (relative(gen.aunt, 2), 7), (relative(gen.partner, 2), 6), (relative(gen.grandparent, 0), 9), (support, 8)]

if __name__ == "__main__":
    _entries = gen.entries
    def entries(p, name, pid, year, by_month, _e=_entries):
        out = _e({**p, "wages": 0 if by_month else p["wages"]}, name, pid, year)
        if by_month:
            w = p["months"]; m = "{" + ", ".join(f"{year}-{k + 1:02d}: {w[k]}" for k in range(12)) + "}"
            out = out[:-1] + f", employment_income_before_lsr: {round(sum(w), 2)}, tanf_gross_earned_income: {m}, snap_earned_income_person: {m}" + "}"
        return out
    R.seed(13213); fams = []
    pool = [k for k, w in KINDS for _ in range(w)]
    for number, by_month, year in ((2500, False, 2024), (500, False, 2022), (1000, True, 2024)):
        for _ in range(number):
            f = (months if by_month else R.choice(pool))(); f["year"] = year; f["by_month"] = by_month
            if year == 2022:
                for p in f["people"]: p["cofa"] = False
            n = len(f["people"]); assert sorted(i for t in f["taxes"] for i in t) == list(range(n)) == sorted(i for t in f["marital"] for i in t), f
            f["law"] = law(f, year); fams.append(f)
    def special(kind, people, taxes, marital=None, **lawful):
        f = base("special: " + kind, people, taxes, marital); f["year"] = 2024; f["by_month"] = any("months" in p for p in people)
        for p in people: f["by_month"] and p.setdefault("months", [p["wages"]] * 12)
        f["law"] = {**law(f, 2024), **lawful}; return f
    child = lambda age=7, **k: person(age, **{**dict(id1=1, parents=[0]), **k})
    T3 = [[0, 1], [2]]; steps = [2560] * 6 + [0] * 6
    fams += [
        special("father 40, mother 36, savings 2900, reports", [person(36), child(parents=[0, 2]), person(40, own=1, assets=2900)], T3),
        special("father 40, mother 36, savings 2900, reports nothing", [person(36), child(parents=[0, 2]), person(40, assets=2900)], T3),
        special("father 45, mother 30, savings 2900, reports", [person(30), child(parents=[0, 2]), person(45, own=1, assets=2900)], T3),
        special("father 40, mother 36, wages 2600, reports nothing", [person(36), child(parents=[0, 2]), person(40, wages=2600)], T3),
        special("father 40, mother 36, wages 2600, reports", [person(36), child(parents=[0, 2]), person(40, own=1, wages=2600)], T3),
        special("uncle 40, savings 2900", [person(36), child(), person(40, assets=2900)], T3),
        special("uncle 40, savings 17000", [person(36), child(), person(40, assets=17000)], T3),
        special("stepgrandmother 45, mother 34, wages 2000", [person(34), child(9), person(45, own=1, wages=2000)], T3),
        special("stepgrandmother 34, mother 34, wages 2000", [person(34), child(9), person(34, own=1, wages=2000)], T3),
        special("father 2900 and uncle 2000, neither reports", [person(36), child(parents=[0, 2]), person(40, assets=2900), person(38, assets=2000)], T3 + [[3]]),
        special("father 2900 and a grown half-sister shown by ids", [person(44), child(parents=[0, 2]), person(45, assets=2900), person(22, id1=1, id2=91, parents=[0])], T3 + [[3]]),
        special("couple 36 and 17 in one marital unit", [person(36), person(17)], [[0, 1]], [[0, 1]], tea1=0, tea7=0, snap1=535, snap7=535),
        special("parent 36 and child 17 in one marital unit", [person(36), person(17, parents=[0])], [[0, 1]], [[0, 1]]),
        special("parent and two children, 2560 until June", [person(36, months=steps), child(), child(9)], [[0, 1, 2]]),
        special("parent and two children, 2560 from July", [person(36, months=steps[::-1]), child(), child(9)], [[0, 1, 2]]),
        special("parent, child and grown sibling, wages halve the grant until June", [person(44, months=[641] * 6 + [0] * 6), child(), person(22, id1=1, parents=[0], wages=1890)], T3),
        special("one return, linked sibling of 26 with wages until June, child of 8 without ids", [person(46), person(8, parents=[0]), person(26, id1=1, parents=[0], months=[1000] * 6 + [0] * 6)], [[0, 1, 2]]),
    ]
    json.dump(fams, open(os.path.join(HERE, "families2.json"), "w"))
    old = json.load(open(os.path.join(OLD, "families.json"))); json.dump([law(f, f["year"]) for f in old], open(os.path.join(HERE, "law6000.json"), "w"))
    cases, size = [], 500
    for start in range(0, len(fams), size):
        part = list(enumerate(fams))[start:start + size]; year, bm = part[0][1]["year"], any(f["by_month"] for _, f in part)
        for _, f in part:
            for p in f["people"]: bm and p.setdefault("months", [p["wages"]] * 12)
        gen.entries = lambda p, n, i, y: entries(p, n, i, y, bm); text = gen.yaml_input(part, year); gen.entries = _entries
        for var, month in (("ar_tea", 1), ("ar_tea", 7), ("snap", 1), ("snap", 7)):
            cases.append(f"- name: FAMILIES {start} {var} {month}\n  period: {year}-01\n  input:\n{text}  output:\n    {var}: {{{year}-{month:02d}: {[-1] * len(part)}}}\n")
    open(os.path.join(HERE, "fuzz2.yaml"), "w").write("\n".join(cases)); print(len(fams), len(cases), sum(map(len, cases)) // 1000, "kB")
