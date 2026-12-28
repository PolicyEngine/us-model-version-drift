"""Made-up homes and a hand rule for SNAP a year. Nothing here imports the model."""
import math, random

STATES = ("AR", "WI", "TX", "TN", "OH", "GA", "FL", "IN", "MO", "NC")
MAX = {2025: (292, 536, 768, 975), 2026: (298, 546, 785, 994), 2027: (306, 562, 808, 1023)}   # by fiscal year
DED = {2025: (204, 204, 204, 217), 2026: (209, 209, 209, 223), 2027: (217, 217, 217, 229)}
LEAST = {2025: 23, 2026: 24, 2027: 24}   # one and two people


def fiscal(year, month):
    return year + (month >= 10)


def allotment(size, cash, wages, year, month):
    """SNAP for a month: the maximum less 30 percent of income after the standard deduction and 20 percent of wages; no housing costs."""
    if not size:
        return 0
    f = fiscal(year, month); net = max(cash + 0.8 * wages - DED[f][size - 1], 0)
    amount = MAX[f][size - 1] - math.ceil(round(0.3 * net, 6))
    return max(amount, LEAST[f] if size <= 2 else 0)


def limit_applies(home, year, month):
    """Whether SNAP's time limit covers an adult without work in this home: no child under 14 (under 18 before the law of July 2025, which the model applies from August 2025). Wisconsin's first county had a waiver to September 2025."""
    if home["state"] == "WI" and (year, month) < (2025, 10):
        return False
    limit = 14 if (year, month) >= (2025, 8) else 18
    return not any(p["age"] < limit for p in home["people"])


def law(home, year, grant):
    """SNAP a year. grant: the family's cash aid a year, as every version of the model gives it."""
    total = 0
    for month in range(1, 13):
        size = wages = 0
        for p in home["people"]:
            r = p["role"]
            if r == "child":
                if p["age"] > 17:
                    return None      # the time limit and the end of the cash aid: not worked out by hand
                inside = True
            elif r == "parent" and p["age"] > 64:
                return None          # SSI: not worked out by hand
            elif r == "parent":     # exempt with cash aid, because she follows its work rule; a student parent on cash aid has the exception, and a student isn't under the time limit
                inside = grant > 0 and not p["nc"] or not p["student"] and not limit_applies(home, year, month)
                if p["student"] and grant <= 0:
                    return None      # care of a child: not this change
            elif r == "student":    # a grown brother or sister in college, outside the cash aid family
                inside = False
            else:                   # an uncle or an adult alone
                inside = not limit_applies(home, year, month)
            if inside:
                size += 1; wages += p["wages"] / 12
            elif p["wages"] and r != "student":
                return None          # a part of the wages would count: not needed here
        if size > 4:
            return None
        total += allotment(size, grant / 12, wages, year, month)
    return total


def person(role, age, ret, student=False, wages=0, hours=0, nc=False, **more):
    return {"role": role, "age": age, "ret": ret, "student": student, "wages": wages, "hours": hours, "nc": nc, "more": more}


def ordinary(year, number, seed):
    """Drawn homes, ordinary ones first. ret: which tax return a person is on."""
    r = random.Random(f"{seed}-{year}"); out = []
    for i in range(number):
        state = r.choice(STATES); child = r.choice((5, 14, 15, 17)); u = r.random(); two = r.random() < 0.3; aid = True
        def parents(student=False, nc=False, wages=True):
            low = max(child + 18, 23)
            a = [person("parent", r.randint(low, max(low + 1, 54)), 0, nc=nc, student=student)]
            if wages and not nc and r.random() < 0.25:
                a[0].update(wages=r.choice((1200, 2400, 3600, 4800)), hours=r.choice((6, 8, 10)))
            return a + ([person("parent", r.randint(low, max(low + 1, 56)), 0)] if two else [])
        kids = lambda: [person("child", child, 0)] + ([person("child", r.randint(child, 17), 0)] if not two and r.random() < 0.35 else [])
        if u < 0.36:
            kind, people = "cash aid", parents() + kids()
        elif u < 0.66:
            own = r.random() < 0.5
            s = person("student", r.randint(18, 21), 1 if own else 0, student=True)
            if own and r.random() < 0.3: s.update(wages=r.choice((3000, 6000, 9000, 15000, 18000)), hours=12)
            kind, people = "cash aid, grown student", parents() + kids() + [s]
        elif u < 0.74:
            two = False; kind, people = "cash aid, student parent", parents(student=True) + kids()
        elif u < 0.86:
            aid = False; s = [person("student", 19, 1, student=True)] if r.random() < 0.3 else []
            kind, people = "no cash aid", parents(wages=False) + kids() + s
        elif u < 0.90:
            kind, people = "adult alone", [person("adult", r.randint(25, 54), 0)]
        elif u < 0.95:
            kind, people = "cash aid, uncle", parents(wages=False) + kids() + [person("uncle", r.randint(25, 54), 1)]
        else:
            kind, people = "cash aid, noncompliance entered", parents(nc=True, wages=False) + kids()
        out.append({"id": f"{kind[:1]}{i}", "kind": kind, "state": state, "aid": aid, "people": people})
    return out


def with_ids(homes):
    """The same homes with everybody's id entered: the parents are the adults of role parent; with one parent, the other one lives elsewhere (id 900 more)."""
    out = []
    for n, h in enumerate(homes):
        q = [dict(p, more=dict(p["more"])) for p in h["people"]]; base = 10 * (n + 1)
        ids = [base + i for i in range(len(q))]; par = [i for p, i in zip(q, ids) if p["role"] == "parent"]
        for p, i in zip(q, ids):
            p["more"]["person_id"] = i
            if p["role"] in ("child", "student") and par:
                p["more"].update(parent_1_id=par[0], parent_2_id=par[1] if len(par) > 1 else base + 900_000)
        out.append(dict(h, people=q, id=h["id"] + "i"))
    return out


def named(year):
    """One home for each side of each limit; Arkansas, no wages."""
    P, C, S = (lambda a, **k: person("parent", a, 0, **k)), (lambda a, **k: person("child", a, 0, **k)), (lambda a, ret=1, **k: person("student", a, ret, student=True, **k))
    H = lambda name, *people, aid=True, state="AR": {"id": name, "kind": "named", "state": state, "aid": aid, "people": list(people)}
    out = [H("the brief's home: parent 43, child 15, student 18 on a separate return", P(43), C(15), S(18)), H("the same without the student", P(43), C(15)),
           H("child of 5", P(43), C(5)), H("Wisconsin: parent, child of 15", P(43), C(15), state="WI"), H("Wisconsin: parent, child of 15, student of 18", P(43), C(15), S(18), state="WI"), H("no cash aid, child of 15", P(43), C(15), aid=False), H("adult without children", person("adult", 43, 0)), H("noncompliance entered", P(43, nc=True), C(15)),
           H("couple, child of 15", P(43), P(45), C(15)), H("couple, one noncompliant", P(43), P(45, nc=True), C(15)), H("uncle beside parent and child of 15", P(43), C(15), person("uncle", 40, 1))]
    out += [H(f"parent, child of {a}", P(43), C(a)) for a in (12, 13, 14, 16, 17)] + [H(f"parent of {a}, child of 15", P(a), C(15)) for a in (32, 54, 55, 59, 60, 64, 65)]
    out += [H("parent, child of 18 in secondary school", P(43), C(18, is_in_secondary_school=True)), H("parent, child of 18 not in school", P(43), C(18)), H("parent, child of 19 in secondary school", P(43), C(19, is_in_secondary_school=True))]
    out += [H(f"student of {a}, child of 13", P(43), C(13), S(a)) for a in (18, 24, 25, 26)]
    father = person("parent", 45, 1, own_children_in_household=1)
    out += [H("unmarried father on his own return, own child entered", P(43, own_children_in_household=1), C(15), father), H("unmarried father, nothing entered", P(43), C(15), person("parent", 45, 1))]
    return out


def tanf_entered(year):
    """Homes whose grant for the year is entered: nothing, a cent, a dollar, 1,200, 3,000."""
    out = []
    for state in ("AR", "OH"):
        for grant in (0, 0.01, 1, 1200, 3000):
            for name, more in (("no student", []), ("student", [person("student", 19, 1, student=True)])):
                for a in (5, 13, 14, 15, 17):
                    out.append({"id": f"{state} {grant} {name} child {a}", "kind": "grant entered", "state": state, "aid": True, "grant": grant, "people": [person("parent", 43, 0), person("child", a, 0)] + more})
    return out


def aunts(year):
    """Arkansas: grandmother, child of 13, student aunt; the member of the cash aid family is entered."""
    out = []
    for aunt_in in (True, False):
        m = {"ar_tea_unit_member": aunt_in}, {"ar_tea_unit_member": True}, {"ar_tea_unit_member": not aunt_in}
        for n, (g, a, c) in enumerate(((57, 29, 13), (61, 24, 12), (55, 33, 10))):
            b = 100 * (n + 1) + 50 * aunt_in
            out.append({"id": f"aunt {'in' if aunt_in else 'out'} {n}", "kind": "aunt", "state": "AR", "aid": True, "people": [
                person("grandmother", g, 0, person_id=b + 1, **m[2]), person("child", c, 0, person_id=b + 2, parent_1_id=b + 8, parent_2_id=b + 9, **m[1]),
                person("aunt", a, 1, student=True, person_id=b + 3, parent_1_id=b + 1, **m[0])], "size": 3 if aunt_in else 2})
    return out


def law_size(size, year, grant):
    return sum(allotment(size, grant / 12, 0, year, m) for m in range(1, 13))
