"""Homes in which an entry settles who the parents are, one group for each entry. A home holds what is true in each month and what is entered (see year_homes.py).
Support that comes in is entered with who paid it out, so that only the entry of the group and the parent ids vary: no id, one id or every id."""
import copy
from sweep_homes import Draw
from year_homes import Y, at, build, people, rows_of
MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]
AWAY = 700_000_001


def more(d, ps, sort, pays=.45, support=.3):
    """What can matter in every group: the parent pays support, and support comes in for her child."""
    a = ps[0]
    if d.yes(pays): a["pays"] = [dict(amount=d.dollars(230, .5, 40, 900), ordered=True, alimony=d.yes(.15))]; a.setdefault("wages", d.dollars(900, .6, 200, 3000))
    if any(x.get("alimony") for x in a.get("pays") or []): [x.update(alimony=True) for q in ps for x in q.get("pays") or []]
    elif a.get("pays"): [x.update(alimony=False) for q in ps for x in q.get("pays") or []]
    if d.yes(support): at(dict(people=ps), "c0").setdefault("gets", []).append({"amount": d.dollars(230, .6, 30, 800), "for": "c0", "state": d.yes(.3)})


def finish(h, entry, extra=None):
    """Enter who paid out the support, and the entry of the group: {variable: set of people} for every month, or for the year if the variable is a year's."""
    for months in h["truths"].values():
        for m in months: m["entered"] = {**m["entered"], "settle": True, "exclusion": True}
    e = rows_of(h, 1); names = [q["id"] for q in next(iter(h["truths"].values()))[0]["people"]]
    for name, who in entry.items():
        for i, r in zip(names, e["people"]): r[name] = {Y: i in who} if name == "is_grandparent_raising_grandchild" else {m: i in who for m in MONTHS}
    return h, e


def entry_homes(size, seed):
    d, out = Draw(seed), []
    def add(kind, i, ps, ret, ids, entry, **k):
        h = build(f"{kind}-{i}", f"{kind}, {dict(none='no id', one='one id', all='every id')[ids]}", ps, ret, ids=ids, **k); out.append(finish(h, entry))
    pick = lambda: d.of([("none", 1), ("one", 1), ("all", 1)])
    both = lambda ps: {q["id"] for q in ps if q.get("parents") == ["a", "b"]}
    def ssi_child(ps, ret, parent):
        c = dict(id="s", age=d.age(1, 14), parents=parent, ssi=True); ps.append(c); ret[0][1].append("s")
    for i in range(size):  # 1. he is entered as the stepparent, and a child of both as left out
        ps, ret = people(d, "stepfather", hers=.6, his=.9, plain=d.yes(.4)); more(d, ps, "stepfather"); ids = pick(); on_tanf = d.yes(.2)
        if d.yes(.15): ssi_child(ps, ret, ["a"] if d.yes(.7) else ["b"])
        if ids != "none" and d.yes(.08):
            ps[0]["age"] = d.age(42, 55); g = dict(id="g", age=d.age(19, 23), parents=["a"]); ps.append(g); ret.append([["g"], []])
            if d.yes(.6): g["wages"] = d.dollars(700, .6, 80, 3000)
        def change(h, m, truth, on_tanf=on_tanf): h["enrolled"] = on_tanf
        add("1 stepparent", i, ps, ret, ids, {"nd_tanf_is_stepparent": {"b"}, "nd_tanf_is_left_out_child": both(ps)}, changes=change)
    for sort in ("stepfather", "partner"):  # 2. only the child of both is entered, as left out
        for i in range(size // 2):
            while True:
                ps, ret = people(d, sort, hers=.6, his=.9, plain=d.yes(.6), common=.6)
                if both(ps): break
            more(d, ps, sort); add(f"2 left-out child, {sort}", i, ps, ret, pick(), {"nd_tanf_is_left_out_child": both(ps)})
    for sort in ("stepfather", "partner", "grown", "relatives"):  # 3. every id
        for i in range(size // 4):
            ps, ret = people(d, sort, plain=d.yes(.4)); more(d, ps, sort)
            add(f"3 second id, {sort}", i, ps, ret, "all", {}, extra={q["id"]: dict(parent_1_id=AWAY, parent_2_id=AWAY + 1) for q in ps[2:]} if sort == "relatives" else None)
    for i in range(size):  # 4. a couple of grandparents, entered for her, for him or for both
        ps, ret = people(d, "relatives", hers=.5, his=.7, plain=d.yes(.5)); more(d, ps, "relatives", pays=.2); ids = pick(); own = d.yes(.25); grand = [q["id"] for q in ps[2:]]
        if own: ps.append(dict(id="k", age=d.age(12, 17), parents=["a", "b"])); ret[0][1].append("k")
        flag = d.of([("a", 1), ("b", 1), ("ab", 1)]); left = "with a child of their own" if own else "one grandchild" if len(grand) == 1 else "several grandchildren"
        given = {} if ids == "none" else {g: dict(parent_1_id=AWAY, parent_2_id=0 if ids == "one" else AWAY + 1) for g in grand}
        add(f"4 grandparent, {left}", i, ps, ret, ids, {"is_grandparent_raising_grandchild": set(flag)}, extra=given)
    for i in range(size):  # 5. TANF already: a stepfather, or a father whose incapacity nobody entered. The same entries for both.
        ps, ret = people(d, "stepfather", hers=.6, his=.6, plain=d.yes(.6)); more(d, ps, "stepfather", support=.1); ids = pick()
        def change(h, m, truth):
            h["enrolled"] = True
            if truth == "father, incapacitated":
                at(h, "b")["incapacitated"] = True
                for q in h["people"][2:]: q["parents"] = ["a", "b"]
        add("5 TANF already", i, ps, ret, ids, {}, changes=change, alt=["stepfather"] if ids == "all" else ["stepfather", "father, incapacitated"])
    for sort in ("stepfather", "partner"):  # 6. SSI: the second adult gets it, or a child beside an eligible one
        for i in range(size // 4):
            ps, ret = people(d, sort, plain=True); b = ps[1]; b.pop("wages", None); b["ssi"] = True; more(d, ps, sort); add(f"6 SSI, {sort}", i, ps, ret, pick(), {})
        for i in range(size // 4):
            ps, ret = people(d, sort, plain=d.yes(.5)); more(d, ps, sort); ssi_child(ps, ret, ["a"]); open_ = d.of([("one", 1), ("none", 1)])
            def change(h, m, truth):
                if truth == "child of both": at(h, "s")["parents"] = ["a", "b"]
            given = dict(parent_2_id=0) if open_ == "one" else dict(parent_1_id=0, parent_2_id=0)
            h = build(f"6 child on SSI-{sort}-{i}", f"6 SSI for a child, {sort}, its {'second id is' if open_ == 'one' else 'two ids are'} empty", ps, ret, ids="all", changes=change, alt=["her child", "child of both"], extra={"s": given}); out.append(finish(h, {}))
    for sort in ("stepfather", "partner"):  # 8. no entry: one child has no id beside one with every id, and a child of both may be there. Nobody is left out then.
        for i in range(size // 2):
            ps, ret = people(d, sort, plain=d.yes(.5), common=.5); more(d, ps, sort); x = dict(id="x", age=d.age(0, 12), parents=["a"]); ps.append(x); ret[0][1].append("x")
            def change(h, m, truth): at(h, "x")["parents"] = {"hers": ["a"], "his": ["b"], "both's": ["a", "b"]}[truth]
            h = build(f"8 one without ids-{sort}-{i}", f"8 one child without ids, {sort}", ps, ret, ids="all", changes=change, alt=["hers", "his", "both's"], extra={"x": dict(parent_1_id=0, parent_2_id=0)}); out.append(finish(h, {}))
    for sort in ("partner", "grown", "relatives"):  # 7. the second adult, or both relatives, are entered as outside the household
        for i in range(size // 3):
            ps, ret = people(d, sort, plain=d.yes(.4)); more(d, ps, sort); ids = pick(); who = {"a", "b"} if sort == "relatives" else {ps[1]["id"]}
            given = {} if ids == "none" else {q["id"]: dict(parent_1_id=AWAY, parent_2_id=0 if ids == "one" else AWAY + 1) for q in ps[2:]} if sort == "relatives" else None
            add(f"7 outside the household, {sort}", i, ps, ret, ids, {"nd_tanf_is_outside_household": who, "nd_tanf_is_left_out_child": both(ps)}, extra=given)
    return out


if __name__ == "__main__":
    import collections
    from law_nd import by_law
    H = entry_homes(40, 5); print(len(H), collections.Counter(h["kind"] for h, _ in H)); [print(h["kind"], [float(by_law(t[3], (2026, 4))[0]) for t in h["truths"].values()]) for h, _ in H[::17]]
