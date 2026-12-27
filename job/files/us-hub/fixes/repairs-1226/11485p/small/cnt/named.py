"""The families that the list names: entries, the amount on main, on the listed commit, and by hand."""
from families import fam, person as p


def couple(a, b, child=2, returns=1, entry="none", spouse=False, dep=None, **student):
    P = dict(parent=p(a, spouse="student" if spouse else None), student=p(b, student=True, spouse="parent" if spouse else None, **student), child=p(child, parents=["parent", "student"]))
    R = [["parent", "student", "child"]] if returns == 1 else [["parent", "child"], ["student"]]
    return fam("named", P, R, entry, dep=dep)


def home(parent_age, child_age, older, support=0, entry="none", returns=1, **k):
    P = dict(parent=p(parent_age, support=support, support_for=["child"], **k), child=p(child_age, parents=["parent"]), older=older)
    older["parents"] = ["parent"]
    return fam("named", P, [["parent", "child", "older"]] if returns == 1 else [["parent", "child"], ["older"]], entry)


def three(mother, gm_age, child_age, entry="none", returns=1, dep=None):
    mother["parents"] = ["grandmother"]
    if mother["support"]:
        mother["support_for"] = ["child"]
    P = dict(grandmother=p(gm_age), mother=mother, child=p(child_age, parents=["mother"]))
    return fam("named", P, [["grandmother", "mother", "child"]] if returns == 1 else [["grandmother"], ["mother", "child"]], entry, dep=dep)


def father(day, child_with, month="April", entry="none"):
    f = p(19, student=True, wages=510, march=18, day=day)
    P = dict(mother=p(26), father=f, child=p(2, parents=["mother", "father"]))
    R = [["father", "child"], ["mother"]] if child_with == "father" else [["mother", "child"], ["father"]]
    return fam("named", P, R, entry)


SSI = dict(ssi=True)
# (text, family, main, listed commit, by hand)
A = [
    ("parents of 26 and 19, two returns, 292.99", couple(26, 19, returns=2, benefits=292.99), 10, 10, 10),
    ("the same, 293.00", couple(26, 19, returns=2, benefits=293), 10, 10, 10),
    ("the same, 293.01", couple(26, 19, returns=2, benefits=293.01), 0, 0, 0),
    ("the same, 250", couple(26, 19, returns=2, benefits=250), 53, 53, 53),
    ("P2-1 one return, 250", couple(26, 19, benefits=250), 53, 241, 53),
    ("P2-1 one return, 310", couple(26, 19, benefits=310), 0, 241, 0),
    ("P2-1 one return, no income", couple(26, 19), 303, 241, 303),
    ("parents of 24 and 19, one return, no income", couple(24, 19), 303, 241, 303),
    ("P2-1 married, 250", couple(26, 19, benefits=250, spouse=True), 53, 53, 53),
    ("P2-1 both marked, 250", couple(26, 19, benefits=250, entry="marks"), 53, 53, 53),
    ("parent 40, child 8, student 19", home(40, 8, p(19, student=True)), 303, 241, 241),
    ("parent 40, child 8, child 15 on SSI, 461.98", home(40, 8, p(15, **SSI), 461.98), 0, 10, None),
    ("the same, 462.00", home(40, 8, p(15, **SSI), 462), 0, 10, None),
    ("the same, 462.02", home(40, 8, p(15, **SSI), 462.02), 0, 0, None),
    ("P3-1 the same, 310 for the child of 8", home(40, 8, p(15, **SSI), 310), 0, 86, 0),
    ("parent 40, children 8 and 10, 100", home(40, 8, p(10), 100), 203, 203, 203),
    ("P2-4 marked father, day 13, April", father(13, "mother", entry="marks"), 0, 0, 0),
    ("P2-4 father unmarked, child on his return, day 13, April", father(13, "father"), 0, 303, 0),
    ("the same, day 1", father(1, "father"), 0, 0, 0),
    ("P2-2 mother of 18 on SSI, 300", three(p(18, support=300, **SSI), 45, 2), 0, 241, 0),
    ("P2-3 student mother 19, baby 1, 300", three(p(19, student=True, support=300), 45, 1), 0, 241, 0),
    ("P2-3 the same, marked", three(p(19, student=True, support=300), 45, 1, entry="marks"), 0, 0, 0),
    ("P2-3 the same, 310 in survivor benefits", three(p(19, student=True, benefits=310), 45, 1), 0, 241, 0),
    ("P2-3 the same, no income", three(p(19, student=True), 45, 1), 303, 241, 241),
]
B = [
    ("P2-2 mother of 25 on SSI, dependent, 300", three(p(25, support=300, **SSI), 50, 2), 0, 241, 0),
    ("P2-2 the same, disabled", three(p(25, support=300, disabled=True, **SSI), 50, 2), 0, 241, 0),
    ("P2-2 the same, marked", three(p(25, support=300, **SSI), 50, 2, entry="marks"), 0, 0, 0),
    ("P2-2 daughter of 20 on SSI, dependent, 300", home(45, 8, p(20, support=300, **SSI)), 0, 241, 241),
    ("P2-2 the same with ids", home(45, 8, p(20, support=300, **SSI), entry="ids"), 0, 241, 241),
]
