"""The description's families, with the amounts it gives for main and for the repair (TANF, SFA and RCA together). They show that the entries are made right."""
from check_table_wa import got, home, kid, one, rows

TRUE = {t.split()[0]: h for t, h, m, how, w in rows}
TRUE["D1"] = TRUE["D2"] = home(one(50), one(24, "m", parents=["a"], ssi=1, other=300), kid(age=4, parents=("m",)))
TRUE["D3"] = home(one(32), one(75, "z", ssi=1, other=300), kid())
TRUE["P4"] = home(one(ssi=1), kid(gets=got(("c", 200)))); TRUE["W1"] = home(one(wages=1100, rental=-300), kid())
TRUE["T8"] = home(one(spouse="b", wages=1591.33, alimony_in=265.30, newcomer=1), one(38, "b", spouse="a", wages=276.07, newcomer=1), *[kid(i, 8, ("a", "b"), newcomer=1) for i in "cde"])  # the builder's entries: with three incomes main falls a step short of $10
TRUE["E1"] = home(one(ssi=1), kid(age=17, wages=700, pupil=False))
ids = dict(ids="all"); one_return = [[["a"], ["c"]]]; two = [[["a", "b"], ["c"]]]; pair = [[["a"], ["c"]], [["b"], []]]
LIST = [  # name, home, returns, how it is entered, [(main, repair)]
    ("T1", "T1", one_return, {}, (420, 270)), ("T2", "T2", one_return, {}, (420, 270)), ("T3", "T3", one_return, {}, (120, 0)), ("T4", "T4", one_return, {}, (9.5, 0)), ("T5", "T5", one_return, {}, (10, 10)), ("T6", "T6", one_return, ids, (409.5, 409)), ("T7", "T7", [[["a"], []]], {}, (9.5, 0)),
    ("T8", "T8", [[["a", "b"], ["c", "d", "e"]]], ids, (0, 10)), ("T9", "T9", one_return, {}, (570, 0)), ("T10", "T10", one_return, {}, (570, 570)), ("T11", "T11", one_return, {}, (570, 0)), ("T11 attendance entered nowhere", "T11", one_return, dict(school="none"), (570, 570)),
    ("T12", "T12", [[["a"], ["d", "c"]]], {}, (356, 706)), ("T13", "T13", [[["a"], ["d", "c"]]], {}, (570, 570)), ("T14", "T14", [[["a"], ["d", "c"]]], {}, (506, 570)), ("T15", "T15", one_return, {}, (570, 450)), ("T15 ids", "T15", one_return, ids, (570, 450)), ("T16", "T16", pair, ids, (456, 456)), ("T17", "T17", [[["a"], ["c", "d"]]], {}, (706, 570)),
    ("T18", "T18", one_return, {}, (570, 0)), ("T19", "T19", one_return, {}, (270, 150)), ("T20", "T20", one_return, {}, (470, 350)), ("T21", "T21", one_return, {}, (120, 0)), ("T22", "T22", pair, ids, (606, 470)), ("T23", "T23", [[["a", "b"], []]], {}, (570, 450)), ("T24", "T24", [[["a", "b"], []]], {}, (570, 450)), ("T26", "T26", [[["a", "b"], []]], {}, (470, 450)),
    ("O2", "O2", [[["a", "b"], []]], {}, (570, 570)), ("O4", "O4", [[["a"], ["d", "c"]]], {}, (706, 706)), ("O5", "O5", one_return, {}, (270, 270)), ("O6", "O6", one_return, {}, (320, 320)), ("W1 rental loss", "W1", one_return, {}, (570, 570)),
    ("D1 entered as a parent", "D1", [[["a"], ["m", "c"]]], dict(own=True), (406, 406)), ("D1 ids", "D1", [[["a"], ["m", "c"]]], ids, (406, 406)), ("D2 not entered", "D2", [[["a"], ["m", "c"]]], {}, (406, 570)), ("D3 no head", "D3", [[["a"], ["z", "c"]]], {}, (406, 406)), ("D4 the parent is the head", "D3", [[["a"], ["z", "c"]]], dict(head=True), (406, 570)),
    ("P4 support on the parent", "P4", one_return, dict(support="parent"), (None, 370)), ("P5 support on the child", "P4", one_return, dict(support="child"), (None, 250)), ("E1", "E1", one_return, {}, (None, 350)),
    ("R1", "R1", pair, ids, (356, 356)), ("R2", "R2", pair, ids, (581, 570)), ("R5", "R5", pair, ids, (569.99, 569)), ("R8", "R8", pair, ids, (9.995, 0)), ("R11", "R11", [[["a"], ["c", "g"]]], {}, (406, 570)), ("R12", "R12", pair, {}, (0, 570)), ("R14", "R14", pair, {}, (0, 0)), ("R17", "R17", one_return, {}, (570, 450)), ("R18", "R18", [[["a"], []]], {}, (450, 450)),
    ("R19", "R19", [[["a", "b"], []]], {}, (220, 220)), ("R20", "R20", [[["a", "b"], []]], {}, (0, 450)), ("R21", "R21", [[["a"], ["c", "d"]]], {}, (706, 706)),
]


def homes():
    made = []
    for name, true, returns, how, (before, after) in LIST:
        h = dict(TRUE[true]); people = [dict(q) for q in h["people"]]
        for q in people:
            for k in ("wages", "business", "other", "alimony_in", "savings", "rental"):
                if k in q: q[k] = float(q[k])
            if q.get("newcomer") and true != "T8" and true != "T2": q["tps"] = True
        h.update(people=people, n=name, kind="anchor", returns=returns, entered={**dict(ssi="entered", ids="none", support="parent", own=False, head=False, school="all", cash="person"), **how})
        made.append((h, [(11, before, after)]))
    return made
