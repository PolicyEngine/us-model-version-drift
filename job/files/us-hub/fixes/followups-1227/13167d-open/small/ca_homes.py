"""Made-up California homes for 2025 and 2026: true families first, the entries later. Half of the random ones have incomes near a limit on purpose."""
import random

import ca_law as W

SEED = 131672812
COUNTIES = ["SANTA_CLARA_COUNTY_CA"] * 3 + ["SAN_MATEO_COUNTY_CA", "SAN_FRANCISCO_COUNTY_CA", "SAN_FRANCISCO_COUNTY_CA"] + ["LOS_ANGELES_COUNTY_CA"] * 3 + ["FRESNO_COUNTY_CA"]


def person(age, wages=0, interest=0, pregnant=False, student=False, parents=(), spouse=None):
    return dict(age=age, wages=wages, interest=interest, pregnant=pregnant, student=student, parents=list(parents), spouse=spouse)


def home(kind, year, county, people, returns, outside=()):
    return dict(kind=kind, year=year, county=county, people=people, returns=[dict(filers=list(f), dependents=list(d)) for f, d in returns], outside=list(outside))


def draw(r, kind, year):
    pay = lambda: 0 if r.random() < 0.12 else round(r.lognormvariate(10.9, 0.75))
    half = lambda: round(pay() / 2)
    interest = lambda: r.choice([0, 0, 0, 0, 120, 900, 2_500])
    grown = lambda **k: person(r.randint(21, 52), pay(), interest(), **k)
    kids = lambda parents, low=0, high=3: {f"c{i}": person(r.randint(0, 17), r.choice([0] * 9 + [3_000]), parents=parents) for i in range(r.randint(low, high))}
    county, p = r.choice(COUNTIES), {}
    if kind == "one adult":
        p["A"] = grown(pregnant=r.random() < 0.4)
        return home(kind, year, county, p, [("A", ())])
    if kind == "one parent":
        p["A"] = grown(pregnant=r.random() < 0.15)
        k = kids(["A"], 1)
        return home(kind, year, county, p | k, [("A", k)])
    if kind == "married couple":
        p["A"], p["B"] = grown(spouse="B"), person(r.randint(21, 45), half(), pregnant=r.random() < 0.3, spouse="A")
        k = kids(["A", "B"])
        return home(kind, year, county, p | k, [("AB", k)])
    if kind == "married, separate returns":
        p["A"], p["B"] = grown(spouse="B"), person(r.randint(21, 45), pay(), pregnant=r.random() < 0.4, spouse="A")
        return home(kind, year, county, p, [("A", ()), ("B", ())])
    if kind == "unmarried parents":
        p["A"], p["B"] = grown(), person(r.randint(21, 45), pay(), pregnant=r.random() < 0.25)
        k = kids(["A", "B"], 1)
        return home(kind, year, county, p | k, [("A", k), ("B", ())])
    if kind == "a parent and a partner who isn't one":
        p["A"], p["B"] = grown(), person(r.randint(21, 45), pay(), pregnant=r.random() < 0.25)
        k = kids(["A"], 1)
        return home(kind, year, county, p | k, [("A", k), ("B", ())])
    if kind == "a student whom a parent claims":
        p["A"] = person(r.randint(40, 60), pay(), interest())
        p["S"] = person(r.choice([18, 19, 20, 21, 22]), r.choice([0, 6_000, 12_000, 18_000, 25_000]), student=True, pregnant=r.random() < 0.25, parents=["A"])
        return home(kind, year, county, p, [("A", "S")])
    if kind == "three generations":
        p["A"] = person(r.randint(40, 60), pay(), interest())
        p["D"] = person(r.choice([16, 17, 18, 19, 20]), r.choice([0, 0, 5_000, 18_000]), parents=["A"], pregnant=r.random() < 0.3)
        p["K"] = person(r.randint(0, 2), parents=["D"])
        return home(kind, year, county, p, [("A", ("D", "K"))])
    if kind == "a relative who raises a child":
        p["A"] = person(r.randint(30, 60), pay(), interest())
        p["N"] = person(r.randint(1, 17), r.choice([0, 0, 0, 3_000]))
        return home(kind, year, county, p, [("A", "N")])
    if kind == "a parent elsewhere claims a child":
        p["A"] = grown()
        p["c0"], p["c1"] = person(r.randint(1, 17), parents=["A"]), person(r.randint(1, 17), parents=["A"])
        return home(kind, year, county, p, [("A", ("c1",))], ("c0",))
    raise ValueError(kind)


KINDS = {"one adult": 18, "one parent": 18, "married couple": 26, "married, separate returns": 5, "unmarried parents": 10, "a parent and a partner who isn't one": 6, "a student whom a parent claims": 6, "three generations": 4, "a relative who raises a child": 4, "a parent elsewhere claims a child": 3}


def near(r, h):
    """Moves one worker's wages so that somebody's lawful income lies within a few dollars of a limit of theirs."""
    law = W.Law(h)
    names = list(h["people"])
    first = [n for n in names if h["people"][n]["pregnant"]] or [n for n in names if h["people"][n]["age"] < 19] or names
    n = r.choice(first if r.random() < 0.8 else names)
    c = h["people"][n]
    percent = r.choice([322, 322, 322, 213, 138] if c["pregnant"] else [322, 322, 322, 266] if c["age"] < 19 else [138])
    goal = 12 * W.limit_once(h["year"], law.size(n), percent) + round(r.uniform(-24, 48), 2)
    workers = [m for m in law.counted(n) if h["people"][m]["age"] >= 21]
    if not workers:
        return None
    w = max(workers, key=lambda m: h["people"][m]["wages"])
    for _ in range(4):
        gap = round(goal - W.Law(h).income(n), 2)
        if not gap:
            break
        wages = round(h["people"][w]["wages"] + gap, 2)
        if wages < 0:
            return None
        h["people"][w]["wages"] = wages
    return h


def random_homes(each=900):
    r, out = random.Random(SEED), []
    kinds, weights = list(KINDS), list(KINDS.values())
    for year in (2025, 2026):
        for group in ("spread", "near"):
            n = 0
            while n < each:
                h = draw(r, r.choices(kinds, weights)[0], year)
                if group == "near":
                    h = near(r, h)
                if h:
                    h["group"] = group
                    out.append(h)
                    n += 1
    return out


def chosen():
    sc, la = "SANTA_CLARA_COUNTY_CA", "LOS_ANGELES_COUNTY_CA"
    one = lambda y, w, c=sc: home("chosen", y, c, {"A": person(35, w), "c0": person(8, parents=["A"])}, [("A", ("c0",))])
    wife = lambda y, w, age=31: home("chosen", y, la, {"A": person(33, w, spouse="B"), "B": person(age, pregnant=True, spouse="A")}, [("AB", ())])
    out = [
        ("mother and child of 8, wages 69,700", one(2026, 69_700)),
        ("the same with 69,684, the limit rounded once", one(2026, 69_684)),
        ("the same with 69,708, the published limit", one(2026, 69_708)),
        ("the same with 69,708.12", one(2026, 69_708.12)),
        ("the same with 69,700 in Los Angeles", one(2026, 69_700, la)),
        ("2025: mother and child of 8, wages 68,120", one(2025, 68_120)),
        ("couple, wife of 31 expects a child, wages 87,980", wife(2026, 87_980)),
        ("the same with 87,984.12", wife(2026, 87_984.12)),
        ("the same, wife of 43", wife(2026, 87_980, 43)),
        ("2025: pregnant woman alone, wages 68,120", home("chosen", 2025, la, {"A": person(29, 68_120, pregnant=True)}, [("A", ())])),
        ("couple with children of 2, 6 and 9, wages 124,570", home("chosen", 2026, sc, {"A": person(38, 84_570, spouse="B"), "B": person(36, 40_000, spouse="A"), "c0": person(2, parents=["A", "B"]), "c1": person(6, parents=["A", "B"]), "c2": person(9, parents=["A", "B"])}, [("AB", ("c0", "c1", "c2"))])),
        ("unmarried parents, 45,000 and 42,980, child of 8 on the father's return", home("chosen", 2026, sc, {"A": person(35, 45_000), "B": person(34, 42_980), "c0": person(8, parents=["A", "B"])}, [("A", ("c0",)), ("B", ())])),
        ("the same entries, but the partner isn't a parent", home("chosen", 2026, sc, {"A": person(35, 45_000), "B": person(34, 42_980), "c0": person(8, parents=["A"])}, [("A", ("c0",)), ("B", ())])),
        ("father with 69,700 claims a child of 8; the child's mother at home has 40,000", home("chosen", 2026, sc, {"A": person(35, 69_700), "B": person(34, 40_000), "c0": person(8, parents=["A", "B"])}, [("A", ("c0",)), ("B", ())])),
    ]
    for name, h in out:
        h.update(group="chosen", name=name)
    return [h for _, h in out]


def all_homes():
    out = chosen() + random_homes()
    for i, h in enumerate(out):
        h["id"] = i
    return out
