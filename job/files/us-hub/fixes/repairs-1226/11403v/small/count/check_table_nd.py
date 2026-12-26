"""Checks law_nd.py against the amounts by law in the description and the reader's report. Typed in by hand from those texts."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_nd import by_law
A, M, J, OLD = (2026, 4), (2026, 3), (2026, 1), (2020, 3)
one = lambda **k: dict(id="a", age=34, **k)
kid = lambda i="c", age=7, parents=("a",), **k: dict(id=i, age=age, parents=list(parents), **k)
home = lambda *people, **k: dict(people=list(people), **k)
got = lambda n, who="c", state=False: [{"amount": n, "for": who, "state": state}]
pay = lambda n, ordered=True: [{"amount": n, "ordered": ordered}]
mom = lambda **k: dict(id="a", age=17, **k)
pair = lambda **k: (mom(**k), dict(id="b", age=17), kid(age=0, parents=("a", "b")))
two_ssi = (kid("c", 0, ssi=True), kid("d", 1, ssi=True))
step = dict(id="s", age=36, spouse="a", wages=2000, pays=pay(400))
rows = [  # (text, home, month, amount by law)
 ("T1 earns $800, pays $95, child gets $95", home(one(wages=800, pays=pay(95)), kid(gets=got(95))), A, 447),
 ("T2 the same, March 2026", home(one(wages=800, pays=pay(95)), kid(gets=got(95))), M, 447),
 ("T3 the same, March 2020", home(one(wages=800, pays=pay(95)), kid(gets=got(95))), OLD, 0),
 ("T4 pays nothing, child gets $95", home(one(wages=800), kid(gets=got(95))), A, 352),
 ("T5 the same, March 2026", home(one(wages=800), kid(gets=got(95))), M, 352),
 ("T6 pays $95, gets none", home(one(wages=800, pays=pay(95)), kid()), A, 542),
 ("T7 the same, March 2026", home(one(wages=800, pays=pay(95)), kid()), M, 542),
 ("T8 the same, March 2020", home(one(wages=800, pays=pay(95)), kid()), OLD, 138),
 ("T9 pays $100 of alimony", home(one(wages=800, pays=pay(100)), kid()), A, 547),
 ("T10 collects $300, only child on SSI", home(one(), kid(ssi=True, gets=got(300))), A, 523),
 ("T11 parent on SSI collects $157, child without SSI", home(one(ssi=True), kid(gets=got(157))), A, 209),
 ("T12 mother of 17 alone with baby earns $1,000", home(mom(wages=1000), kid(age=0)), A, 374),
 ("T13 the same, baby on SSI", home(mom(wages=1000), kid(age=0, ssi=True)), A, 158),
 ("T14a two parents of 17, one incapacitated", home(*pair(incapacitated=True)), A, 962),
 ("T14b two parents of 17, both able", home(*pair()), A, 0),
 ("T15 mother of 17, baby, sister of 10", home(mom(), kid(age=0), dict(id="z", age=10, caretaker="a")), A, 962),
 ("T16 pregnant girl of 17 alone", home(mom(pregnant=True)), A, 523),
 ("T17 pregnant mother of 17, two babies on SSI", home(mom(pregnant=True), *two_ssi), A, 523),
 ("T18 the same, not pregnant", home(mom(), *two_ssi), A, 0),
 ("O1 stepfather earns $2,000, pays $400", home(one(spouse="s"), step, kid()), A, 202),
 ("O2 mother $1,000, child 10, son 22 earns $600, pays $200", home(one(wages=1000), kid(age=10), dict(id="g", age=22, parents=["a"], wages=600, pays=pay(200))), A, 374),
 ("O3 mother and pregnant daughter of 22, $800, pays $100", home(one(), dict(id="g", age=22, parents=["a"], pregnant=True, wages=800, pays=pay(100))), A, 331),
 ("O4 stepfather, his own child on SSI", home(one(spouse="s"), step, kid(), kid("d", 5, ("s",), ssi=True)), A, 418),
 ("O5 parent on SSI collects $300 for the child on SSI, one without", home(one(ssi=True), kid(ssi=True, gets=got(300)), kid("d", 9)), A, 366),
 ("O6 the same, for the child without SSI", home(one(ssi=True), kid(ssi=True), kid("d", 9, gets=got(300, "d"))), A, 66),
 ("O7 parent on SSI, $157 for a child elsewhere", home(one(ssi=True, gets=got(157, "away")), kid()), A, 366),
 ("O8 parent, $300 for a child elsewhere, only child on SSI", home(one(gets=got(300, "away")), kid(ssi=True)), A, 223),
 ("O9 brother of 17 and sister of 8", home(dict(id="a", age=17), dict(id="z", age=8, caretaker="a")), A, 739),
 ("O10 daughter of 20 collects $300 for her baby on SSI, at her father's", home(one(), dict(id="g", age=20, parents=["a"]), kid(age=0, parents=("g",), ssi=True, gets=got(300))), A, 523),
 ("O11 earns $1,000, care of $120, March", home(one(wages=1000), kid(), care=dict(amount=120, by="a")), M, 494),
 ("O12 earns $800, state keeps $95, March", home(one(wages=800), kid(gets=got(95, state=True))), M, 447),
 ("O13 wages $1,000.11 and pension $363.96", home(one(wages="1000.11", other="363.96"), kid()), A, 0),
 ("O14 mother earns $1,500, son of 17 pays $250", home(one(wages=1500), kid(age=10), kid("d", 17, pays=pay(250))), A, 664),
 ("O15 mother earns $1,000, son of 18 gets $100", home(one(wages=1000), kid(age=10), dict(id="g", age=18, parents=["a"], gets=got(100, "g"))), M, 374),
 ("R1 two able parents, father earns $2,620, pays $400", home(one(), dict(id="b", age=36, wages=2620, pays=pay(400)), kid(parents=("a", "b"))), A, 0),
 ("R2 two able parents of 17, $2,000", home(mom(), dict(id="b", age=17, wages=2000), kid(age=0, parents=("a", "b"))), A, 0),
 ("R3 mother of 17, baby on SSI, no good cause", home(mom(wages=1000), kid(age=0, ssi=True), good_cause=False), A, 0),
 ("R4 $100 of alimony without an order", home(one(wages=800, pays=pay(100, False)), kid()), A, 447),
 ("R5 two parents, one incapacitated, father earns $2,000, son of 22 pays $200", home(one(incapacitated=True), dict(id="b", age=36, wages=2000), kid(age=10, parents=("a", "b")), dict(id="g", age=22, parents=["a", "b"], pays=pay(200))), A, 232),
 ("R6 stepfather earns $2,620, pays $400", home(one(spouse="s"), {**step, "wages": 2620}, kid()), A, 0),
 ("R7 daughter of 18, baby, earns $600, pays $90", home(one(), dict(id="g", age=18, parents=["a"], wages=600, pays=pay(90)), kid(age=0, parents=("g",))), A, 619),
 ("R8 daughter of 18 earns $700, pays $80, baby", home(one(), dict(id="g", age=18, parents=["a"], wages=700, pays=pay(80)), kid(age=0, parents=("g",))), A, 563),
 ("R9 mother earns $1,200, 10 and 12, son of 18 earns $500, pays $150", home(one(wages=1200), kid(age=10), kid("d", 12), dict(id="g", age=18, parents=["a"], wages=500, pays=pay(150))), A, 524),
 ("R10 mother earns $900, son of 18 gets $80", home(one(wages=900), kid(age=10), dict(id="g", age=18, parents=["a"], gets=got(80, "g"))), A, 410),
 ("R11 pension $952, 10 and 12, son of 18 pays $250", home(one(other=952), kid(age=10), kid("d", 12), dict(id="g", age=18, parents=["a"], pays=pay(250))), A, 10),
 ("R12 mother earns $1,500, 10 and 12, a student of 18 pays $250", home(one(wages=1500), kid(age=10), kid("e", 12), kid("d", 18, student=True, pays=pay(250))), A, 877),
 ("R13 mother earns $1,500, child 10, pregnant daughter of 18 pays $250", home(one(wages=1500), kid(age=10), dict(id="g", age=18, parents=["a"], pregnant=True, pays=pay(250))), A, 191 + 523),
 ("R14 pregnant, pension $465, pays $100", home(one(other=465, pregnant=True, pays=pay(100))), A, 158),
 ("R15 October, $900, son of 18 pays $120", home(one(wages=900), kid(age=10), dict(id="g", age=18, parents=["a"], pays=pay(120))), (2025, 10), 246),
]
if __name__ == "__main__":
    bad = 0
    for text, h, month, want in rows:
        have, notes = by_law(h, month)
        bad += have != want
        print("ok  " if have == want else "MISS", f"{have:>5} {want:>5}  {text}", "" if have == want else notes)
    print(len(rows), "rows,", bad, "differ")
