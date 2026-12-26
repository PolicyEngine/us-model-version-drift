"""Families for the test whether a child is deprived of a parent's support (N.D.A.C. 75-02-01.2, sections 14, 15 and 18). True facts as in law_nd.py; "enter" adds entries for one person."""
one = lambda **k: dict(id="a", age=34, **k)
two = lambda **k: dict(id="b", age=36, **k)
kid = lambda i="c", age=7, parents=("a", "b"), **k: dict(id=i, age=age, parents=list(parents), **k)
pay = lambda n: [{"amount": n, "ordered": True}]
wed = lambda a, b: (dict(a, spouse=b["id"]), dict(b, spouse=a["id"]))
joint = lambda *kids: [[["a", "b"], list(kids)]]
apart = lambda *kids: [[["a"], list(kids)], [["b"], []]]
none = lambda *x: [[[], list(x)]]
ALL, NONE = {"ids": "all"}, {"ids": "none"}
LIST = [  # name, people, returns, how it is entered
    ("S0a, father earns $2,620, pays $400, ids", [*wed(one(), two(wages=2620, pays=pay(400))), kid()], joint("c"), ALL),
    ("S0a, no ids", [*wed(one(), two(wages=2620, pays=pay(400))), kid()], joint("c"), NONE),
    ("S0b, no income, ids", [*wed(one(), two()), kid()], joint("c"), ALL),
    ("S0b, no income, no ids", [*wed(one(), two()), kid()], joint("c"), NONE),
    ("able, father earns $2,000, no support, ids", [*wed(one(), two(wages=2000)), kid()], joint("c"), ALL),
    ("able, gets $200 for the child, March, ids", [*wed(one(), two(wages=1000)), kid(gets=[{"amount": 200, "for": "c", "state": False}])], joint("c"), ALL),
    ("mother incapacitated, father earns $2,000, pays $400, ids", [*wed(one(incapacitated=True), two(wages=2000, pays=pay(400))), kid()], joint("c"), ALL),
    ("the same, no ids", [*wed(one(incapacitated=True), two(wages=2000, pays=pay(400))), kid()], joint("c"), NONE),
    ("mother incapacitated, no income, ids", [*wed(one(incapacitated=True), two()), kid()], joint("c"), ALL),
    ("mother on SSI, father earns $2,000, ids", [*wed(one(ssi=True), two(wages=2000)), kid()], joint("c"), ALL),
    ("father 65, no income, ids", [*wed(one(), dict(two(), age=65)), kid()], joint("c"), ALL),
    ("father 64, no income, ids", [*wed(one(), dict(two(), age=64)), kid()], joint("c"), ALL),
    ("stepfather, no income, ids", [*wed(one(), two()), kid(parents=("a",))], joint("c"), ALL),
    ("stepfather, no income, no ids", [*wed(one(), two()), kid(parents=("a",))], joint("c"), NONE),
    ("stepfather earns $2,000, pays $400, ids", [*wed(one(), two(wages=2000, pays=pay(400))), kid(parents=("a",))], joint("c"), ALL),
    ("stepfather earns $2,000, pays $400, no ids", [*wed(one(), two(wages=2000, pays=pay(400))), kid(parents=("a",))], joint("c"), NONE),
    ("stepfather earns $2,620, pays $400, no ids", [*wed(one(), two(wages=2620, pays=pay(400))), kid(parents=("a",))], joint("c"), NONE),
    ("unmarried parents, no income, ids", [one(), two(), kid()], apart("c"), ALL),
    ("unmarried parents, no income, no ids", [one(), two(), kid()], apart("c"), NONE),
    ("unmarried parents, father earns $2,000, pays $400, ids", [one(), two(wages=2000, pays=pay(400)), kid()], apart("c"), ALL),
    ("partner earns $2,000, pays $400, no ids", [one(), two(wages=2000, pays=pay(400)), kid(parents=("a",))], apart("c"), NONE),
    ("child of both 2, her child 7, no income, ids", [*wed(one(), two()), kid(parents=("a",)), kid("d", 2)], joint("c", "d"), ALL),
    ("the same, stepfather earns $2,000", [*wed(one(), two(wages=2000)), kid(parents=("a",)), kid("d", 2)], joint("c", "d"), ALL),
    ("the same, stepfather earns $1,000", [*wed(one(), two(wages=1000)), kid(parents=("a",)), kid("d", 2)], joint("c", "d"), ALL),
    ("the same, stepfather earns $2,000, pays $400", [*wed(one(), two(wages=2000, pays=pay(400))), kid(parents=("a",)), kid("d", 2)], joint("c", "d"), ALL),
    ("child of both 2, her child 7, no ids", [*wed(one(), two()), kid(parents=("a",)), kid("d", 2)], joint("c", "d"), NONE),
    ("one child each and one of both, no income, ids", [*wed(one(), two()), kid(parents=("a",)), kid("d", 9, ("b",)), kid("e", 2)], joint("c", "d", "e"), ALL),
    ("two parents of 17, no income, no ids", [dict(id="a", age=17), dict(id="b", age=17), kid(age=0)], none("a", "b", "c"), NONE),
    ("two parents of 17, father earns $2,000, no ids", [dict(id="a", age=17), dict(id="b", age=17, wages=2000), kid(age=0)], none("a", "b", "c"), NONE),
    ("two parents of 17, no income, ids", [dict(id="a", age=17), dict(id="b", age=17), kid(age=0)], none("a", "b", "c"), ALL),
    ("two parents of 17, one incapacitated, no ids", [dict(id="a", age=17, incapacitated=True), dict(id="b", age=17), kid(age=0)], none("a", "b", "c"), NONE),
    ("pregnant, husband at home, no income", [*wed(one(pregnant=True), two())], joint(), NONE),
    ("pregnant, husband incapacitated, no income", [*wed(one(pregnant=True), two(incapacitated=True))], joint(), NONE),
    ("pregnant, unmarried father at home, no income", [one(pregnant=True, unborn_father="b"), two()], apart(), NONE),
    ("pregnant, two able parents of the child of 7, no income, ids", [*wed(one(pregnant=True), two()), kid()], joint("c"), ALL),
    ("two able parents, only child on SSI, ids", [*wed(one(), two()), kid(ssi=True)], joint("c"), ALL),
    ("grandparents of 58 and 57, no ids", [*wed(dict(one(), age=57), dict(two(), age=58)), kid(parents=(), caretaker="a")], joint("c"), NONE),
    ("grandparents of 58 and 57, the ids name a parent elsewhere", [*wed(dict(one(), age=57), dict(two(), age=58)), kid(parents=(), caretaker="a", enter={"parent_1_id": 900001})], joint("c"), NONE),
    ("minor mother and baby in both her able parents' home, ids", [*wed(dict(one(), age=40), dict(two(), age=41)), dict(id="m", age=16, parents=["a", "b"]), kid("y", 0, ("m",))], joint("m", "y"), ALL),
    ("the same, no ids, entered as a mother", [*wed(dict(one(), age=40), dict(two(), age=41)), dict(id="m", age=16, parents=["a", "b"]), kid("y", 0, ("m",))], joint("m", "y"), {"parent_flag": True}),
    ("the same, no ids, not entered", [*wed(dict(one(), age=40), dict(two(), age=41)), dict(id="m", age=16, parents=["a", "b"]), kid("y", 0, ("m",))], joint("m", "y"), NONE),
    ("mother 16, baby, brother 8 in both her able parents' home, ids", [*wed(dict(one(), age=40), dict(two(), age=41)), dict(id="m", age=16, parents=["a", "b"]), kid("y", 0, ("m",)), kid("c", 8)], joint("m", "y", "c"), ALL),
    ("incapacitated parent, son of 22 with his own return pays $200, no ids", [*wed(one(incapacitated=True), two(wages=2000)), kid(age=10), dict(id="g", age=22, parents=["a", "b"], pays=pay(200))], joint("c") + [[["g"], []]], NONE),
    ("a child each, no income, ids", [*wed(one(), two()), kid(parents=("a",)), kid("d", 9, ("b",))], joint("c", "d"), ALL),
    ("a child each, no income, no ids", [*wed(one(), two()), kid(parents=("a",)), kid("d", 9, ("b",))], joint("c", "d"), NONE),
    ("a couple of 18, both at school, no child", [*wed(dict(one(), age=18, student=True), dict(two(), age=18, student=True))], joint(), NONE),
    ("a couple of 18 and 20, one at school, no child", [*wed(dict(one(), age=18, student=True), dict(two(), age=20))], joint(), NONE),
    ("mother incapacitated, not entered, no income", [*wed(one(incapacitated=True, enter={"is_disabled": False}), two()), kid()], joint("c"), ALL),
    ("dependent daughter of 20 and her baby in both her able parents' home, ids", [*wed(dict(one(), age=45), dict(two(), age=46)), dict(id="g", age=20, parents=["a", "b"]), kid("y", 0, ("g",))], joint("g", "y"), ALL),
    ("the same, no ids, entered as a parent", [*wed(dict(one(), age=45), dict(two(), age=46)), dict(id="g", age=20, parents=["a", "b"], enter={"own_children_in_household": 1}), kid("y", 0, ("g",))], joint("g", "y"), NONE),
    ("the same, no ids, not entered", [*wed(dict(one(), age=45), dict(two(), age=46)), dict(id="g", age=20, parents=["a", "b"]), kid("y", 0, ("g",))], joint("g", "y"), NONE),
    ("an unmarried couple, her child 7 and theirs of 2, no income, ids", [one(), two(), kid(parents=("a",)), kid("d", 2)], apart("c", "d"), ALL),
    ("two able parents get $200 in support for a child elsewhere, ids", [*wed(one(gets=[{"amount": 200, "for": "away", "state": False}]), two()), kid()], joint("c"), ALL),
    ("one parent earns $800, pays $95 (must not move)", [one(wages=800, pays=pay(95)), kid(parents=("a",))], [[["a"], ["c"]]], NONE),
]


def homes():
    made = []
    for name, people, returns, how in LIST:
        h = dict(n=name, kind="anchor", good_cause=True, people=[dict(q) for q in people], returns=returns, entered={**dict(ids="none", for_parent=False, exclusion=False, parent_flag=False, student=True), **how})
        if all(not f for f, _ in returns):
            h["young"] = True
        made.append((h, []))
    return made
