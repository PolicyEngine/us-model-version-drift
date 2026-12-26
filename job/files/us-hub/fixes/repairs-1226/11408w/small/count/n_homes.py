"""2,000 families who pay both support and care, with wages near the limit on gross earnings. A home is as in sweep_homes_wa and x_homes."""
from sweep_homes_wa import DrawWa
GROSS = [0, 1400, 1640, 1912, 2166, 2418]

def near(count, seed=20261228):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind = d.of([("one parent", .5), ("married parents", .3), ("refugee couple", .12), ("parent and partner", .08)])
        a = dict(id="a", age=d.age(22, 50)); people = [a]
        if kind != "one parent":
            b = dict(id="b", age=d.age(22, 52)); people.append(b)
            if kind != "parent and partner": a["spouse"], b["spouse"] = "b", "a"
        both = ["a", "b"] if kind == "married parents" else ["a"]
        kids = [] if kind == "refugee couple" else [dict(id=f"c{i}", age=d.age(0, 12), parents=list(both)) for i in range(d.of([(1, .5), (2, .35), (3, .15)]))]
        people += kids; small = lambda: 1 + int(30 * d.r()) if d.yes(.7) else round(30 * d.r() + .01, 2)
        if kids and d.yes(.08): kids.append(dict(id="c9", age=18, parents=list(both), student="full" if d.yes(.8) else "part")); people.append(kids[-1])
        paid = small() if d.yes(.55) else d.dollars(160, .6, 20, 700); care = small() if d.yes(.55) else d.dollars(160, .6, 30, 380)
        payer = people[1] if len(people) > 1 and people[1]["id"] == "b" and d.yes(.4) else a; payer["paid"] = paid; payer["paid_for"] = 1
        limit = GROSS[min(len(people), 5)]; wages = limit - 45 + (paid + 60) * d.r(); wages = round(wages, 2) if d.yes(.3) else round(wages)
        if kind in ("married parents", "refugee couple") and d.yes(.4): part = round(wages * (.2 + .6 * d.r())); a["wages"], people[1]["wages"] = part, round(wages - part, 2)
        elif kind == "parent and partner" and d.yes(.4): people[1]["wages"] = wages
        else: a["wages"] = wages
        for q in people:
            if q.get("wages"): q["hours"] = round(q["wages"] / 17, 1)
        works = a if a.get("wages") else people[1]
        if d.yes(.15): works["business"] = -d.dollars(60, .8, 3, 400)
        if d.yes(.08): a["other"] = d.dollars(60, .8, 5, 400)
        if kind == "refugee couple":
            for q in people: q["refugee"] = True
            people[1 if works is a else 0]["incapacitated"] = True; cared = [people[1 if works is a else 0]["id"]]
        else: cared = [k["id"] for k in kids if k["age"] < 13]
        if kind != "refugee couple" and d.yes(.15):
            for q in people: q["newcomer"] = True; q["tps"] = False
        out.append(dict(n=f"n{n}", kind=kind, part="near", year=2026, told=d.yes(.5), good_cause=True, people=people, care=dict(amount=care, by=works["id"], **{"for": cared}),
                        returns=[[["a", "b"], [k["id"] for k in kids]]] if kind in ("married parents", "refugee couple") else [[["a"], [k["id"] for k in kids]]] + ([[["b"], []]] if len(people) > 1 and people[1]["id"] == "b" else []),
                        entered=dict(ssi="entered", ids="all", support="parent", own=False, head=False, school="none", cash="person")))
    return out
