"""Homes that no round before drew: a business loss next to a pupil of 18 or a parent of 18 ("eighteen"), and next to a child of 15 to 17 who earns wages ("minors").
one_unit(): the same home with a baby of a mother or father of 18 in full-time school as the grandparent's own child: grandparent, pupil and baby in one unit, and the pupil's wages out (WAC 388-450-0070(2)(a)). law_wa reads them as two units and counts the wages."""
from sweep_homes_wa import DrawWa

def base(d, n, part):
    kind = d.of([("one parent", .60), ("married parents", .28), ("unmarried parents", .12)]); a = dict(id="a", age=d.age(37, 58)); people = [a]
    a["wages"] = d.dollars(1100, .5, 150, 2600); a["hours"] = 30; a["business"] = -(d.dollars(450, .8, 20, 2000) if d.yes(.8) else a["wages"])
    if d.yes(.08): a["other"] = d.dollars(200, .6, 30, 700)
    if kind != "one parent":
        b = dict(id="b", age=d.age(37, 58)); people.append(b)
        if kind == "married parents": a["spouse"], b["spouse"] = "b", "a"
        if d.yes(.4): b["wages"] = d.dollars(500, .5, 60, 1500); b["hours"] = 30
    both = [q["id"] for q in people]; own = [["a", "b"]] if kind == "married parents" else [[x] for x in both]
    how = dict(ssi="entered", ids=d.of([("all", .5), ("one", .05), ("none", .45)]), support=d.of([("parent", .5), ("child", .5)]), own=d.yes(.4), head=d.yes(.5), school=d.of([("all", .4), ("none", .3), ("some", .3)]), cash="person")
    return kind, people, both, own, how

def eighteen(count, seed=20261501):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind, people, both, own, how = base(d, n, "eighteen"); mother = d.yes(.35); g = dict(id="g", age=18, parents=list(both)); x = d.r()
        if x < .62: g["student"] = "full"
        elif x < .85: g["student"] = "part"
        if d.yes(.85): g["wages"] = d.dollars(850, .6, 50, 2600); g["hours"] = 20
        if d.yes(.12): g["other"] = d.dollars(250, .6, 30, 900)
        if g.get("wages") and d.yes(.04): g["business"] = -d.dollars(150, .6, 20, 600)
        kids = [dict(id=f"c{i}", age=d.age(1, 16), parents=list(both)) for i in range(d.of([(0, .25), (1, .45), (2, .30)]))]
        if kids and d.yes(.08): kids[0]["other"] = d.dollars(200, .6, 30, 600)
        baby = [dict(id="y", age=d.age(0, 2), parents=["g"])] if mother else []; rest = [g, *kids, *baby]; people += rest; d.support(kids, .10)
        out.append(dict(n=f"e{n}", kind=("parent of 18" if mother else "pupil of 18" if g.get("student") else "18, out of school") + (", works" if g.get("wages") else ", other income" if g.get("other") else ", no income"), part="eighteen", year=2026, told=False, good_cause=True, people=people, returns=[[f, [q["id"] for q in rest] if i == 0 else []] for i, f in enumerate(own)], entered=how))
    return out

def minors(count, seed=20261502):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind, people, both, own, how = base(d, n, "minors"); g = dict(id="g", age=d.age(15, 17), parents=list(both), wages=d.dollars(750, .6, 50, 2300), hours=15); x = d.r()
        if x < .5: g["forgotten"] = True; how["school"] = "all"
        elif x < .7: g["pupil"] = False; how["school"] = "all"
        kids = [dict(id=f"c{i}", age=d.age(1, 14), parents=list(both)) for i in range(d.of([(0, .3), (1, .45), (2, .25)]))]; rest = [g, *kids]; people += rest; d.support(kids, .10)
        out.append(dict(n=f"k{n}", kind="a pupil under 18, school not entered" if x < .5 else "a child out of school" if x < .7 else "a pupil under 18", part="minors", year=2026, told=False, good_cause=True, people=people, returns=[[f, [q["id"] for q in rest] if i == 0 else []] for i, f in enumerate(own)], entered=how))
    return out

def one_unit(h):
    g = next((q for q in h["people"] if q["id"] == "g"), None)
    if not g or g["age"] != 18 or g.get("student") != "full" or not any(q["id"] == "y" for q in h["people"]): return None
    return dict(h, people=[dict(q, parents=list(g["parents"])) if q["id"] == "y" else q for q in h["people"]])
