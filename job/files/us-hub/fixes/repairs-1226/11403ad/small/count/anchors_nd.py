"""The review's households of its findings 1 to 4, their variants, the entries that settle them, and the description's families.
Each has the amounts that a text gives: (month, {"main": ..., "before": 64db2c2acf, "repair": this change})."""
from check_table_nd import rows

TRUE = {t.split()[0]: h for t, h, m, w in rows}
P = lambda i, age, **k: dict(id=i, age=age, **k)
kid = lambda i, age, *parents, **k: dict(id=i, age=age, parents=list(parents), **k)
gets = lambda n, who="away", state=False: [{"amount": n, "for": who, "state": state}]
pays = lambda n: [{"amount": n, "ordered": True}]
A, M, J = 4, 3, 1
LIST = []


def add(name, people, returns, amounts, how=None, extra=None, young=False):
    LIST.append((dict(n=name, kind="anchor", people=people, returns=returns, extra=extra or {}, young=young,
                      entered={**dict(ids="all", for_parent=False, exclusion=False, parent_flag=False, student=True), **(how or {})}), amounts))


# Finding 1: mother and stepfather, her child and their common child
def family(paid, wage=2000, common=True, child=True, mother=None, step=None, **k):
    return [P("a", 32, spouse="s", **(mother or {})), P("s", 35, spouse="a", **({"wages": wage} if wage else {}), **({"pays": pays(paid)} if paid else {}), **(step or {})),
            kid("c", 7, "a", **k)] + ([kid("d", 2, "a", "s")] if common else [])


both, single = [[["a", "s"], ["c", "d"]]], [[["a", "s"], ["c"]]]
for paid, amounts in ((427, [(J, dict(main=445, before=232, repair=445)), (A, dict(main=445, before=232, repair=445))]), (400, [(A, dict(main=445, before=232, repair=418))]),
                      (100, [(A, dict(before=232, repair=118))]), (0, [(A, dict(before=232, repair=18))])):
    add(f"1 stepfather pays {paid}, common child", family(paid), both, amounts)
add("1 stepfather pays 427, common child, no ids", family(427), both, [(A, dict(before=0, repair=445))], dict(ids="none"))
add("1 stepfather pays 427, common child, ids name both for the older one", [*family(427)[:2], kid("c", 7, "a", "s"), kid("d", 2, "a", "s")], both, [(A, dict(before=0, repair=0))])

# Finding 2: support for somebody on SSI, entered for the parent or for the mother of 17 herself
one, two = [[["a"], ["c"]]], [[["a"], ["c", "d"]]]
for n in (100, 125, 180, 300):
    w = {f"{who} {n}": v for who, v in (("ssi", 366 - n), ("no ssi", 739 - n))}
    add(f"2 parent on SSI, {n} for the child on SSI, another child", [P("a", 32, ssi=True), kid("c", 6, "a", ssi=True, gets=gets(n, "c")), kid("d", 8, "a")], two,
        [(J, dict(main=366, repair=366)), (A, dict(main=366, before=w[f"ssi {n}"], repair=366))], dict(for_parent=True))
    add(f"2 the same {n}, entered for the child", [P("a", 32, ssi=True), kid("c", 6, "a", ssi=True, gets=gets(n, "c")), kid("d", 8, "a")], two, [(J, dict(main=366, before=366, repair=366)), (A, dict(main=366, before=366, repair=366))])
    add(f"2 mother of 17 on SSI, {n} for herself, baby", [P("m", 17, ssi=True, gets=gets(n, "m")), kid("c", 0, "m")], [[[], ["m", "c"]]], [(J, dict(main=366, repair=366)), (A, dict(main=366, before=366 - n, repair=366))], dict(ids="none"), young=True)
    add(f"2 the same {n}, entered as excluded", [P("m", 17, ssi=True, gets=gets(n, "m")), kid("c", 0, "m")], [[[], ["m", "c"]]], [(J, dict(main=366, before=366, repair=366)), (A, dict(before=366, repair=366))], dict(ids="none"),
        {"m": {"nd_tanf_excluded_child_support": n}}, True)
    add(f"2 parent without SSI, {n} for the child on SSI, another child", [P("a", 32), kid("c", 6, "a", ssi=True, gets=gets(n, "c")), kid("d", 8, "a")], two, [(M, dict(main=739, before=739 - n, repair=739)), (A, dict(main=739 - n, before=739 - n, repair=739 - n))], dict(for_parent=True))
    add(f"2 the same {n}, entered for the child, no SSI for the parent", [P("a", 32), kid("c", 6, "a", ssi=True, gets=gets(n, "c")), kid("d", 8, "a")], two, [(M, dict(before=739, repair=739)), (A, dict(before=739, repair=739))])
    add(f"2 parent on SSI, {n} for a child elsewhere", [P("a", 32, ssi=True, gets=gets(n)), kid("c", 6, "a")], one, [(J, dict(main=366, before=366 - n, repair=366)), (A, dict(main=366, before=366 - n, repair=366))])
    add(f"2 the same {n}, entered as excluded, child elsewhere", [P("a", 32, ssi=True, gets=gets(n)), kid("c", 6, "a")], one, [(J, dict(before=366)), (A, dict(before=366, repair=366))], extra={"a": {"nd_tanf_excluded_child_support": n}})
    # Finding 3: a parent without SSI keeps support for a child elsewhere, and the only child at home gets SSI
    home = [P("a", 32, gets=gets(n)), kid("c", 6, "a", ssi=True)]
    add(f"3 parent keeps {n} for a child elsewhere, child on SSI", home, one, [(J, dict(main=523, before=523, repair=523)), (A, dict(main=523 - n, before=523, repair=523 - n))])
    add(f"3 the same {n}, entered as excluded", home, one, [(A, dict(before=523, repair=523))], extra={"a": {"nd_tanf_excluded_child_support": n}})
    add(f"3 the same {n}, entered as financial assistance", home, one, [(J, dict(before=523 - n, repair=523 - n)), (A, dict(before=523 - n, repair=523 - n))], extra={"a": {"child_support_received": 0, "financial_assistance": 12 * n}})

# Finding 4: mother, her child and a stepfather
for text, how, m, b, r in (("no ids", "none", 962, 0, 0), ("ids", "all", 962, 962, 739)):
    add(f"4 mother, child, stepfather, no income, {text}", family(0, 0, False), single, [(A, dict(main=m, before=b, repair=r))], dict(ids=how))
add("4 stepfather earns 2,000, pays 400", family(400, 2000, False), single, [(A, dict(main=232, before=232, repair=232))])
add("4 stepfather earns 2,000, pays nothing", family(0, 2000, False), single, [(A, dict(main=232, before=232, repair=0))])
add("4 stepfather, his own child on SSI", family(400, 2000, False) + [kid("e", 5, "s", ssi=True)], [[["a", "s"], ["c", "e"]]], [(A, dict(main=232, before=632, repair=232))])
add("4 a child each", family(0, 0, False) + [kid("e", 5, "s")], [[["a", "s"], ["c", "e"]]], [(A, dict(main=1175, before=1175, repair=1175))])
add("4 mother on SSI, her husband, her child with one id", family(0, 0, False, mother=dict(ssi=True)), single, [(A, dict(main=739, before=739, repair=739))])
add("4 mother on SSI, stepfather, the absent father named too", family(0, 0, False, mother=dict(ssi=True)), single, [(A, dict(main=739, before=739, repair=366))], dict(away=True))
add("4 mother, stepfather on SSI, her child", family(0, 0, False, step=dict(ssi=True)), single, [(A, dict(main=739, before=739, repair=739))])
add("4 mother and stepfather, her child on SSI", family(0, 0, False, ssi=True), single, [(A, dict(main=739, before=739, repair=523))])
add("4 unmarried partner with his own return, ids", [P("a", 32), P("b", 35, wages=2000), kid("c", 7, "a")], [[["a"], ["c"]], [["b"], []]], [(A, dict(before=232, repair=232))])


# Entries that settle a fact, and the same families without them
earn, pay95 = dict(wages=800), pays(95)
add("5 pays 95, gets 95 directly, not settled", [P("a", 34, pays=pay95, **earn), kid("c", 7, "a", gets=gets(95, "c"))], one, [(J, dict(main=447, before=447, repair=447)), (A, dict(main=352, before=447, repair=447))])
add("5 the same, entered as financial assistance", [P("a", 34, pays=pay95, **earn), kid("c", 7, "a", gets=gets(95, "c"))], one, [(J, dict(main=352, before=447, repair=447))], extra={"c": {"child_support_received": 0, "financial_assistance": 1140}})
add("5 the same, kept by the state and entered", [P("a", 34, pays=pay95, **earn), kid("c", 7, "a", gets=gets(95, "c", True))], one, [(J, dict(main=447, before=542, repair=542)), (A, dict(main=447, before=542, repair=542))], dict(exclusion=True))
add("5 mother incapacitated, father pays 400, no ids", [P("a", 34, spouse="b", incapacitated=True), P("b", 36, spouse="a", wages=2000, pays=pays(400)), kid("c", 7, "a", "b")], [[["a", "b"], ["c"]]], [(J, dict(main=232, before=632, repair=232)), (A, dict(main=232, before=632, repair=232))], dict(ids="none"))
add("5 the same with ids", [P("a", 34, spouse="b", incapacitated=True), P("b", 36, spouse="a", wages=2000, pays=pays(400)), kid("c", 7, "a", "b")], [[["a", "b"], ["c"]]], [(J, dict(repair=632)), (A, dict(main=232, before=632, repair=632))])
add("5 mother of 17 earns 1,000, baby", [P("m", 17, wages=1000), kid("c", 0, "m")], [[[], ["m", "c"]]], [(A, dict(main=171, before=374, repair=171))], young=True)
add("5 the same, allowed to live apart", [P("m", 17, wages=1000), kid("c", 0, "m")], [[[], ["m", "c"]]], [(J, dict(repair=374)), (A, dict(main=171, before=374, repair=374))], extra={"m": {"nd_tanf_minor_caretaker_may_live_apart": True}}, young=True)
add("5 child of 7 on SSI beside a child of both spouses", [P("a", 34, spouse="b"), P("b", 36, spouse="a"), kid("c", 7, "a", ssi=True), kid("d", 2, "a", "b")], [[["a", "b"], ["c", "d"]]], [(A, dict(main=962, before=0, repair=523))])

# One id beside an incapacity, and couples whom ages tell from the child's parents
sick = dict(incapacitated=True)
for how, r, r2 in ((None, 962, 232), (dict(away=True), 739, 202)):
    t = "the absent father named too" if how else "one id"
    add(f"6 incapacitated mother, husband, her child, {t}", family(0, 0, False, mother=sick), single, [(M, dict(main=962, before=962, repair=r)), (A, dict(main=962, before=962, repair=r))], how)
    add(f"6 the same, he earns 2,000 and pays 400, {t}", family(400, 2000, False, mother=sick), single, [(A, dict(main=232, before=232, repair=r2))], how)
    add(f"6 mother, husband of 65, her child, {t}", [P("a", 34, spouse="s"), P("s", 65, spouse="a"), kid("c", 7, "a")], single, [(A, dict(main=962, before=962, repair=r))], how)
add("6 father of 65, no ids", [P("a", 34, spouse="s"), P("s", 65, spouse="a"), kid("c", 7, "a", "s")], single, [(A, dict(main=962, before=962, repair=962))], dict(ids="none"))
three = lambda d, c, *parents: [P("a", 45, spouse="s"), P("s", 46, spouse="a"), kid("d", d, "a", "s"), kid("y", c, *parents)]
of_three = [[["a", "s"], ["d", "y"]]]
add("7 daughter of 20, her baby, both her parents, no ids", three(20, 1, "d"), of_three, [(M, dict(main=962, before=0, repair=962)), (A, dict(main=962, before=0, repair=962))], dict(ids="none"))
add("7 the same with ids", three(20, 1, "d"), of_three, [(A, dict(main=962, before=962, repair=962))])
add("7 son of 20 and child of 8, no ids", three(20, 8, "a", "s"), of_three, [(A, dict(main=962, before=0, repair=0))], dict(ids="none"))
add("7 couple of 45 and 46, daughter of 20, their baby, ids", three(20, 1, "a", "s"), of_three, [(A, dict(main=962, before=0, repair=0))])
add("7 daughter of 16, her baby, both her parents, no ids", three(16, 1, "d"), of_three, [(A, dict(main=1175, before=0, repair=0))], dict(ids="none"))
add("7 mother of 40, husband of 27, child of 13, no ids", [P("a", 40, spouse="s"), P("s", 27, spouse="a"), kid("c", 13, "a")], single, [(M, dict(main=962, before=0, repair=962)), (A, dict(main=962, before=0, repair=962))], dict(ids="none"))
add("7 the same with the mother's id", [P("a", 40, spouse="s"), P("s", 27, spouse="a"), kid("c", 13, "a")], single, [(A, dict(main=962, before=962, repair=739))])


# This round. The families above: "before" is 64db2c2acf now, and only one of them changes.
for i, (h, amounts) in enumerate(LIST):
    LIST[i] = (h, [(m, {**{k: v for k, v in x.items() if k == "main"}, **({"before": x["repair"], "repair": 739 if h["n"].startswith("4 mother on SSI, stepfather, the absent") else x["repair"]} if "repair" in x else {})}) for m, x in amounts])


def new(name, people, returns, amounts, how=None, **k):
    more = {x: k.pop(x) for x in ("enrolled",) if x in k}
    add(name, people, returns, [(m, dict(zip(("main", "before", "repair"), v))) for m, v in amounts], {"away": True, **(how or {})}, **k)
    LIST[-1][0].update(more)


W = {900: (846, 633), 1194: (739, 526), 2000: (445, 232), 3190: (10, 0), 0: (1175, 962)}
for w, (m, b) in W.items():
    he = dict(wages=w) if w else {}; jan = [J, A]
    new(f"8 mother, her child, partner earns {w}, common child", [P("a", 30), P("b", 32, **he), kid("c", 8, "a"), kid("d", 2, "a", "b")], [[["a"], ["c", "d"]], [["b"], []]], [(x, (m, b, 739)) for x in jan])
    new(f"8 the same, {w}, no ids", [P("a", 30), P("b", 32, **he), kid("c", 8, "a"), kid("d", 2, "a", "b")], [[["a"], ["c", "d"]], [["b"], []]], [(x, (m, m, m)) for x in jan], dict(ids="none", away=False))
    five = [P("a", 45, spouse="b"), P("b", 46, spouse="a", **he), kid("c", 8, "a", "b"), kid("g", 20, "a", "b"), kid("y", 1, "g")]
    new(f"8 two parents, he earns {w}, son of 8, daughter of 20 as their dependent, her baby", five, [[["a", "b"], ["c", "g", "y"]]], [(x, (m, b, m)) for x in jan])
    new(f"8 the same, {w}, the daughter has her own return", five, [[["a", "b"], ["c"]], [["g"], ["y"]]], [(x, (m, b, 739)) for x in jan])
    old = [P("a", 52, spouse="b"), P("b", 53, spouse="a", **he), kid("c", 10, "a", "b"), dict(kid("y", 4), caretaker="a")]; away = {"y": {"parent_1_id": 77, "parent_2_id": 78}}
    new(f"8 grandparents, he earns {w}, their child of 10, a grandchild of 4", old, [[["a", "b"], ["c", "y"]]], [(x, (m, b, 366)) for x in jan], extra=away)
two_common = [P("a", 30), P("b", 32, wages=1831), kid("c", 8, "a"), kid("d", 2, "a", "b"), kid("e", 1, "a", "b")]
new("8 two common children, he earns 1,831", two_common, [[["a"], ["c", "d", "e"]], [["b"], []]], [(A, (724, 293, 739))])
new("8 father, his child, partner earns 1,700, common child", [P("a", 30), P("b", 32, wages=1700), kid("c", 8, "a"), kid("d", 2, "a", "b")], [[["a"], ["c", "d"]], [["b"], []]], [(A, (554, 341, 739))])
new("8 grandparents earn 2,500, their child, a grandchild", [P("a", 52, spouse="b"), P("b", 53, spouse="a", wages=2500), kid("c", 10, "a", "b"), dict(kid("y", 4), caretaker="a")], [[["a", "b"], ["c", "y"]]], [(A, (262, 49, 366))], extra={"y": {"parent_1_id": 77, "parent_2_id": 78}})
new("8 grandparents, a grandchild, two ids", [P("a", 52, spouse="b"), P("b", 53, spouse="a"), dict(kid("y", 4), caretaker="a")], [[["a", "b"], ["y"]]], [(A, (962, 962, 366))], extra={"y": {"parent_1_id": 77, "parent_2_id": 78}})
new("8 the same, one id", [P("a", 52, spouse="b"), P("b", 53, spouse="a"), dict(kid("y", 4), caretaker="a")], [[["a", "b"], ["y"]]], [(A, (962, 962, 962))], extra={"y": {"parent_1_id": 77}})
for name, how, r in (("two ids", {}, 739), ("one id", dict(away=False), 232)):
    new(f"8 mother, child, partner earns 2,000, no common child, {name}", [P("a", 32), P("b", 35, wages=2000), kid("c", 7, "a")], [[["a"], ["c"]], [["b"], []]], [(A, (232, 232, r))], how)
    new(f"8 mother earns 1,000, child of 10, son of 22 earns 600 and pays 200, {name}", [P("a", 45, wages=1000), kid("c", 10, "a"), kid("g", 22, "a", wages=600, pays=pays(200))], [[["a"], ["c"]], [["g"], []]], [(A, (387, 387, 374 if r == 739 else 387))], how)
new("8 mother, child, partner, son of 20 as her dependent earns 1,194", [P("a", 45), P("b", 46), kid("c", 8, "a"), kid("g", 20, "a", wages=1194)], [[["a"], ["c", "g"]], [["b"], []]], [(A, (526, 526, 526))])
new("8 partner, her child on SSI, common child, he earns 2,000", [P("a", 30), P("b", 32, wages=2000), kid("c", 8, "a", ssi=True), kid("d", 2, "a", "b")], [[["a"], ["c", "d"]], [["b"], []]], [(A, (232, 0, 232))])


def step(wage, *kids, mother=None, he=None):
    return [P("a", 30, spouse="b", **(mother or {})), P("b", 32, spouse="a", **({"wages": wage} if wage else {}), **(he or {})), *kids]


hers, on_ssi = kid("c", 8, "a"), kid("e", 6, "a", ssi=True)
for w, v in ((500, (802, 739, 739)), (1000, (597, 532, 739)), (1194, (526, 390, 606))):
    new(f"9 stepfather earns {w}, her child, her child on SSI", step(w, hers, on_ssi), [[["a", "b"], ["c", "e"]]], [(J, v), (A, v)])
new("9 stepfather earns 1,000, only child on SSI", step(1000, on_ssi), [[["a", "b"], ["e"]]], [(A, (374, 316, 523))])
new("9 mother on SSI, stepfather earns 1,000", step(1000, hers, mother=dict(ssi=True)), [[["a", "b"], ["c"]]], [(A, (374, 159, 374))])
new("9 stepfather earns 1,000 and pays 200 for health insurance", step(1000, hers, he=dict(premiums=200)), [[["a", "b"], ["c"]]], [(J, (597, 532, 732)), (A, (597, 532, 732))])
new("9 stepfather earns 2,000, the family got aid already", step(2000, hers), [[["a", "b"], ["c"]]], [(A, (232, 0, 232))], enrolled=True)
new("9 the same, not on aid", step(2000, hers), [[["a", "b"], ["c"]]], [(A, (232, 0, 0))])
new("9 only child on SSI, 300 of support entered for the mother", step(0, dict(on_ssi, gets=gets(300, "e"))), [[["a", "b"], ["e"]]], [(A, (439, 223, 439))], dict(for_parent=True))
new("9 the same, entered for the child", step(0, dict(on_ssi, gets=gets(300, "e"))), [[["a", "b"], ["e"]]], [(A, (523, 523, 523))] if False else [(A, (739, 523, 523))])
new("9 common child on SSI beside her child on SSI", step(0, on_ssi, kid("d", 2, "a", "b", ssi=True)), [[["a", "b"], ["e", "d"]]], [(A, (0, 523, 523))])
new("9 father earns 1,500 and pays 500, only the mother's id", step(1500, hers, he=dict(pays=pays(500))), [[["a", "b"], ["c"]]], [(A, (414, 667, 414))], dict(away=False))
new("9 the same, the second id names nobody at home", step(1500, hers, he=dict(pays=pays(500))), [[["a", "b"], ["c"]]], [(A, (414, 667, 667))])
new("9 parent earns 800, pays 100 of support and 50 of alimony", [P("a", 34, wages=800, pays=pays(100) + [dict(amount=50, ordered=True, alimony=True)]), kid("c", 7, "a")], one, [(A, (447, 597, 447))])
new("9 couple, child of 7, no ids, she gets 100 of alimony", [P("a", 34, spouse="b", alimony_in=100), P("b", 36, spouse="a"), kid("c", 7, "a", "b")], [[["a", "b"], ["c"]]], [(A, (862, 0, 862))], dict(ids="none", away=False))
new("9 married, her child with an id, a child of 5 without ids", step(0, hers, kid("f", 5, "a", "b")), [[["a", "b"], ["c", "f"]]], [(A, (1175, 962, 1175))], dict(away=False), extra={"f": {"parent_1_id": 0, "parent_2_id": 0}})


def homes():
    return LIST


if __name__ == "__main__":
    from law_nd import by_law
    for h, amounts in LIST:
        print(h["n"], "| law", [by_law(h, (2026, m))[0] for m in (1, 3, 4)], "| texts", amounts)
