"""Homes that the round before didn't draw. status(): 2026, somebody without an eligible status. losses(): 2023 and 2024, a business loss, often next to somebody on SSI. young(): a student of 19 or 20 who works and a child less than 15 years younger, each worked out twice.
old_law(): the rules until July 2024 for these homes, written apart from law_wa: half of the earnings count; for a spouse on SSI the standard for one person comes off (WAC 388-450-0130(2) then) or, by the other reading, the difference between the standards; for somebody without a status the difference (0106(3))."""
import math
from sweep_homes_wa import DrawWa
PAY = {2023: [0, 417, 528, 654, 771, 888, 1009, 1165, 1289, 1416, 1539], 2024: [0, 450, 570, 706, 833, 959, 1090, 1258, 1392, 1529, 1662]}
GROSS = {2023: [0, 834, 1056, 1308, 1542, 1776, 2018, 2330, 2578, 2832, 3078], 2024: [0, 900, 1140, 1412, 1666, 1918, 2180, 2516, 2784, 3058, 3324]}

def status(count, seed=20261301):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind = d.of([("one parent", .45), ("married parents", .40), ("unmarried parents", .15)]); a = d.adult("a", .45, 800, age=d.age(37, 56)); people = [a]; b = None
        if kind != "one parent":
            b = d.adult("b", .5, 900, age=d.age(37, 58)); people.append(b)
            if kind == "married parents": a["spouse"], b["spouse"] = "b", "a"
        both = [q["id"] for q in people]
        for q in people: q.pop("rental", None)
        if d.yes(.9):
            a["alien"] = True
            if b and d.yes(.6): b["alien"] = True
        g = None
        if d.yes(.8):
            g = dict(id="g", age=19 if d.yes(.55) else 20, parents=list(both), student="full" if d.yes(.88) else "part"); people.append(g)
            if d.yes(.85): g["wages"] = d.dollars(750, .55, 80, 2400); g["hours"] = 20
        kids = d.kids(both, low=3 if d.yes(.3) else 6, high=17); people += kids
        if not a.get("alien") or d.yes(.12): kids[0]["alien"] = True
        d.support(kids, .15)
        way = d.of([("all", .7), ("some", .1), ("none", .2)])
        if way == "some" and not g: way = "all"
        grown = [["a", "b"]] if kind == "married parents" else [[x] for x in both]; rest = [k["id"] for k in kids] + (["g"] if g else [])
        out.append(dict(n=f"s{n}", kind=f"no status: {kind}", part="status", year=2026, told=False, good_cause=True, people=people, returns=[[f, rest if i == 0 else []] for i, f in enumerate(grown)],
                        entered=dict(ssi="entered", ids="all" if d.yes(.4) else "none", support=d.of([("parent", .5), ("child", .5)]), own=d.yes(.3), head=d.yes(.4), school=way, cash="person")))
    return out

def losses(count, seed=20261302):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind = d.of([("spouse on SSI", .55), ("one parent", .15), ("married parents", .15), ("spouse without a status", .15)]); year = 2023 if d.yes(.5) else 2024
        a = dict(id="a", age=d.age(24, 50)); people = [a]; a["wages"] = d.dollars(750, .55, 80, 2200); a["business"] = -d.dollars(230, .6, 20, 900)
        if d.yes(.1): a["other"] = d.dollars(200, .6, 30, 700)
        if kind != "one parent":
            b = dict(id="b", age=d.age(24, 50), spouse="a"); a["spouse"] = "b"; people.append(b)
            if kind == "spouse on SSI": b["ssi"] = True; b["incapacitated"] = True
            elif kind == "spouse without a status": b["alien"] = True
            if kind != "spouse on SSI" and d.yes(.4): b["wages"] = d.dollars(500, .5, 60, 1500)
            if d.yes(.15): b["other"] = d.dollars(200, .6, 30, 600)
        both = [q["id"] for q in people]; kids = [dict(id=f"c{i}", age=d.age(0, 12), parents=list(both)) for i in range(d.of([(1, .5), (2, .35), (3, .15)]))]; people += kids
        out.append(dict(n=f"l{n}", kind=f"loss: {kind}", part="losses", year=year, told=False, good_cause=True, people=people, returns=[[both, [k["id"] for k in kids]]],
                        entered=dict(ssi="entered", ids="all" if d.yes(.5) else "none", support="parent", own=False, head=False, school="none", cash="person")))
    return out

def old_law(h, reading="one person"):
    y = h["year"]; ps = h["people"]; pay = PAY[y]; earned = sum(max(q.get("wages") or 0, 0) + max(q.get("business") or 0, 0) for q in ps); inside = [q for q in ps if not q.get("ssi") and not q.get("alien")]; n = len(inside); aliens = sum(bool(q.get("alien")) for q in ps); sick = sum(bool(q.get("ssi")) for q in ps)
    if earned >= GROSS[y][len(ps)]: return 0
    less = pay[n + aliens] - pay[n]
    if sick: less += pay[1] if reading == "one person" else pay[n + aliens + sick] - pay[n + aliens]
    g = math.floor(pay[n] - max(earned / 2 + sum(q.get("other") or 0 for q in ps) - less, 0) + 1e-9); return g if g >= 10 else 0

def young(count, seed=20261303):
    """Each home twice: "y…s" the child is the student's brother or sister, "y…p" it is the student's own. The entries are the same: no parent ids."""
    d = DrawWa(seed); out = []
    for n in range(count):
        a = d.adult("a", .5, age=d.age(42, 60)); a.pop("rental", None); a.pop("paid", None); a.pop("paid_for", None); a.pop("business", None)
        g = dict(id="g", age=19 if d.yes(.55) else 20, parents=["a"], student="full", wages=d.dollars(750, .55, 80, 2300), hours=20); c = dict(id="y", age=g["age"] - (14 if d.yes(.8) else 13), parents=["a"])
        more = [dict(id="c0", age=d.age(c["age"] + 1, 17), parents=["a"])] if d.yes(.35) else []
        for own in (False, True):
            k = dict(c, parents=["g"] if own else ["a"])
            out.append(dict(n=f"y{n}{'p' if own else 's'}", kind="the student's own child" if own else "siblings", part="young", year=2026, told=False, good_cause=True, people=[dict(a), dict(g), k, *[dict(m) for m in more]], returns=[[["a"], ["g", "y", *[m["id"] for m in more]]]],
                            entered=dict(ssi="entered", ids="none", support="parent", own=False, head=False, school="all", cash="person")))
    return out
