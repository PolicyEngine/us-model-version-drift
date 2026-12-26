"""The description's families, with the amounts it gives for main and for the repair. They show that the entries are made right."""
from check_table_ms import got, home, kid, one, rows

TRUE = {t.split()[0]: h for t, h, m, w in rows}
TRUE["R1"] = home(one(45, gets=got(("c", "1330/3"), ("g", "1330/3"), ("h", "1330/3"))), kid(age=8), one(20, "g", parents=["a"], ssi=1), one(19, "h", parents=["a"], ssi=1))
TRUE["A1"] = home(one(45, gets=got(("c", 180), ("g", 180))), kid(age=8), one(18, "g", parents=["a"], ssi=1))
TRUE["A2"] = home(one(45, alien=1, gets=got(("c", 180), ("g", 180))), kid(age=8), one(19, "g", parents=["a"], ssi=1))
TRUE["A3"] = home(one(45), one(20, "g", parents=["a"], student=1), kid(age=6))
TRUE["A4"] = home(one(wages=300), kid(age=6), care={"amount": 50, "by": "a", "for": ["c"]})  # (460 - (300 - 90 - 50)) * 60% = $180: care costs count
ids, on, far = dict(ids="all"), dict(support="parent"), {"b": False}
LIST = [  # name, home, returns, how it is entered, [(month, main, repair)]
    ("T1", "T1", [[["a"], ["c"]]], ids, [(1, 83, 0)]), ("T2", "T2", [[["a"], ["c"]]], ids, [(1, 143, 83)]), ("T3", "T3", [[["a"], ["c"]]], {}, [(1, 113, 23)]),
    ("T4", "T4", [[["a"], ["c"]]], ids, [(1, 236, 200)]), ("T5", "T5", [[["a"], ["c"]]], ids, [(1, 236, 200)]), ("T6", "T6", [[["a"], ["c"]]], dict(ssi="worked out"), [(1, 36, 200)]),
    ("T7", "T7", [[["a"], ["c"]]], ids, [(1, 225, 152)]), ("T8", "T8", [[["a"], ["c"]], [["b"], []]], dict(ids, related=far), [(1, 236, 260)]), ("T9", "T9", [[["a"], ["c"]], [["b"], []]], dict(ids, related={"a": False}), [(1, None, 0)]),
    ("T10", "T10", [[["a"], ["c"]], [["g"], []]], ids, [(1, 260, 236)]), ("T11", "T11", [[["a"], ["c"]], [["g"], []]], ids, [(1, 0, 236)]), ("T12", "T12", [[["a"], ["g", "y"]]], ids, [(1, 102, 30)]),
    ("T13", "T13", [[["a"], ["c"]]], dict(ids, student=["c"]), [(1, 126, 0)]), ("T14", "T14", [[["a"], ["c", "d"]]], ids, [(1, 260, 236)]), ("T15", "T15", [[["a"], ["g", "c"]]], {}, [(1, 162, 236)]),
    ("O1", "O1", [[["a", "s"], ["c"]]], dict(ids, step=True), [(1, 260, 260)]), ("O2", "O2", [[["a", "s"], ["c"]]], dict(ids, step=True), [(1, 222, 222)]), ("O3", "O3", [[["a", "s"], ["c"]]], dict(ids, step=True), [(1, 145, 145)]),
    ("O4", "O4", [[["a", "s"], ["c"]]], dict(ids, step=True), [(1, 102, 102)]), ("O5 no ids", "O5", [[[], ["a", "y"]]], {}, [(1, 156, 200)]), ("O5 ids", "O5", [[[], ["a", "y"]]], ids, [(1, 156, 83)]),
    ("O6 no ids", "O6", [[["a"], ["m", "y"]]], {}, [(1, 198, 126)]), ("O6 ids", "O6", [[["a"], ["m", "y"]]], ids, [(1, 198, 236)]), ("O7 no ids", "O7", [[["a"], ["m", "y"]]], {}, [(1, 168, 186)]), ("O7 ids", "O7", [[["a"], ["m", "y"]]], ids, [(1, 168, 96)]),
    ("O8 ids", "O8", [[["a"], ["c", "g"]]], ids, [(1, 132, 168)]), ("O9 on the daughter", "O9", [[["a"], ["g", "y"]]], dict(ids, held={"y": "g"}), [(1, 168, 23)]), ("O9 on the grandmother", "O9", [[["a"], ["g", "y"]]], dict(ids, held={"y": "a"}), [(1, None, 200)]),
    ("O10", "O10", [[["a"], ["c"]], [["g"], []]], ids, [(1, 0, 0)]), ("O11", "O11", [[["a"], ["c", "d"]]], ids, [(1, 132, 95)]), ("O12", "O12", [[["a"], ["c", "d"]]], ids, [(1, 132, 168)]),
    ("O11 on each child", "O11", [[["a"], ["c", "d"]]], dict(ids, held={}), [(1, None, 131)]), ("O12 on each child", "O12", [[["a"], ["c", "d"]]], dict(ids, held={}), [(1, None, 204)]),
    ("O15", "O15", [[["a"], ["m", "y"]]], ids, [(1, 198, 126)]), ("O15 on the grandmother", "O15", [[["a"], ["m", "y"]]], dict(ids, held={"m": "a"}), [(1, 198, 126)]), ("O16", "O16", [[["a"], ["m", "y"]]], ids, [(1, 198, 236)]), ("O16 on the grandmother", "O16", [[["a"], ["m", "y"]]], dict(ids, held={"m": "a"}), [(1, 198, 126)]),
    ("O17", "O17", [[[], ["a", "b", "y"]]], ids, [(1, 96, 113)]), ("O18", "O18", [[["a"], ["c", "d"]]], ids, [(1, 96, 96)]), ("O19", "O19", [[["a"], ["c", "d"]]], ids, [(1, 143, 113)]), ("O19 on each child", "O19", [[["a"], ["c", "d"]]], dict(ids, held={}), [(1, None, 83)]),
    ("O20", "O20", [[["a"], ["c", "g", "y"]]], ids, [(1, 115, 115)]), ("O21", "O21", [[[], ["a", "c"]]], {}, [(1, 236, 200)]), ("O22", "O22", [[["a"], ["c"]], [["b"], []]], dict(ids, related=far), [(1, 236, 90)]),
    ("O24", "O24", [[["a"], ["g", "c"]]], ids, [(1, 260, 260)]), ("O25", "O25", [[["a", "b"], ["c"]]], {}, [(1, 260, 260)]),
    ("A1 no ids", "A1", [[["a"], ["c", "g"]]], {}, [(1, 132, 60)]), ("A1 ids", "A1", [[["a"], ["c", "g"]]], ids, [(1, 132, 168)]), ("A2 no ids", "A2", [[["a"], ["c", "g"]]], {}, [(1, 132, 0)]), ("A2 ids", "A2", [[["a"], ["c", "g"]]], ids, [(1, 132, 95)]),
    ("A3 no ids", "A3", [[["a"], ["g", "c"]]], {}, [(1, 260, 260)]), ("A3 ids", "A3", [[["a"], ["g", "c"]]], ids, [(1, 260, 236)]), ("A4", "A4", [[["a"], ["c"]]], ids, [(1, 180, 180)]),
    ("R1", "R1", [[["a"], ["c", "g", "h"]]], ids, [(1, 0, 10)]), ("R12", "R12", [[["a"], ["c", "g"]]], ids, [(7, None, 95)]), ("R13", "R13", [[["a"], ["c", "g", "y"]]], ids, [(6, 205, 132), (7, None, 132)]), ("R15", "R15", [[["a", "b"], ["c", "g"]]], ids, [(1, 205, 240)]),
    ("R20", "R20", [[["a"], ["g", "y"]]], ids, [(6, 168, 96), (7, None, 200)]),
]


def homes():
    made = []
    for name, true, returns, how, amounts in LIST:
        h = dict(TRUE[true]); people = [dict(q) for q in h["people"]]; at = {q["id"]: q for q in people}; held = {}
        for q in people:
            for g in q.pop("gets", []):
                n = g["amount"]; n = (lambda a: float(a[0]) / float(a[1]))(n.split("/")) if isinstance(n, str) and "/" in n else float(n)
                at[g["for"]].setdefault("gets_", []).append({"amount": n, "for": g["for"]}); held[g["for"]] = q["id"]
        for q in people:
            if "gets_" in q: q["gets"] = q.pop("gets_")
            if q["id"] in how.get("student", []): q["student"] = True
        h.update(people=people, n=name, kind="anchor", returns=returns, held=how.get("held", held), entered={**dict(ssi="entered", ids="none", step=False, support="parent", own=False, related={}), **{k: v for k, v in how.items() if k not in ("held", "student")}})
        made.append((h, amounts))
    return made
