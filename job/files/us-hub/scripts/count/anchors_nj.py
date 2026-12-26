"""The description's and the reader's families, with the amounts those texts give for main and for the repair. They show that the entries are made right.
None: the text gives no amount, or the newest commit changed it; the run prints what it finds."""
from check_table_nj import got, home, kid, one, raised, rows, wed, S, both

TRUE = {t.split()[0].rstrip(","): h for t, h, *_ in rows}
TRUE["A1"] = home(one(**S, other=100), kid(age=17, student=True)); TRUE["A2"] = home(one(**S, other=100), kid(age=18, student=True))
TRUE["A3"] = home(*wed(one(43), one(45, "b", **S, ss=300)), kid())  # the child is hers alone
TRUE["A4"] = home(*wed(one(40), one(58, "b", **S, ss=300)), kid(parents=both))  # 18 years apart, their child
TRUE["A5"] = home(*wed(one(40), one(55, "b", **S, ss=300)), kid(parents=both))  # 15 years apart
TRUE["A6"] = home(*wed(one(28, pregnant=True), one(50, "b", **S, ss=700)))  # 22 years apart, no child yet
P, TWO = [[["a"], ["c"]]], [[["a", "b"], ["c"]]]
LIST = [  # name, home, returns, how it is entered, [(month, main, repair)]
    ("T1", P, dict(hours="wage"), [(7, 25, 225), (1, 0, 0), (8, 25, 25)]), ("T2", P, dict(hours="wage"), [(7, 325, 225)]), ("T3", P, {}, [(7, 225, 425)]), ("T4", P, {}, [(1, 0, 425)]), ("T5", P, {}, [(1, 214, 0)]), ("T6", P, {}, [(1, 214, 114)]),
    ("T8", P, {}, [(1, 214, 0)]), ("T8b", P, {}, [(1, 214, 214)]), ("A1", P, {}, [(1, 214, 114)]), ("A2", P, {}, [(1, 214, 214)]), ("T11", TWO, {}, [(1, 425, 0)]), ("T12", TWO, {}, [(1, 425, 0)]), ("T13", TWO, {}, [(1, 425, 125)]), ("T14", TWO, {}, [(1, 214, 0)]), ("T15", TWO, {}, [(1, 214, 0)]),
    ("T16", [[["a", "b"], []]], {}, [(1, 214, 0)]), ("T17", P, {}, [(1, 125, 215)]), ("T18", P, {}, [(1, 375, 425)]), ("T19", P, {}, [(1, 125, 245)]), ("T20", [[["a"], ["c", "d"]]], dict(support="child"), [(1, 345, 425)]), ("T20", [[["a"], ["c", "d"]]], {}, [(1, None, None)]),
    ("T21", [[["a"], []], [[], ["c"]]], {}, [(1, 214, 425)]), ("T22", P, {}, [(7, 25, 25)]), ("T23", P, {}, [(7, 25, 25)]), ("T24", P, {}, [(7, 125, 125), (2, 125, 125), (8, 125, 125)]), ("T25", P, dict(hours="none"), [(7, 225, 225)]),
    ("T26", [[["z"], []], [["a"], ["c"]]], {}, [(1, 425, 425)]), ("T27", [[["a"], ["m", "y"]]], {}, [(1, 425, 425)]), ("T28", [[["a"], ["m", "y"]]], {}, [(1, 425, 425)]), ("T29", [[["a"], ["c"]], [["m"], []]], {}, [(1, 425, 425)]), ("T30", P, {}, [(1, 214, 214)]),
    ("W1", P, {}, [(7, 0, 200)]), ("W3", [[["a"], ["c", "d"]]], dict(school="all"), [(7, 159, 359)]), ("R16", [[["a"], ["c", "d"]]], {}, [(7, 159, 559)]), ("O2", P, {}, [(1, 214, 0)]), ("O2", P, dict(ids="all", away=True), [(1, 214, 214)]), ("R7", P, {}, [(1, 214, 0)]),
    ("O3", [[["a", "g"], ["c"]]], dict(style="bare"), [(1, 425, 425)]), ("O3", [[["a"], ["c", "g"]]], {}, [(1, 425, 425)]), ("T29", [[["a", "m"], ["c"]]], dict(style="bare"), [(1, 425, 425)]), ("O4", [[["a"], ["c", "d"]]], {}, [(1, 425, 425)]), ("O4", [[["a"], ["c", "d"]]], dict(own="every"), [(1, 425, 125)]),
    ("O5", [[["a"], ["c"]], [["b"], []]], {}, [(1, 425, 425)]), ("O5", [[["a"], ["c"]], [["b"], []]], dict(ids="all"), [(1, 425, 0)]), ("O6", P, {}, [(7, 0, 0)]), ("O7", TWO, {}, [(1, 425, 0)]), ("O8", TWO, dict(raising=True), [(1, 425, 425)]),
    ("O10", [[["a"], []], [["b"], ["c"]]], {}, [(1, 425, 425)]), ("O10", [[["a"], []], [["b"], ["c"]]], dict(ids="all"), [(1, 425, 559)]), ("O10", TWO, {}, [(1, 559, 559)]),
    ("R1", P, {}, [(1, 214, 214)]), ("R2", P, {}, [(1, 214, 214)]), ("R3", [[["a"], ["m", "y"]]], {}, [(1, 214, 214)]), ("R4", [[["a"], ["c"]], [["m"], []]], {}, [(1, 214, 214)]), ("R5", [[["a"], ["c", "d"]]], {}, [(1, 425, 425)]), ("R6", [[["a", "b"], ["c"]], [["g"], []]], {}, [(1, 559, 559)]),
    ("R8", P, {}, [(1, 214, 0)]), ("R9", [[["a"], ["c"]], [["l"], []]], {}, [(1, 425, 425)]), ("R10", P, {}, [(7, 10.83, 10.83)]), ("R11", P, {}, [(7, 10.83, 217.92)]), ("R17", P, {}, [(7, 125, 125)]), ("R18", [[["a"], ["c"]], [["b"], []]], dict(own="every"), [(1, 425, 425)]),
    ("R19", [[["a"], []], [["b"], ["c"]]], {}, [(1, 214, 214)]), ("R19", [[["a"], []], [["b"], ["c"]]], dict(own="every"), [(1, 214, 0)]), ("R20", [[["a"], ["c", "d"]]], {}, [(1, 214, 214)]),
    ("A3", TWO, {}, [(1, None, None)]), ("A4", TWO, {}, [(1, None, None)]), ("A4", TWO, dict(ids="all"), [(1, None, 125)]), ("A4", TWO, dict(style="bare"), [(1, None, None)]), ("A5", TWO, {}, [(1, None, 125)]), ("A5", TWO, dict(style="bare"), [(1, None, 125)]), ("A6", [[["a", "b"], []]], {}, [(1, None, None)]), ("D1", TWO, {}, [(1, 425, 425)]), ("D1", TWO, dict(ids="all"), [(1, None, 125)]), ("D2", P, {}, [(1, 214, 0)]),
]


def homes():
    made = []
    for name, returns, how, amounts in LIST:
        h = TRUE[name]; people = [dict(q) for q in h["people"]]
        for q in people:
            for k in ("wages", "profit"):  # written as a fraction in the table
                if isinstance(q.get(k), str): a, b = q[k].split("/"); q[k] = float(a) / float(b)
        made.append((dict(h, people=people, n=f"{name} {how or ''}".strip(), kind="anchor", returns=returns,
                          entered={**dict(ssi="entered", style="full", ids="none", away=False, step=False, own="nobody", raising=False, support="parent", hours="wage", school="default"), **how}), amounts))
    return made


if __name__ == "__main__":
    from sweep_homes_nj import entries, situation
    print(len(homes()), "families;", len(situation([h for h, _ in homes() if h["entered"]["style"] == "full"])["people"]), "people")
