"""Made-up homes for the support rules, and the lawful amounts in exact fractions, worked out without the model.

All amounts are whole dollars a month. Sources: 20 CFR 416.1124(c)(11), 416.1160 to 416.1166, 416.1856, POMS SI 00830.420,
SI 01320.145, 441 IAC 177.2 and 177.8 with manual 6-B, He-W 652.03(f)."""
import random
from fractions import Fraction as Q

SEED = 132800
RATE = {2026: (994, 1_491), 2027: (1_029, None)}  # benefit rates: one person, a couple
THIRD = Q(1, 3)


def after_support(parent, wages=None):
    """SI 01320.145 C.3: support comes off unearned income first, then off earnings, and takes no more than the payer's own."""
    unearned = parent["pension"] + max(0, parent["rent"])
    earned = parent["wages"] if wages is None else wages
    paid = parent["pays"] + parent.get("court_alimony", 0)
    first = min(paid, unearned)
    return unearned - first, earned - min(paid - first, earned)


def deemed(parents, allocations, rate, wages=None):
    """416.1165(b) to (d): what the parents have left for the eligible children."""
    one, couple = RATE[rate]
    parts = [after_support(p, None if wages is None else wages[i]) for i, p in enumerate(parents)]
    unearned, earned = sum(p[0] for p in parts), sum(p[1] for p in parts)
    left = max(0, allocations - unearned)
    unearned, earned = max(0, unearned - allocations), max(0, earned - left)
    general = min(20, unearned)
    countable = unearned - general + max(Q(0), Q(earned - (20 - general) - 65) / 2)
    return max(Q(0), countable - (couple if len(parents) == 2 else one))


def shares(total, limits):
    """416.1165(e): an only child gets all of it. Otherwise equal shares, and what would push a child past zero payment goes to the others."""
    if len(limits) == 1:
        return [Q(total)]
    got, left, open_ = [Q(0)] * len(limits), Q(total), set(range(len(limits)))
    while open_ and left > 0:
        each = left / len(open_)
        full = [i for i in open_ if limits[i] - got[i] <= each]
        if not full:
            for i in open_:
                got[i] += each
            return got
        for i in full:
            left -= limits[i] - got[i]
            got[i] = limits[i]
            open_.discard(i)
    return got


def counted_support(child):
    """The part of the child's support that counts: two-thirds of an absent parent's, all of a resident parent's."""
    return child["from_absent"] * (1 - THIRD) + child["from_home"]


def ssi_year(home, year=2026):
    """Yearly SSI and countable income of each disabled child under 18, by month where wages change."""
    one = RATE[year][0]
    kids = [c for c in home["children"] if c["disabled"]]
    allocations = sum(max(Q(0), Q(one, 2) - c["from_absent"] - c["from_home"]) for c in home["children"] if not c["disabled"])
    paid, countable = [Q(0)] * len(kids), [Q(0)] * len(kids)
    for month in range(12):
        wages = [p["wages"] if "later" not in p else p["wages"] if month < p["change"] else p["later"] for p in home["parents"]]
        own = [counted_support(c) for c in kids]
        limits = [max(Q(0), one + 20 - u) for u in own]
        for i, d in enumerate(shares(deemed(home["parents"], allocations, year, wages), limits)):
            income = max(Q(0), own[i] + d - 20)
            countable[i] += income
            paid[i] += max(Q(0), one - income)
    return paid, countable


def parent(r, low, high):
    p = dict(wages=r.randrange(low, high), pension=0, rent=0, pays=0)
    if r.random() < 0.35:
        p["pension"] = r.randrange(50, 1_200)
    if r.random() < 0.4:
        p["rent"] = r.randrange(-900, 700)
    return p


def child(r, disabled, support=0):
    return dict(age=r.randrange(1, 17), disabled=disabled, from_absent=support, from_home=0)


def general(r, state, one_disabled):
    """Random parents, children and support. A payer at home pays for this child or for a child elsewhere."""
    two = r.random() < 0.45
    parents = [parent(r, 1_200, 5_200)] + ([parent(r, 0, 2_500)] if two else [])
    children = [child(r, True)]
    if not one_disabled and r.random() < 0.3:
        children.append(child(r, True))
    if r.random() < 0.35:
        children.append(child(r, False))
    for c in children:
        if r.random() < 0.5:
            c["from_absent"] = r.randrange(40, 1_100)
    kind = "one parent"
    if two:
        kind = "two parents"
    if r.random() < 0.45:
        payer = r.choice(parents)
        payer["pays"] = r.randrange(40, 900)
        if two and r.random() < 0.3:  # the payer lives here and pays the other parent for the first child
            children[0]["from_home"] = payer["pays"]
    if r.random() < 0.05:
        parents[0]["court_alimony"] = r.randrange(50, 600)
        kind += ", court-ordered alimony"
    elif two and any(p["pays"] for p in parents) and any(c["from_absent"] + c["from_home"] for c in children if c["disabled"]):
        kind += ", support paid and received"
    return dict(kind=kind, state=state, parents=parents, children=children)


def student(r):
    """A student of 18 to 21 with a parent. Who pays isn't an entry; ids and a parent's own support entry are."""
    amount = r.randrange(40, 1_500)
    form = r.choice(["one id, absent parent pays", "one id, parent at home pays", "absent parent's id entered, absent parent pays",
                     "absent parent's id entered, parent at home pays and enters it", "absent parent's id entered, parent at home pays, not entered",
                     "both parents at home, one pays"])
    home = form.count("at home") > 0
    return dict(kind="student: " + form, state="KS", age=r.randrange(18, 22), amount=amount, form=form, counted=Q(amount) if home else amount * (1 - THIRD))


def homes():
    r = random.Random(SEED)
    out = [general(r, "KS", False) for _ in range(2_600)]
    out += [dict(general(r, "PA", True), test="optional") for _ in range(1_000)]
    out += [student(r) for _ in range(1_000)]
    for _ in range(600):  # step 2: two or three disabled children in the 209(b) states; main's result is the yardstick
        h = general(r, r.choice(["CT", "IL", "NH", "ND", "HI"]), False)
        if sum(c["disabled"] for c in h["children"]) < 2:
            h["children"].insert(1, child(r, True, r.choice([0, r.randrange(40, 1_100)])))
        h["children"][0]["from_absent"] = r.randrange(300, 1_200)
        out.append(dict(h, kind="209(b) state, " + h["state"], test="medically needy"))
    for _ in range(300):  # step 3: Iowa's in-home care
        c = child(r, True, r.choice([r.randrange(40, 1_500), r.randrange(1_400, 1_600)]))
        out.append(dict(kind="Iowa care", state="IA", test="care", cost=r.randrange(50, 480), parents=[dict(wages=0, pension=0, rent=0, pays=0)], children=[c]))
    for _ in range(300):  # step 4: New Hampshire, two parents, one pays more than that parent earns
        pays = r.randrange(100, 700)
        low = r.randrange(0, 2 * pays)
        parents = [dict(wages=r.randrange(3_000, 5_500), pension=0, rent=0, pays=0), dict(wages=low, pension=0, rent=0, pays=pays)]
        out.append(dict(kind="New Hampshire, support above own wages" if pays > low else "New Hampshire, support within own wages", state="NH", test="blind", parents=parents, children=[child(r, True)]))
    for steady in (True, False):  # step 5: wages that change in the year, and the same homes with steady wages
        for _ in range(400):
            p = dict(parent(r, 1_200, 5_200), rent=0)
            c = child(r, True, r.choice([0, r.randrange(40, 900)]))
            if not c["from_absent"] or r.random() < 0.5:
                p["pays"] = r.randrange(40, 900)
            h = dict(kind="steady wages" if steady else "wages change in the year", state="KS", test="months", parents=[p], children=[c], year=2027)
            if not steady:
                p["later"], p["change"] = r.randrange(0, 5_200), r.randrange(1, 12)
            out.append(h)
    return out


def yearly_wages(p):
    return 12 * p["wages"] if "later" not in p else p["change"] * p["wages"] + (12 - p["change"]) * p["later"]
