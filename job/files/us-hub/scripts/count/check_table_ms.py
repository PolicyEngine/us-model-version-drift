"""Checks law_ms.py against the amounts by law in the description (T: its table, O: what stays open) and the reader's report (R). Typed in by hand from those texts."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_ms import by_law
J, JUN, JUL = (2026, 1), (2026, 6), (2026, 7)
one = lambda age=32, i="a", **k: dict(id=i, age=age, **k)
kid = lambda i="c", age=6, parents=("a",), **k: dict(id=i, age=age, parents=list(parents), **k)
home = lambda *people, **k: dict(people=list(people), **k)
got = lambda *pairs: [{"amount": n, "for": who} for who, n in pairs]  # in the hands of the person of the entry
aunt = lambda **k: dict(id="a", **k)
niece = lambda i="c", age=6, **k: dict(id=i, age=age, parents=[], caretaker="a", **k)
third = lambda n, d: f"{n}/{d}"
rows = [  # (text, home, month, amount by law)
 ("T1 undocumented parent paid $400, child of 6", home(one(alien=1, gets=got(("c", 400))), kid()), J, 0),
 ("T2 the same with $200", home(one(alien=1, gets=got(("c", 200))), kid()), J, 83),
 ("T3 undocumented aunt paid $300 for her niece", home(aunt(age=40, alien=1, gets=got(("c", 300))), niece()), J, 23),
 ("T4 parent on SSI with $126 of wages", home(one(ssi=1, wages=126), kid()), J, 200),
 ("T5 parent on SSI without wages", home(one(ssi=1), kid()), J, 200),
 ("T6 grandmother of 68, $400 of Social Security, SSI worked out", home(aunt(age=68, ssi=1, other=400), niece()), J, 200),
 ("T7 parent with $175, only child on SSI", home(one(wages=175), kid(ssi=1)), J, 152),
 ("T8 unmarried parents, one unable to work", home(one(), one(34, "b", incapacitated=1), kid(parents=("a", "b"))), J, 260),
 ("T9 the same, the other earns $690", home(one(wages=690, hours=90), one(34, "b", incapacitated=1), kid(parents=("a", "b"))), J, 0),
 ("T10 parent with $114, grandmother of 62", home(one(wages=114, parents=["g"]), one(62, "g"), kid()), J, 236),
 ("T11 parent, grandmother with $1,200", home(one(parents=["g"]), one(62, "g", other=1200), kid()), J, 236),
 ("T12 mother of 20 with $500 and a baby, her own mother claims both", home(one(45), one(20, "g", parents=["a"], wages=500), kid("y", 1, ("g",))), J, 30),
 ("T13 parent with $340, only child of 18 in high school", home(one(wages=340), kid(age=18)), J, 0),
 ("T14 parent, children of 18 and 10", home(one(), kid(age=18), kid("d", 10)), J, 236),
 ("T15 parent, college student of 20 with $400, child of 9", home(one(45), one(20, "g", parents=["a"], wages=400), kid(age=9)), J, 236),
 ("O1 stepfather earns nothing", home(one(spouse="s"), one(35, "s", spouse="a"), kid()), J, 236),
 ("O2 stepfather $300", home(one(spouse="s"), one(35, "s", spouse="a", wages=300), kid()), J, 236),
 ("O3 stepfather $429", home(one(spouse="s"), one(35, "s", spouse="a", wages=429), kid()), J, 236),
 ("O4 stepfather $500", home(one(spouse="s"), one(35, "s", spouse="a", wages=500), kid()), J, 233),
 ("O5 mother of 17 on SSI paid $200 for her baby", home(one(17, ssi=1, gets=got(("y", 200))), kid("y", 0)), J, 83),
 ("O6 daughter of 17 in the case, paid $250 for her baby on SSI", home(one(45), one(17, "m", parents=["a"], gets=got(("y", 250))), kid("y", 0, ("m",), ssi=1)), J, 236),
 ("O7 grandmother paid $300 for the baby of her daughter of 17 on SSI", home(one(45, gets=got(("y", 300))), one(17, "m", parents=["a"], ssi=1), kid("y", 0, ("m",))), J, 96),
 ("O8 paid $360 for a son of 10, a son of 30 on SSI", home(one(55, gets=got(("c", 360))), kid(age=10), one(30, "g", parents=["a"], ssi=1)), J, 60),
 ("O9 grandmother paid $300 for the baby of a daughter of 18 on SSI", home(one(45), one(18, "g", parents=["a"], ssi=1), kid("y", 0, ("g",), gets=got(("y", 300)))), J, 23),
 ("O10 left-out grandmother has $5,000", home(one(parents=["g"]), one(62, "g", savings=5000), kid()), J, 236),
 ("O11 undocumented parent, $120 for the child of 8, $240 for the child of 5 on SSI", home(one(alien=1, gets=got(("c", 120), ("d", 240))), kid(age=8), kid("d", 5, ssi=1)), J, 131),
 ("O12 the same, parent in the case", home(one(gets=got(("c", 120), ("d", 240))), kid(age=8), kid("d", 5, ssi=1)), J, 204),
 ("O13 all $360 for the child of 8, undocumented parent", home(one(alien=1, gets=got(("c", 360))), kid(age=8), kid("d", 5, ssi=1)), J, 0),
 ("O14 all $360 for the child of 8, parent in the case", home(one(gets=got(("c", 360))), kid(age=8), kid("d", 5, ssi=1)), J, 60),
 ("O15 grandmother, daughter of 17 on SSI paid $250 by her own father, baby", home(one(45), one(17, "m", parents=["a"], ssi=1, gets=got(("m", 250))), kid("y", 0, ("m",))), J, 236),
 ("O16 the daughter is in the case, the baby on SSI, the same $250", home(one(45), one(17, "m", parents=["a"], gets=got(("m", 250))), kid("y", 0, ("m",), ssi=1)), J, 126),
 ("O17 two parents of 17, mother on SSI paid $300 for the baby, father undocumented", home(one(17, ssi=1, gets=got(("y", 300))), one(17, "b", alien=1), kid("y", 0, ("a", "b"))), J, 23),
 ("O18 parent in the case, an undocumented child, $300", home(one(gets=got(("c", 150), ("d", 150))), kid(age=8), kid("d", 5, alien=1)), J, 126),
 ("O19 undocumented parent, $300 half for an undocumented child", home(one(alien=1, gets=got(("c", 150), ("d", 150))), kid(age=8), kid("d", 5, alien=1)), J, 83),
 ("O20 grandmother with $600 and a son of 10, daughter of 20 with a baby", home(one(45, wages=600), kid(age=10), one(20, "g", parents=["a"]), kid("y", 0, ("g",))), J, 0 + 236),
 ("O21 sister of 20 raises a brother of 10", home(aunt(age=20), niece(age=10)), J, 236),
 ("O22 mother can't work, undocumented father earns $600", home(one(incapacitated=1), one(34, "b", alien=1, wages=600, hours=80), kid(parents=("a", "b"))), J, 90),
 ("O23 grandmother with a grown child here, the parent and a child", home(one(parents=["g"]), one(62, "g"), kid()), J, 236),
 ("O24 parent, pregnant daughter of 22, child of 6", home(one(45), one(22, "g", parents=["a"], pregnant=1), kid()), J, 236),
 ("O25 two grandparents raise a child", home(aunt(age=60, spouse="b"), one(62, "b", spouse="a"), niece()), J, 236),
 ("R1 children of 20 and 19 on SSI, child of 8, $1,330 in equal parts", home(one(45, gets=got(("c", third(1330, 3)))), kid(age=8), one(20, "g", parents=["a"], ssi=1), one(19, "h", parents=["a"], ssi=1)), J, 10),
 ("R2 a cent more", home(one(45, gets=got(("c", third(133001, 300)))), kid(age=8), one(20, "g", parents=["a"], ssi=1), one(19, "h", parents=["a"], ssi=1)), J, 0),
 ("R3 $200.00", home(one(45, gets=got(("c", third(200, 3)))), kid(age=8), one(20, "g", parents=["a"], ssi=1), one(19, "h", parents=["a"], ssi=1)), J, 236),
 ("R4 $200.01", home(one(45, gets=got(("c", third(20001, 300)))), kid(age=8), one(20, "g", parents=["a"], ssi=1), one(19, "h", parents=["a"], ssi=1)), J, 235),
 ("R5 undocumented parent, child of 21 on SSI, child of 8, $644.66", home(one(45, alien=1, gets=got(("c", "322.33"))), kid(age=8), one(21, "g", parents=["a"], ssi=1)), J, 10),
 ("R6 $644.67", home(one(45, alien=1, gets=got(("c", "322.335"))), kid(age=8), one(21, "g", parents=["a"], ssi=1)), J, 0),
 ("R7 $11.33", home(one(45, alien=1, gets=got(("c", "5.665"))), kid(age=8), one(21, "g", parents=["a"], ssi=1)), J, 200),
 ("R8 $11.34", home(one(45, alien=1, gets=got(("c", "5.67"))), kid(age=8), one(21, "g", parents=["a"], ssi=1)), J, 199),
 ("R9 grandmother, daughter of 17 on SSI, baby, $443.33", home(one(45, gets=got(("y", "443.33"))), one(17, "m", parents=["a"], ssi=1), kid("y", 0, ("m",))), J, 10),
 ("R10 $443.34", home(one(45, gets=got(("y", "443.34"))), one(17, "m", parents=["a"], ssi=1), kid("y", 0, ("m",))), J, 0),
 ("R11 $66.67", home(one(45, gets=got(("y", "66.67"))), one(17, "m", parents=["a"], ssi=1), kid("y", 0, ("m",))), J, 235),
 ("R12 undocumented parent, child on SSI turns 18 in June, child of 8, $360, July", home(one(45, alien=1, gets=got(("c", 180), ("g", 180))), kid(age=8), one(18, "g", parents=["a"], ssi=1, turns18=6)), JUL, 95),
 ("R13 grandmother with a son of 10, daughter on SSI turns 18 in June, baby, $360, June", home(one(45, gets=got(("c", 180), ("y", 180))), kid(age=10), one(18, "g", parents=["a"], ssi=1, turns18=6), kid("y", 0, ("g",))), JUN, 132),
 ("R14 $300 of wages, child of 19 on SSI, child of 8, $360", home(one(45, wages=300, gets=got(("c", 180), ("g", 180))), kid(age=8), one(19, "g", parents=["a"], ssi=1)), J, 42),
 ("R15 husband can't work, her child of 19 on SSI, their child of 8, $360", home(one(45, spouse="b", gets=got(("c", 180), ("g", 180))), one(46, "b", spouse="a", incapacitated=1), kid(age=8, parents=("a", "b")), one(19, "g", parents=["a"], ssi=1)), J, 240),
 ("R16 children of 8 and 5, $360", home(one(gets=got(("c", 180), ("d", 180))), kid(age=8), kid("d", 5)), J, 132),
 ("R17 paid $300, child of 8, her brother of 33 on SSI, her mother", home(one(parents=["z"], gets=got(("c", 300))), kid(age=8), one(33, "u", parents=["z"], ssi=1), one(60, "z")), J, 96),
 ("R18 paid $300, father on SSI, their child of 8", home(one(gets=got(("c", 300))), one(35, "b", ssi=1), kid(age=8, parents=("a", "b"))), J, 96),
 ("R19 $600 for a son of 10, a son of 30 on SSI", home(one(55, gets=got(("c", 600))), kid(age=10), one(30, "g", parents=["a"], ssi=1)), J, 0),
 ("R20 grandmother paid $300 for the baby of her daughter on SSI who turns 18 in June, June", home(one(45, gets=got(("y", 300))), one(18, "g", parents=["a"], ssi=1, turns18=6), kid("y", 0, ("g",))), JUN, 96),
 ("R21 the same in July", home(one(45, gets=got(("y", 300))), one(18, "g", parents=["a"], ssi=1, turns18=6), kid("y", 0, ("g",))), JUL, 23),
]
if __name__ == "__main__":
    bad = 0
    for text, h, month, want in rows:
        have, notes = by_law(h, month)
        bad += have != want
        print("ok  " if have == want else "MISS", f"{have:>5} {want:>5}  {text}", "" if have == want else notes)
    print(len(rows), "rows,", bad, "differ")
