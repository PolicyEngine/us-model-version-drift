"""A second set of made-up homes in cents a month, with a lawful SSI amount from the rule's words, written apart from the first count.

20 CFR 416.1124(c)(11), 416.1161(a)(10), 416.1165(b) to (e), 416.1856; POMS SI 00830.420 B.1 and B.3.b, SI 01320.145 C.3. In integer cents and fractions."""
import random
from fractions import Fraction as F

ONE, TWO = 994_00, 1_491_00
STATES = "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()


def lawful(home):
    """Yearly SSI in dollars of each disabled child under 18, or of a student."""
    unearned = earned = 0
    for p in home["parents"]:
        u, e = p["pension"] + max(0, p["rent"]), p["wages"]
        off = min(p["pays"], u)
        unearned += u - off
        earned += e - min(p["pays"] - off, e)
    for c in home["children"]:
        if not c["disabled"]:
            allowance = max(0, TWO - ONE - c["absent"] - c["home"])
            first = min(allowance, unearned)
            unearned -= first
            earned = max(0, earned - (allowance - first))
    twenty = min(2_000, unearned)
    rest = max(F(0), F(earned - (2_000 - twenty) - 6_500, 2))
    pool = max(F(0), unearned - twenty + rest - (TWO if len(home["parents"]) == 2 else ONE))
    kids = [c for c in home["children"] if c["disabled"]]
    if home["kind"].startswith("student"):
        pool = F(0)
    own = [F(2, 3) * c["absent"] + c["home"] for c in kids]
    room = [max(F(0), ONE + 2_000 - o) for o in own]
    # (e)(3): fill the children level by level until the pool is empty or every child is at zero payment.
    share = [F(0)] * len(kids)
    while pool > 0 and any(share[i] < room[i] for i in range(len(kids))):
        open_ = [i for i in range(len(kids)) if share[i] < room[i]]
        step = min(pool / len(open_), min(room[i] - share[i] for i in open_))
        for i in open_:
            share[i] += step
        pool -= step * len(open_)
    return [float(max(F(0), ONE - max(F(0), o + s - 2_000)) * 12 / 100) for o, s in zip(own, share)]


def grown(r, low, high):
    return dict(wages=r.randrange(low, high), pension=r.randrange(1_000, 130_000) if r.random() < .3 else 0, rent=r.randrange(-90_000, 60_000) if r.random() < .35 else 0, pays=0, dividends=0)


def young(r, disabled):
    return dict(age=r.randrange(0, 17), disabled=disabled, blind=False, absent=0, home=0)


def family(r, kind, state, support, disabled):
    parents = [grown(r, 0, 560_000)] + ([grown(r, 0, 300_000)] if r.random() < .45 else [])
    children = [young(r, disabled)]
    while r.random() < .4 and len(children) < 4:
        children.append(young(r, disabled and r.random() < .5))
    if support:
        for c in children:
            if r.random() < .55:
                c["absent"] = r.randrange(2_000, 160_000)
        if r.random() < .4:
            r.choice(parents)["pays"] = r.randrange(2_000, 110_000)
    return dict(kind=kind, state=state, parents=parents, children=children)


def homes():
    r = random.Random(271226)
    out = []
    for _ in range(1_800):
        h = family(r, "SSI", "KS", True, True)
        paid = any(p["pays"] for p in h["parents"])
        got = any(c["absent"] for c in h["children"] if c["disabled"])
        if len(h["parents"]) == 2 and paid and got:
            h["kind"] = "SSI, two parents, support from two sides"
        out.append(h)
    for _ in range(600):
        amount, form = r.randrange(2_000, 160_000), r.choice(["absent parent pays, id entered", "absent parent pays, id not entered", "mother pays and enters it", "mother pays, one id entered", "absent parent pays, id entered, mother pays less for a child elsewhere"])
        c = dict(age=r.randrange(18, 22), disabled=True, blind=False, absent=0, home=0, ids=2 if "id entered," in form + "," and "one id" not in form or "enters" in form else 1)
        m = grown(r, 0, 400_000)
        c["home" if form.startswith("mother") else "absent"] = amount
        if "enters" in form:
            m["pays"] = amount
        if "elsewhere" in form:
            m["pays"] = r.randrange(1_000, amount)
        out.append(dict(kind="student: " + form, state="KS", parents=[m], children=[c]))
    for _ in range(1_500):
        out.append(family(r, "same: no support", r.choice(STATES), False, r.random() < .7))
    for _ in range(500):
        out.append(family(r, "same: support, nobody disabled", r.choice(STATES), True, False))
    for _ in range(800):
        h = family(r, "same: Medicaid in the other 209(b) states", r.choice(["CT", "IL", "NH", "ND", "HI", "MO"]), True, True)
        if len(h["children"]) == 1 and r.random() < .7:
            h["children"].append(young(r, True))
        for c in h["children"]:
            c["blind"] = c["disabled"] and r.random() < .5
        for p in h["parents"]:
            p["dividends"] = r.randrange(1_000, 60_000) if r.random() < .4 else 0
        out.append(h)
    return out
