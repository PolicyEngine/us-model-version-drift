"""Checks law_wa.py against the amounts by law in the description (T: its table, O: what stays open), the last reader's report (R) and the worked examples of the
department's manual (M). Typed in by hand from those texts. Months: the texts mean November 2026; none of these homes has support or care costs unless the row says so."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_wa import by_law
N, J = (2026, 11), (2026, 1); NEW = dict(phase="new")
one = lambda age=32, i="a", **k: dict(id=i, age=age, **k)
kid = lambda i="c", age=8, parents=("a",), **k: dict(id=i, age=age, parents=list(parents), **k)
home = lambda *people, **k: dict(people=list(people), **k)
niece = lambda i="c", age=8, **k: dict(id=i, age=age, parents=[], caretaker="a", **k)
got = lambda *pairs: [{"amount": n, "for": who} for who, n in pairs]  # in the hands of the person of the entry
two = lambda a=None, b=None: (one(spouse="b", **(a or {})), one(34, "b", spouse="a", **(b or {})))
both = ("a", "b"); no = dict(newcomer=1)
R3 = [one(refugee=1, spouse="b"), one(34, "b", spouse="a")]
rows = [  # (text, home, month, reading, amount by law)
 ("T1 $1,100 of wages, $300 loss, pupil of 16 with $300", home(one(wages=1100, business=-300), kid(age=16, wages=300)), N, {}, 270),
 ("T2 the same, permanent residents for two years", home(one(wages=1100, business=-300, **no), kid(age=16, wages=300, **no)), N, {}, 270),
 ("T3 $1,700, $300 loss, child of 8", home(one(wages=1700, business=-300), kid()), N, {}, 0),
 ("T4 $1,621, pupil of 16 with $1,200", home(one(wages=1621), kid(age=16, wages=1200)), N, {}, 0),
 ("T5 the parent earns $1,620", home(one(wages=1620), kid(age=16, wages=1200)), N, {}, 10),
 ("T6 $821, child of 8", home(one(wages=821), kid()), N, {}, 409),
 ("T7 single refugee with $1,381", home(one(wages=1381, refugee=1)), N, {}, 0),
 ("T8 couple, three children, residents for two years, $1,867.40 and $265.30 of alimony", home(one(spouse="b", wages="1867.40", **no), one(34, "b", spouse="a", alimony_in="265.30", **no), kid(parents=both, **no), kid("d", 6, both, **no), kid("e", 4, both, **no)), N, {}, 10),
 ("T9 part-time student of 18, temporary protected status", home(one(**no), kid(age=18, student="part", **no)), N, {}, 0),
 ("T10 full-time", home(one(**no), kid(age=18, student="full", **no)), N, {}, 570),
 ("T11 citizen, part-time student of 18", home(one(), kid(age=18, student="part")), N, {}, 0),
 ("T12 full-time student of 19 with $1,200, child of 8", home(one(), kid("d", 19, student="full", wages=1200), kid()), N, {}, 706),
 ("T13 parent on SSI, student of 19 with $772, child of 7", home(one(ssi=1), kid("d", 19, student="full", wages=772), kid(age=7)), N, {}, 570),
 ("T14 the student earns $900", home(one(ssi=1), kid("d", 19, student="full", wages=900), kid(age=7)), N, {}, 570),
 ("T15 parent on SSI, child of 8", home(one(ssi=1), kid()), N, {}, 450),
 ("T16 second parent with $1,000", home(one(ssi=1), one(34, "b", wages=1000), kid(parents=both)), N, {}, 456),
 ("T17 child of 8 on SSI, child of 5", home(one(), kid(ssi=1), kid("d", 5)), N, {}, 570),
 ("T18 parent and child on SSI", home(one(ssi=1), kid(ssi=1)), N, {}, 0),
 ("T19 parent on SSI, the child has $300", home(one(ssi=1), kid(other=300)), N, {}, 150),
 ("T20 $100", home(one(ssi=1), kid(other=100)), N, {}, 350),
 ("T21 $450", home(one(ssi=1), kid(other=450)), N, {}, 0),
 ("T22 second parent without income, the child has $100", home(one(ssi=1), one(34, "b"), kid(parents=both, other=100)), N, {}, 470),
 ("T23 refugee couple, one on SSI", home(one(refugee=1, spouse="b"), one(34, "b", spouse="a", refugee=1, ssi=1)), N, {}, 450),
 ("T24 refugee and citizen", home(*R3), N, {}, 450),
 ("T26 the citizen earns $700", home(R3[0], {**R3[1], "wages": 700}), N, {}, 450),
 ("O2 pregnant with a husband, no child", home(one(pregnant=1, spouse="b"), one(34, "b", spouse="a")), N, {}, 450),
 ("O4 part-time student of 18 and a child of 8", home(one(), kid("d", 18, student="part"), kid()), N, {}, 570),
 ("O5 child on SSI with $300 in full", home(one(), kid(ssi=1, other=300)), N, {}, 150),
 ("O5 by the manual", home(one(), kid(ssi=1, other=300)), N, dict(ssi_child="manual"), 450),
 ("O6 $1,000, only child on SSI, needs count", home(one(wages=1000), kid(ssi=1)), N, {}, 320),
 ("O6 by the manual", home(one(wages=1000), kid(ssi=1)), N, dict(ssi_child="manual"), 200),
 ("R1 the second parent earns $1,000, the child has $100", home(one(ssi=1), one(34, "b", wages=1000), kid(parents=both, other=100)), N, {}, 356),
 ("R2 second parent $750", home(one(ssi=1), one(34, "b", wages=750), kid(parents=both)), N, {}, 570),
 ("R3 $771.98", home(one(ssi=1), one(34, "b", wages="771.98"), kid(parents=both)), N, {}, 570), ("R4 $772.00", home(one(ssi=1), one(34, "b", wages=772), kid(parents=both)), N, {}, 570),
 ("R5 $772.02", home(one(ssi=1), one(34, "b", wages="772.02"), kid(parents=both)), N, {}, 569), ("R6 $1,891.99", home(one(ssi=1), one(34, "b", wages="1891.99"), kid(parents=both)), N, {}, 10),
 ("R7 $1,892.00", home(one(ssi=1), one(34, "b", wages=1892), kid(parents=both)), N, {}, 10), ("R8 $1,892.01", home(one(ssi=1), one(34, "b", wages="1892.01"), kid(parents=both)), N, {}, 0),
 ("R9 SSI of one child from May: April", home(one(), kid(), kid("d", 5, ssi=[0] * 4 + [1] * 8)), (2026, 4), {}, 706), ("R10 May", home(one(), kid(), kid("d", 5, ssi=[0] * 4 + [1] * 8)), (2026, 5), {}, 570),
 ("R11 daughter of 21 on SSI with $300", home(one(50), kid(), one(21, "g", parents=["a"], ssi=1, other=300)), N, {}, 570),
 ("R12 on SSI with $1,900.37, second parent $11,999.99", home(one(ssi=1, savings="1900.37"), one(34, "b", savings="11999.99"), kid(parents=both)), N, {}, 570),
 ("R13 $12,000.00", home(one(ssi=1, savings="1900.37"), one(34, "b", savings=12000), kid(parents=both)), N, {}, 570), ("R14 $12,000.01", home(one(ssi=1, savings="1900.37"), one(34, "b", savings="12000.01"), kid(parents=both)), N, {}, 0),
 ("R15 ten people, one on SSI", home(one(ssi=1), one(34, "b"), *[kid(f"k{i}", 5, both) for i in range(8)]), N, {}, 1529), ("R16 eleven", home(one(ssi=1), one(34, "b"), *[kid(f"k{i}", 5, both) for i in range(9)]), N, {}, 1662),
 ("R17 only child on SSI", home(one(), kid(ssi=1)), N, {}, 450), ("R18 single refugee", home(one(refugee=1)), N, {}, 450), ("R19 refugee $1,200, spouse on SSI", home(one(refugee=1, spouse="b", wages=1200), one(34, "b", spouse="a", refugee=1, ssi=1)), N, {}, 220),
 ("R20 refugee with $12,000, spouse on SSI with $1,900", home(one(refugee=1, spouse="b", savings=12000), one(34, "b", spouse="a", refugee=1, ssi=1, savings=1900)), N, {}, 450), ("R21 two children, nobody on SSI", home(one(), kid(), kid("d", 5)), N, {}, 706),
 ("M1 0105 #1: $1,800, pays $275, two barred children", home(one(wages=1800, paid=275), kid(), kid("d", 14, barred=1), kid("e", 15, barred=1)), N, {}, 458),
 ("M2 0105 #2: $1,000 of unemployment pay, pays $275", home(one(spouse="b", other=1000, paid=275), one(34, "b", spouse="a"), kid(parents=both), kid("d", 5, both)), N, {}, 108),
 ("M3 0105 #3: barred husband $700 and $450, pays $275; wife $800", home(one(wages=800, spouse="b"), one(34, "b", spouse="a", barred=1, wages=700, other=450, paid=275), kid(parents=both), kid("d", 5, both)), N, {}, 158),
 ("M4 0105 #4: father barred, his daughter barred", home(one(wages=800, paid=200), one(34, "b", barred=1, wages=700), kid(parents=both), kid("d", 5, both), kid("e", 9, ("b",), barred=1)), N, {}, 659),
 ("M5 0106 #1: $1,000, pays $200, two undocumented children", home(one(wages=1000, paid=200), kid(), kid("d", 5, alien=1), kid("e", 6, alien=1)), N, {}, 570),
 ("M6 0106 #2: $1,100, pays $200, undocumented husband and child", home(one(wages=1100, paid=200, spouse="b"), one(34, "b", spouse="a", alien=1), kid(), kid("d", 5), kid("e", 6, alien=1)), N, {}, 706),
 ("M7 0106 #3: $1,400, undocumented father and his son", home(one(wages=1400), one(34, "b", alien=1), kid(parents=both), kid("d", 5, both), kid("e", 17, ("b",), alien=1)), N, {}, 509),
 ("M8 0106 #4: $1,200, undocumented husband $300", home(one(wages=1200, spouse="b"), one(34, "b", spouse="a", alien=1, wages=300), kid()), N, {}, 206),
 ("M9 0120: parent of 17 and baby, her parents $6,000 and $1,500, pay $600 and $200, her sister; need $7,678 for three since July", home(one(45, spouse="b", wages=6000, paid=600), one(46, "b", spouse="a", wages=1500, paid=200), kid("m", 17, both), kid("s", 14, both), kid("y", 0, ("m",))), N, {}, 570),
 ("M10 0130: aunt in, husband's pension $600", home(one(spouse="b"), one(60, "b", spouse="a", other=600), niece()), N, dict(choice="all"), 106), ("M11 the child alone", home(one(spouse="b"), one(60, "b", spouse="a", other=600), niece()), N, {}, 450),
 ("M12 Sampson: $1,000, daughter and nephew", home(one(wages=1000), kid(), niece("d")), N, dict(choice="all"), 456), ("M13 the best of it: nephew alone or all three", home(one(wages=1000), kid(), niece("d")), N, {}, 456),
 ("M14 Te-Hina: $2,100, daughter and nephew", home(one(wages=2100), kid(), niece("d")), N, {}, 450), ("M15 Anita: $1,080, two nephews", home(one(other=1080), niece(), niece("d", 5)), N, {}, 570),
 ("M16 Kelly: $1,200 of survivor benefits", home(one(20), niece(other=1200)), N, {}, 0), ("M17 Heka: one grandchild with $700", home(one(60), niece(other=700), niece("d", 5)), N, {}, 570), ("M18 Terri: $950 of Charles's pension", home(one(66, spouse="b"), one(68, "b", spouse="a", other=1086), niece(), niece("d", 5)), N, {}, 570),
 ("S1 support of $300 while applying", home(one(gets=got(("c", 300))), kid()), J, {}, 270), ("S2 with aid", home(one(gets=got(("c", 300))), kid()), N, {}, 570), ("S3 support above the grant, with aid", home(one(gets=got(("c", 600))), kid()), N, {}, 0),
 ("S4 parent on SSI, $300 of support, applying, the child's", home(one(ssi=1, gets=got(("c", 300))), kid()), J, {}, 150), ("S5 the parent's", home(one(ssi=1, gets=got(("c", 300))), kid()), J, dict(owner="parent"), 270),
 ("S6 care costs of $300, 120 hours, child of 3, applying", home(one(wages=1000, hours=120), kid(age=3), care={"amount": 300, "by": "a", "for": ["c"]}), J, {}, 451), ("S7 with aid", home(one(wages=1000, hours=120), kid(age=3), care={"amount": 300, "by": "a", "for": ["c"]}), N, {}, 320),
 ("S8 grandmother without income, daughter of 17, baby", home(one(45), kid("m", 17), kid("y", 0, ("m",))), N, {}, 706), ("S9 the grandmother earns $1,200", home(one(45, wages=1200), kid("m", 17), kid("y", 0, ("m",))), N, {}, 570), ("S10 parent of 17 alone, home not approved", home(one(17), kid("y", 0)), N, {}, 450) if False else ("S10 parent of 17 alone, home not approved", home(dict(id="a", age=17, parents=[]), kid("y", 0), good_cause=False), N, {}, 450),
 ("S11 approved", home(dict(id="a", age=17, parents=[]), kid("y", 0)), N, {}, 570), ("S12 mother, grown daughter with a baby, son of 10", home(one(45), kid("s", 10), one(20, "g", parents=["a"]), kid("y", 0, ("g",))), N, {}, 1140), ("S13 child on SSI, brother with $300 of benefits: he may stay out", home(one(), kid(ssi=1), kid("d", 5, other=300)), N, {}, 450),
 ("S14 grandmother on SSI with $400 raises a grandchild", home(one(66, ssi=1, other=400), niece()), N, {}, 450), ("S15 stepfather with $1,000", home(*two({}, dict(wages=1000)), kid()), N, {}, 456), ("S16 unmarried partner with $1,000", home(one(), one(34, "b", wages=1000), kid()), N, {}, 570),
]
if __name__ == "__main__":
    bad = 0
    for text, h, month, how, want in rows:
        have, notes = by_law(h, month, how)
        bad += have != want
        print("ok  " if have == want else "MISS", f"{have:>5} {want:>5}  {text}", "" if have == want else notes)
    print(len(rows), "rows,", bad, "differ")
