"""Checks law_nj.py against the amounts by law in the description (T: its table, W: who else moves, O and D: what stays open) and the last reader's report (R).
Typed in by hand from those texts. January: new applicants. July: enrolled families."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_nj import by_law
JAN, JUN, JUL, FEB, AUG, DEC = (2026, 1), (2026, 6), (2026, 7), (2026, 2), (2026, 8), (2026, 12)
one = lambda age=35, i="a", **k: dict(id=i, age=age, **k)
kid = lambda i="c", age=8, parents=("a",), **k: dict(id=i, age=age, parents=list(parents), **k)
home = lambda *people, **k: dict(people=list(people), **k)
got = lambda *pairs: [{"amount": n, "for": who} for who, n in pairs]
raised = lambda i="c", age=8, by="a", **k: dict(id=i, age=age, parents=[], caretaker=by, **k)
S, both = dict(ssi=True), ("a", "b")
wed = lambda a, b: [dict(a, spouse=b["id"]), dict(b, spouse=a["id"])]
gm = lambda **k: home(one(45, ssi=True, ss=300), one(k.pop("mother", 18), "m", parents=["a"], **k), kid("y", 0, ("m",)))
rows = [  # (text, home, month, enrolled, amount by law)
 ("T1 $800 of profit, 15 hours", home(one(profit=800, hours=15), kid()), JUL, 1, 225),
 ("T2 $400 of profit, 30 hours", home(one(profit=400, hours=30), kid()), JUL, 1, 225),
 ("T3 child of 17 at school earns $400", home(one(), kid(age=17, wages=400, hours=5)), JUL, 1, 425),
 ("T4 child of 16 at school earns $700", home(one(), kid(age=16, wages=700, hours=15)), JAN, 0, 425),
 ("T5 parent on SSI, $450 of Social Security", home(one(**S, ss=450), kid()), JAN, 0, 0),
 ("T6 parent on SSI, $100 pension", home(one(**S, other=100), kid()), JAN, 0, 114),
 ("T7 T5 without ids, claimed from another home", home(one(**S, ss=450), kid()), JAN, 0, 0),
 ("T8 parent on SSI, $3,852.01 of wages a year", home(one(**S, wages="385201/1200", hours=5), kid()), JAN, 0, 0),
 ("T8b the limit, $3,852", home(one(**S, wages=321, hours=5), kid()), JAN, 0, 214),
 ("T9 parent on SSI, $100 pension, child of 17, June", home(one(**S, other=100), kid(age=18, turns18=7, student=True)), JUN, 0, 114),
 ("T10 the same in July, the child is 18", home(one(**S, other=100), kid(age=18, turns18=7, student=True)), JUL, 0, 214),
 ("T11 two parents, one on SSI with $700", home(*wed(one(), one(36, "b", **S, ss=700)), kid(parents=both)), JAN, 0, 0),
 ("T12 the same, only child of 18 at school", home(*wed(one(45), one(46, "b", **S, ss=700)), kid(age=18, parents=both, student=True)), JAN, 0, 0),
 ("T13 the same with $300", home(*wed(one(), one(36, "b", **S, ss=300)), kid(parents=both)), JAN, 0, 125),
 ("T14 $300, only child on SSI too", home(*wed(one(), one(36, "b", **S, ss=300)), kid(parents=both, ssi=True)), JAN, 0, 0),
 ("T15 $300, only child undocumented", home(*wed(one(), one(36, "b", **S, ss=300)), kid(parents=both, status="undocumented")), JAN, 0, 0),
 ("T16 pregnant, no child, husband on SSI with $700", home(*wed(one(28, pregnant=True), one(30, "b", **S, ss=700))), JAN, 0, 0),
 ("T17 $300 of workers' compensation, $90 paid", home(one(other=300, paid=90), kid()), JAN, 0, 215),
 ("T18 $50 of workers' compensation, $60 paid", home(one(other=50, paid=60), kid()), JAN, 0, 425),
 ("T19 $300 pension, $120 paid", home(one(other=300, paid=120), kid()), JAN, 0, 245),
 ("T20 second child of 18 at school, on SSI, receives $180", home(one(45), kid(), kid("d", 18, student=True, ssi=True, gets=got(("d", 180)))), JAN, 0, 425),
 ("T21 veteran's child, two years here", home(one(veteran=True), kid(status="lpr", years=2)), JAN, 0, 425),
 ("T22 $800 of wages at 15 hours", home(one(wages=800, hours=15), kid()), JUL, 1, 25),
 ("T23 $400 of wages, $400 of profit, 15 hours", home(one(wages=400, profit=400, hours=15), kid()), JUL, 1, 25),
 ("T24 $400 of wages, $200 of profit, 18 hours", home(one(wages=400, profit=200, hours=18), kid()), JUL, 1, 125),
 ("T25 $400 and $400, no hours", home(one(wages=400, profit=400), kid()), JUL, 1, 25),
 ("T26 grandparent on SSI with $300 beside the parent", home(one(parents=["z"]), one(60, "z", **S, ss=300), kid()), JAN, 0, 425),
 ("T27 grandmother of 45 on SSI, daughter of 18, baby", gm(), JAN, 0, 425),
 ("T28 the same, daughter of 20 in college", gm(mother=20), JAN, 0, 425),
 ("T29 grandmother of 66 on SSI, mother of 30, child", home(one(66, **S, ss=300), one(30, "m", parents=["a"]), kid(parents=("m",))), JAN, 0, 425),
 ("T30 grandparent of 66 on SSI alone with the child", home(one(66, **S, ss=300), raised()), JAN, 0, 214),
 ("W1 $100 of wages, $800 of profit, 15 hours", home(one(wages=100, profit=800, hours=15), kid()), JUL, 1, 200),
 ("W2 two grandparents, one on SSI with $300: the child alone", home(*wed(one(56), one(58, "b", **S, ss=300)), raised()), JAN, 0, 214),
 ("W3 children of 14 and 17 earn $400 at 5 hours, the older one out of school", home(one(45), kid(age=14, wages=400, hours=5), kid("d", 17, wages=400, hours=5, pupil=False)), JUL, 1, 359),
 ("O1 parent, child, grandparent without income", home(one(parents=["z"]), one(60, "z"), kid()), JAN, 0, 425),
 ("O2 aunt of 45 on SSI and nephew", home(one(45, **S, ss=300), raised()), JAN, 0, 214),
 ("O3 parent of 60, child, son of 30 on SSI", home(one(60), kid(), one(30, "g", parents=["a"], **S, ss=300)), JAN, 0, 425),
 ("O4 parent of 45 on SSI with $300, children of 5 and 18", home(one(45, **S, ss=300), kid(age=5), kid("d", 18, student=True)), JAN, 0, 125),
 ("O5 unmarried father on SSI with $700", home(one(), one(36, "b", **S, ss=700), kid(parents=both)), JAN, 0, 0),
 ("O6 $1,040 of wages at 15 hours, $400 of profit", home(one(wages=1040, profit=400, hours=15), kid()), JUL, 1, 65),
 ("O7 stepfather on SSI with $700", home(*wed(one(), one(36, "b", **S, ss=700)), kid()), JAN, 0, 214),
 ("O8 two grandparents, one on SSI with $700", home(*wed(one(60), one(66, "b", **S, ss=700)), raised()), JAN, 0, 214),
 ("O9 pregnant, no child", home(one(28, pregnant=True)), JAN, 0, 0),
 ("O10 veteran, spouse, the spouse's child, two years here", home(*wed(one(veteran=True, status="lpr", years=9), one(33, "b", status="lpr", years=9)), kid(parents=("b",), status="lpr", years=2)), JAN, 0, 559),
 ("R1 brother of 20 on SSI raises his brother of 12", home(one(20, **S, ss=300), raised(age=12)), JAN, 0, 214),
 ("R2 sister of 19 on SSI raises her brother of 8", home(one(19, **S, ss=300), raised()), JAN, 0, 214),
 ("R3 grandmother of 45 on SSI, daughter of 18 on SSI, baby", gm(ssi=True), JAN, 0, 214),
 ("R4 grandmother of 50 on SSI, mother of 25 on SSI, child of 5", home(one(50, **S, ss=300), one(25, "m", parents=["a"], ssi=True), kid(age=5, parents=("m",))), JAN, 0, 214),
 ("R5 brother of 20 on SSI raises children of 12 and 5", home(one(20, **S, ss=300), raised(age=12), raised("d", 5)), JAN, 0, 425),
 ("R6 couple, father on SSI with $300, son of 20, child of 8", home(*wed(one(43), one(45, "b", **S, ss=300)), one(20, "g", parents=["a", "b"]), kid(parents=both)), JAN, 0, 125),
 ("R7 grandmother of 50 on SSI raises a child of 5", home(one(50, **S, ss=300), raised(age=5)), JAN, 0, 214),
 ("R8 parent of 58 on SSI with $300", home(one(58, **S, ss=300), kid()), JAN, 0, 0),
 ("R9 parent of 45 on SSI with $300 and another adult", home(one(45, **S, ss=300), one(20, "l"), kid()), JAN, 0, 0),
 ("R10 $200 of wages, 10 hours, $7,539.99 of profit a year", home(one(wages=200, profit="753999/1200", hours=10), kid()), JUL, 1, 217.92),
 ("R11 $7,540.00", home(one(wages=200, profit="7540/12", hours=10), kid()), JUL, 1, 217.92),
 ("R12 $7,540.01", home(one(wages=200, profit="754001/1200", hours=10), kid()), JUL, 1, 217.92),
 *((f"R13 $400, $200, 18 hours, month {m[1]}", home(one(wages=400, profit=200, hours=18), kid()), m, 1, n) for m, n in ((JAN, 425), (FEB, 125), (JUL, 125), (AUG, 125), (DEC, 125))),
 *((f"R14 $800 of profit, month {m[1]}", home(one(profit=800, hours=15), kid()), m, 1, n) for m, n in ((JAN, 425), (FEB, 225), (JUL, 225), (AUG, 25), (DEC, 25))),
 *((f"R15 $100, $800, 15 hours, month {m[1]}", home(one(wages=100, profit=800, hours=15), kid()), m, 1, n) for m, n in ((JAN, 425), (FEB, 200), (JUL, 200), (AUG, 0), (DEC, 0))),
 ("R16 children of 14 and 17 earn $400 each, both at school", home(one(45), kid(age=14, wages=400, hours=5), kid("d", 17, wages=400, hours=5)), JUL, 1, 559),
 ("R17 $600 of wages at 18 hours", home(one(wages=600, hours=18), kid()), JUL, 1, 125),
 ("R18 father of 45 on SSI with $300, unmarried mother, child of 5", home(one(30), one(45, "b", **S, ss=300), kid(age=5, parents=both)), JAN, 0, 125),
 ("R19 unmarried parents both on SSI, $300", home(one(**S), one(36, "b", **S, ss=300), kid(parents=both)), JAN, 0, 0),
 ("R20 parent on SSI, $300, child of 5, child of 18 at school on SSI", home(one(45, **S, ss=300), kid(age=5), kid("d", 18, student=True, ssi=True)), JAN, 0, 0),
 ("D1 father of 56 on SSI with $300, mother of 40", home(*wed(one(40), one(56, "b", **S, ss=300)), kid(parents=both)), JAN, 0, 125),
 ("D2 sister of 20 on SSI raises her sister of 8", home(one(20, **S, ss=300), raised()), JAN, 0, 214),
 ("R21 grandmother of 50 on SSI, her grandchild of 5, the mother in another unit", home(one(50, **S, ss=300), raised(age=5)), JAN, 0, 214),
]
if __name__ == "__main__":
    bad = 0
    for text, h, month, enrolled, want in rows:
        have, notes = by_law(h, month, bool(enrolled)); wrong = abs(have - want) > .01; bad += wrong
        print("MISS" if wrong else "ok  ", f"{have:>7} {want:>7}  {text}", notes if wrong else "")
    print(len(rows), "rows,", bad, "differ")
