"""The homes of this round: a grandmother or another relative beside a grown or a minor parent, and the two limits. rows: (text, family, by law)."""
from families import fam, person as p
from named import home, couple, SSI
S = dict(student=True)


def gran(mother, g=50, child=2, entry="none", returns=1, dep=None, csi=False, own=None, gran2=None, father=None, aunt=None, **gk):
    """A grandmother of age g, her child who is a parent, and the baby. own: age of a child of the grandmother's own."""
    P = dict(grandmother=p(g, **gk))
    par = ["grandmother"]
    if gran2:
        P["grandfather"] = p(gran2); par.append("grandfather")
    P["mother"] = dict(mother, parents=par)
    P["child"] = p(child, parents=["mother"], ssi=csi)
    if P["mother"]["support"]:
        P["mother"]["support_for"] = ["child"]
    if father:
        P["father"] = father; P["child"]["parents"].append("father")
    if own:
        P["own"] = p(own, parents=["grandmother"])
    if aunt:
        P["aunt"] = dict(aunt, parents=["grandmother"])
    n = list(P)
    if returns == 1:
        R = [n]
    else:
        two = ["mother", "child"] + (["father"] if father else [])
        R = [[x for x in n if x not in two], two]
    if dep is not None:
        dep = [x for x in dep]
    return fam("gran", P, R, entry, dep=dep)


def kin(child, entry="none", **g):
    """A grandmother and a grandchild without a parent at home."""
    return fam("kin", dict(grandmother=p(60, **g), child=p(child)), [["grandmother", "child"]], entry)


M25 = lambda **k: p(25, **k)
STEP0 = [
    ("mother 25 on SSI, 200 support, 100 benefits, child 2, grandmother 50", gran(p(25, support=200, benefits=100, **SSI)), 0),
    ("mother 19 on SSI, 300 support, baby on SSI, grandmother 45", gran(p(19, support=300, **SSI), 45, 1, csi=True), 0),
]
HOMES = [
    ("mother 25 on SSI, 200+100, ids", gran(p(25, support=200, benefits=100, **SSI), entry="ids"), 0),
    ("mother 25 on SSI, 200+100, marks", gran(p(25, support=200, benefits=100, **SSI), entry="marks"), 0),
    ("mother 19 on SSI, 300, baby on SSI, ids", gran(p(19, support=300, **SSI), 45, 1, csi=True, entry="ids"), 0),
    ("mother 19 on SSI, 300, baby on SSI, marks", gran(p(19, support=300, **SSI), 45, 1, csi=True, entry="marks"), 0),
    ("mother 25 on SSI, no income, none", gran(p(25, **SSI)), 180),
    ("mother 25 on SSI, no income, ids", gran(p(25, **SSI), entry="ids"), 180),
    ("mother 25 on SSI, 100 support, ids", gran(p(25, support=100, **SSI), entry="ids"), 80),
    ("mother 25, no income, none", gran(p(25)), 241),
    ("mother 25, no income, ids", gran(p(25), entry="ids"), 241),
    ("mother 25, no income, ids, two returns", gran(p(25), entry="ids", returns=2), 241),
    ("mother 25, 100 support, ids", gran(p(25, support=100), entry="ids"), 141),
    ("mother 25, 510 wages, ids", gran(p(25, wages=510), entry="ids"), 0),
    ("mother 25, no income, grandmother 1000 wages, none", gran(p(25), wages=1000), 241),
    ("mother 25, no income, grandmother 1000 wages, ids", gran(p(25), wages=1000, entry="ids"), 241),
    ("mother 25, no income, grandmother 300 benefits, ids", gran(p(25), benefits=300, entry="ids"), 241),
    ("mother 25 on SSI, grandmother 1000 wages, ids", gran(p(25, **SSI), wages=1000, entry="ids"), 180),
    ("mother 17 student, grandmother 40, ids", gran(p(17, **S), 40, 1, entry="ids"), 303),
    ("mother 17 student, grandmother 40 with 1000 wages, ids", gran(p(17, **S), 40, 1, entry="ids", wages=1000), 0),
    ("mother 17 student, grandmother 40 with 300 wages, ids", gran(p(17, **S), 40, 1, entry="ids", wages=300), 253),
    ("mother 17 student, none", gran(p(17, **S), 40, 1), 303),
    ("mother 18 student, ids", gran(p(18, **S), 40, 1, entry="ids"), 303),
    ("mother 18 not in school, ids", gran(p(18), 40, 1, entry="ids"), 241),
    ("mother 18 student, grandmother 1000 wages, ids", gran(p(18, **S), 40, 1, entry="ids", wages=1000), 0),
    ("mother 18 not in school, grandmother 1000 wages, ids", gran(p(18), 40, 1, entry="ids", wages=1000), 241),
    ("mother 19 student, ids", gran(p(19, **S), 45, 1, entry="ids"), 241),
    ("mother 19 student, 310 benefits, ids", gran(p(19, benefits=310, **S), 45, 1, entry="ids"), 0),
    ("mother 17 on SSI, 100 support, ids", gran(p(17, support=100, **S, **SSI), 40, 1, entry="ids"), 141),
    ("grandmother 45 with own child 8, mother 25, baby 1, ids", gran(p(25), 45, 1, entry="ids", own=8), 482),
    ("the same, none", gran(p(25), 45, 1, own=8), 482),
    ("the same, marks", gran(p(25), 45, 1, own=8, entry="marks"), 482),
    ("two grandparents 50 and 52, ids", gran(p(25), gran2=52, entry="ids"), 241),
    ("mother 25, father 26, grandmother, ids", gran(p(25), father=p(26), entry="ids"), 303),
    ("mother 25, aunt 22, ids", gran(p(25), aunt=p(22), entry="ids"), 241),
    ("grandmother 60, child 5, no parent at home", kin(5), 241),
    ("grandmother 60 with 300 wages, child 5", kin(5, wages=300), 216 if False else None),
    ("parent 40, child 8, grown son 20, ids", home(40, 8, p(20), entry="ids"), 241),
    ("parent 40, child 8, grown son 20, none", home(40, 8, p(20)), 241),
    ("parent 40, child 8, grown son 20 with 1000 wages, ids", home(40, 8, p(20, wages=1000), entry="ids"), 241),
    ("parent 40, child 8, daughter 20 on SSI, ids", home(40, 8, p(20, **SSI), entry="ids"), 241),
    ("couple 41 and 19, child 2, ids", couple(41, 19, entry="ids"), 303),
    ("couple 45 and 25, child 2, ids1", couple(45, 25, entry="ids1"), 303),
]
DEP = [
    ("mother 25 on SSI, 200+100, marks, dependents", gran(p(25, support=200, benefits=100, **SSI), entry="marks"), 0),
    ("mother 25 on SSI, 200+100, mother marked, dependents", gran(p(25, support=200, benefits=100, **SSI), entry="mark:mother"), 0),
    ("mother 25 on SSI, 200+100, none, dependents", gran(p(25, support=200, benefits=100, **SSI)), 0),
    ("mother 25, marks, dependents", gran(p(25), entry="marks"), 241),
    ("mother 25, none, dependents", gran(p(25)), 241),
    ("mother 25, grandmother 1000 wages, marks, dependents", gran(p(25), wages=1000, entry="marks"), 241),
    ("grandmother 45, own child 8, mother 25, baby 1, marks, dependents", gran(p(25), 45, 1, own=8, entry="marks"), 482),
    ("mother 17, marks, dependents", gran(p(17, **S), 40, 1, entry="marks"), 303),
]


def split(for_, older=None, entry="none", on_child=False, support=310, n8=8, n15=15):
    """A parent, a child of 8 and a child of 15 on SSI; the support entered on the parent."""
    F = home(40, n8, older or p(n15, **SSI), support, entry)
    if on_child:
        F["people"]["parent"]["support"] = 0; F["people"]["parent"]["support_for"] = None
        F["people"]["child"]["support"], F["people"]["child"]["support_for"] = support, ["child"]
    elif for_ == "both":
        F["people"]["parent"]["support_for"] = ["child", "older"]
    return F


def partners(a, b, child, entry="none", **k):
    """Two parents of a child on SSI; the younger one is a student with support of the child on SSI entered on him."""
    F = couple(a, b, child, entry=entry, **k)
    F["people"]["child"]["ssi"] = True
    if k.get("support"):
        F["people"]["student"]["support_for"] = ["child"]
    return F


def ssi_child(entry="none", a=33, wages=300, support=500):
    F = home(a, 3, p(19, support=support, **S), entry=entry, wages=wages)
    F["people"]["child"]["ssi"] = True
    return F


def three_kids(on_child=False, entry="none"):
    P = dict(parent=p(40, support=0 if on_child else 300, support_for=None if on_child else ["a"]), a=p(7, parents=["parent"], support=300 if on_child else 0, support_for=["a"] if on_child else None),
             b=p(7, parents=["parent"], ssi=True), older=p(19, parents=["parent"], **S))
    return fam("limit", P, [["parent", "a", "b", "older"]], entry)


LIMITS = [
    ("310 for both children, one on SSI", split("both"), 86),
    ("310 for the child of 8", split("one"), 0),
    ("310 entered on the child of 8", split("one", on_child=True), 0),
    ("parent on SSI, 300, child 8, student 19: for both", None, None),
    ("300 for the child of 7, twin on SSI, student 19", three_kids(), 0),
    ("the same, entered on the child", three_kids(True), 0),
    ("partners 33 with 300 wages and 19 with 500 support, child 3 on SSI", partners(33, 19, 3, support=500), None),
    ("parent 33 with 300 wages, son 19 with 500 support, child 3 on SSI", ssi_child(), 0),
    ("the same, ids", ssi_child("ids"), 0),
]
LIMITS = [r for r in LIMITS if r[1]]
LIMITS[5][1]["people"]["parent"]["wages"] = 300
ALL = [("Step 0", True, False, STEP0), ("Homes", True, False, HOMES), ("Homes with dependents entered", True, True, DEP), ("Limits", True, False, LIMITS)]

# More homes, for the check of the new commit: ids that are missing or name only one parent.
def uncle(entry="ids", wages=0):
    """The father's mother at home; the child's id names only the mother."""
    P = dict(grandmother=p(50), mother=p(25), father=p(26, parents=["grandmother"], wages=wages), child=p(2, parents=["mother", "father"]))
    F = fam("gran", P, [["grandmother"], ["mother", "child"], ["father"]], entry); return F


def note1(both):
    """The student mother of 19 whose child's ids name only the father of 26."""
    P = dict(father=p(26), child=p(2, parents=["father", "mother"]), mother=p(19, student=True))
    return fam("couple", P, [["father", "child"], ["mother"]], "ids" if both else "ids1")


def four():
    P = dict(great=p(75), grandmother=p(50, parents=["great"]), mother=p(25, parents=["grandmother"]), child=p(2, parents=["mother"]))
    return fam("gran", P, [["great", "grandmother", "mother", "child"]], "ids")


def two_sisters():
    P = dict(grandmother=p(50), a=p(25, parents=["grandmother"]), b=p(23, parents=["grandmother"]), child=p(2, parents=["a"]), cousin=p(1, parents=["b"]))
    return fam("gran", P, [["grandmother", "a", "child"], ["b", "cousin"]], "ids")


def minor_and_aunt():
    P = dict(grandmother=p(42), mother=p(17, student=True, parents=["grandmother"]), aunt=p(21, parents=["grandmother"], wages=1000), child=p(1, parents=["mother"]))
    return fam("gran", P, [["grandmother", "mother", "aunt", "child"]], "ids")


def wide(child_wages=0):
    F = gran(p(25), entry="ids:child"); return F


SPLIT19 = three_kids(); SPLIT19["people"]["parent"]["wages"] = 0; SPLIT19["people"]["older"]["benefits"] = 100
SPLIT19C = three_kids(True); SPLIT19C["people"]["older"]["benefits"] = 100
EXTRA = [
    ("More homes", True, False, [
        ("father's mother at home, ids name both parents", uncle("ids"), 303),
        ("the same, the child's id names only the mother", uncle("ids1"), 303),
        ("the same, the father earns 1000", uncle("ids1", 1000), 0),
        ("student mother of 19, ids name only the father", note1(False), 303),
        ("the same, ids name both", note1(True), 303),
        ("great-grandmother, ids", four(), 241),
        ("two sisters, each with a child, ids", two_sisters(), 482),
        ("mother of 17, aunt of 21 with 1000 wages, ids", minor_and_aunt(), 303),
        ("mother of 25, only the child has an id", gran(p(25), entry="ids:child"), 241),
        ("mother of 25, only the mother has an id", gran(p(25), entry="ids:mother"), 241),
        ("grandmother on SSI, mother 25, ids", gran(p(25), entry="ids", ssi=True), 241),
        ("mother of 25 on SSI, support 170, ids", gran(p(25, support=170, **SSI), entry="ids"), 10),
        ("mother of 25 on SSI, support 170.01, ids", gran(p(25, support=170.01, **SSI), entry="ids"), 0),
        ("300 for the child of 7, twin on SSI, student 19 with 100", SPLIT19, 0),
        ("the same, entered on the child", SPLIT19C, 0),
        ("couple of 50 and 25 with a child of 2, no ids", couple(50, 25), 303),
    ]),
    ("More homes for the whole year", True, False, []),
]
EXTRA = EXTRA[:1]
