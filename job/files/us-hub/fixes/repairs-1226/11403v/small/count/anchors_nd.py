"""The description's families, with the amounts it and the reader's report give for main and for the repair. They show that the entries are made right."""
import able_homes
from check_table_nd import rows

TRUE = {t.split()[0]: h for t, h, m, w in rows}
one, two, own = [[["a"], ["c"]]], [[["a"], ["c", "d"]]], [[["a"], ["c"]], [["g"], []]]
A, M = 4, 3
LIST = [  # name, home, returns, how it is entered, [(month, main, repair)]
    ("T1", "T1", one, {}, [(A, 352, 447), (M, 447, 447)]), ("T4", "T4", one, {}, [(A, 352, 352), (M, 447, 352)]), ("T6", "T6", one, {}, [(A, 447, 542), (M, 447, 542)]),
    ("T9", "T9", one, {}, [(A, 447, 547)]), ("T10", "T10", one, {"for_parent": True}, [(A, 223, 523)]), ("T11", "T11", one, {"for_parent": True}, [(A, 366, 209)]),
    ("T12", "T12", [[[], ["a", "c"]]], {}, [(A, 171, 374)]), ("T13", "T13", [[[], ["a", "c"]]], {}, [(A, 0, 158)]), ("T14", "T14b", [[[], ["a", "b", "c"]]], {}, [(A, 697, 962)]),
    ("T15", "T15", [[[], ["a", "z", "c"]]], {}, [(A, 697, 962)]), ("T16", "T16", [[[], ["a"]]], {}, [(A, 366, 523)]), ("T17", "T17", [[[], ["a", "c", "d"]]], {}, [(A, 366, 523)]), ("T18", "T18", [[[], ["a", "c", "d"]]], {}, [(A, 366, 0)]),
    ("O1 no ids", "O1", [[["a", "s"], ["c"]]], {}, [(A, 232, 632)]), ("O1 ids", "O1", [[["a", "s"], ["c"]]], {"ids": "all"}, [(A, 232, 232)]),
    ("O2 no ids", "O2", own, {}, [(A, 387, 587)]), ("O2 ids", "O2", own, {"ids": "all"}, [(A, 387, 387)]), ("O4 ids", "O4", [[["a", "s"], ["c", "d"]]], {"ids": "all"}, [(A, 232, 632)]),
    ("O5", "O5", two, {"for_parent": True}, [(A, 366, 66)]), ("O7", "O7", one, {}, [(A, 366, 209)]), ("O8", "O8", one, {}, [(A, 223, 523)]), ("O11", "O11", one, {}, [(A, 494, 494), (M, 374, 374)]),
    ("O12", "O12", one, {}, [(M, 447, 352)]), ("O12 entered", "O12", one, {"exclusion": True}, [(M, 447, 447), (A, 447, 447)]),
    ("O15", "O15", [[["a"], ["c", "g"]]], {}, [(M, 374, 274), (A, 274, 274)]), ("R1", "R1", [[["a", "b"], ["c"]]], {}, [(A, 0, 405)]), ("R2", "R2", [[[], ["a", "b", "c"]]], {}, [(A, 0, 232)]),
    ("R5 no ids", "R5", [[["a", "b"], ["c"]], [["g"], []]], {}, [(A, 232, 432)]), ("R5 ids", "R5", [[["a", "b"], ["c"]], [["g"], []]], {"ids": "all"}, [(A, 232, 232)]),
    ("R7 no ids", "R7", [[["a"], ["g", "c"]]], {}, [(A, 529, 529)]), ("R7 ids", "R7", [[["a"], ["g", "c"]]], {"ids": "all"}, [(A, 529, 619)]),
]


def homes():
    made = []
    for name, true, returns, how, amounts in LIST:
        h = dict(TRUE[true]); h.update(n=name, kind="anchor", returns=returns, entered={**dict(ids="none", for_parent=False, exclusion=False, parent_flag=False, student=True), **how})
        for q in h["people"]:  # alimony is marked, and a young parent is entered as a parent
            if true == "T9":
                q["pays"] = [dict(x, alimony=True) for x in q.get("pays") or []] if q["id"] == "a" else q.get("pays")
        if all(not f for f, _ in returns):
            h["young"] = True
        made.append((h, amounts))
    return made + able_homes.homes()
