"""The review's households of its findings 1 to 4, their variants, the entries that settle them, and the description's families.
Each has the amounts that a text gives: (month, {"main": ..., "before": the pull request's commit, "repair": this change})."""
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
add("4 stepfather earns 2,000, pays 400", family(400, 2000, False), single, [(A, dict(main=232, before=232, repair=202))])
add("4 stepfather earns 2,000, pays nothing", family(0, 2000, False), single, [(A, dict(main=232, before=232, repair=0))])
add("4 stepfather, his own child on SSI", family(400, 2000, False) + [kid("e", 5, "s", ssi=True)], [[["a", "s"], ["c", "e"]]], [(A, dict(main=232, before=632, repair=418))])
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


def homes():
    return LIST


if __name__ == "__main__":
    from law_nd import by_law
    for h, amounts in LIST:
        print(h["n"], "| law", [by_law(h, (2026, m))[0] for m in (1, 3, 4)], "| texts", amounts)
