"""Made-up homes for policyengine-us#13597. Ordinary homes first, then homes of three kinds drawn about as often as in the Census Bureau's surveys. Wages are shares of the poverty guideline, turned into whole dollars for each state and year."""
import random

GUIDE = {("MT", 2015): (11770, 4160), ("MT", 2016): (11880, 4140), ("MT", 2025): (15650, 5500), ("MT", 2026): (15960, 5680), ("OH", 2026): (15960, 5680), ("HI", 2015): (13550, 4780), ("HI", 2016): (13670, 4760)}
PARENT = {"MT": 0.29, "HI": 1.10}


def line(state, year, size):
    first, more = GUIDE[state, year]
    return first + more * (size - 1)


def person(age, unit, role="HEAD", pay=0.0, parents=(), spouse=None, legal=True):
    return dict(age=age, unit=unit, role=role, pay=pay, parents=tuple(parents), spouse=spouse, legal=legal)


ORDINARY = ("one person", "one parent", "married parents", "unmarried parents, one return with the children", "unmarried parents, a child on each return", "three generations on one return", "grandparent and a grown daughter with a child", "parent and a grown child on their own return", "two sisters, each with a child", "roommates")


def ordinary(r, n):
    """pay is a share of the guideline for one person."""
    k = ORDINARY[n % len(ORDINARY)]
    pay = lambda: r.choice([0, r.uniform(0.05, 0.5), r.uniform(0.3, 1.3), r.uniform(1.3, 4), r.uniform(1.3, 4)])
    kid = lambda u, ps, lo=0, hi=17: person(r.randint(lo, hi), u, "DEPENDENT", 0, ps, legal=r.random() > 0.08)
    if k == "one person":
        p = [person(r.randint(20, 63), 0, pay=pay())]
    elif k == "one parent":
        p = [person(r.randint(24, 50), 0, pay=pay())] + [kid(0, [0]) for _ in range(r.randint(1, 3))]
    elif k == "married parents":
        p = [person(r.randint(26, 50), 0, pay=pay(), spouse=1), person(r.randint(26, 50), 0, "SPOUSE", r.choice([0, 0, 0.6, 1.5]), spouse=0)] + [kid(0, [0, 1]) for _ in range(r.randint(1, 3))]
    elif k.startswith("unmarried parents, one"):
        p = [person(r.randint(24, 50), 0, pay=pay()), person(r.randint(24, 50), 1, pay=pay())] + [kid(0, [0, 1]) for _ in range(r.randint(1, 2))]
    elif k.startswith("unmarried parents, a child"):
        p = [person(r.randint(28, 50), 0, pay=pay()), person(r.randint(28, 50), 1, pay=pay()), kid(0, [0, 1]), kid(1, [0, 1])]
    elif k == "three generations on one return":
        p = [person(r.randint(50, 62), 0, pay=pay()), person(r.randint(20, 28), 0, "DEPENDENT", 0, [0]), kid(0, [1], 0, 4)]
    elif k.startswith("grandparent"):
        age = r.randint(42, 62); own = r.random() < 0.5
        p = [person(age, 0, pay=pay()), person(r.randint(20, min(age - 17, 40)), 1, pay=pay(), parents=[0]), kid(1, [1], 0, 6)] + ([kid(0, [0], 8, 17)] if own else [])
    elif k.startswith("parent and a grown"):
        p = [person(r.randint(42, 62), 0, pay=pay()), person(r.randint(19, 25), 1, pay=pay(), parents=[0])] + ([kid(0, [0], 8, 17)] if r.random() < 0.6 else [])
    elif k.startswith("two sisters"):
        p = [person(r.randint(24, 48), 0, pay=pay()), person(r.randint(24, 48), 1, pay=pay()), kid(0, [0]), kid(1, [1])]
    else:
        p = [person(r.randint(20, 60), u, pay=pay()) for u in range(r.randint(2, 3))]
    return "ordinary: " + k, p


# Census surveys of March 2023 to 2026, homes with a child on each of the two returns: 241 with a shared child (in 65 all children are both's; in 15 of the
# 241 the count fits the possible grown children), 260 with a grandparent (22 with a gap that is too small), 51 with a grown child beside a niece or nephew (5).
MIX = [("shared child", 241), ("grandparent", 260), ("grown child beside a niece", 51)]


def drawn(r, k):
    low = lambda: r.choice([0, r.uniform(0.02, 0.34), r.uniform(0.02, 0.34), r.uniform(0.3, 1.2)])
    a_age = r.randint(34, 60)
    legal_x = r.random() > 0.65; legal_y = r.random() > 0.1
    x_age, y_age = r.randint(6, 17), r.randint(0, 17)
    if k == "shared child":
        both = r.random() < 65 / 241
        far = r.random() < 9 / 241
        b_age = max(18, a_age - (r.randint(15, 20) if far else r.randint(-6, 10)))
        p = [person(a_age, 0, pay=low()), person(x_age, 0, "DEPENDENT", 0, [0, 2] if both else [0], legal=legal_x), person(b_age, 1, pay=low()), person(y_age, 1, "DEPENDENT", 0, [2, 0], legal=legal_y)]
        if r.random() < 14 / 241:
            p.append(person(r.randint(19, max(19, a_age - 15)), 2, pay=r.uniform(0.5, 2)))   # a younger relative with their own return
            k += ", a younger relative at home"
        elif far:
            k += ", the other parent 15 or more years younger"
    elif k == "grandparent":
        a_age = r.randint(40, 63); gap = r.randint(12, 14) if r.random() < 22 / 260 else r.randint(16, min(35, a_age - 18))
        p = [person(a_age, 0, pay=low()), person(x_age, 0, "DEPENDENT", 0, [0], legal=legal_x), person(a_age - gap, 1, pay=low(), parents=[0]), person(min(y_age, max(0, a_age - gap - 15)), 1, "DEPENDENT", 0, [2], legal=legal_y)]
        if gap < 15:
            k += ", less than 15 years apart"
    else:
        a_age = r.randint(40, 63); gap = r.randint(12, 14) if r.random() < 5 / 51 else r.randint(16, min(35, a_age - 19))
        p = [person(a_age, 0, pay=low()), person(x_age, 0, "DEPENDENT", 0, [0], legal=legal_x), person(r.randint(a_age - 9, a_age + 6), 1, pay=low()), person(y_age, 1, "DEPENDENT", 0, [2], legal=legal_y), person(a_age - gap, 2, pay=r.uniform(0.5, 2), parents=[0])]
        if gap < 15:
            k += ", less than 15 years apart"
    return k, p


def dollars(people, state, year):
    base = line(state, year, 1)
    return [{**q, "wages": int(q["pay"] * base)} for q in people]


WAYS = ("ids", "one id", "counts", "none")
MORE = ("same id twice", "one id, grown children named")


def all_homes():
    r, out = random.Random(135970), []
    add = lambda n, y, s, k, g, w, p: out.append(dict(id=len(out), home=n, year=y, state=s, kind=k, group=g, way=w, people=dollars(p, s, y)))
    for n in range(500):
        k, p = ordinary(r, n)
        for state, year in ([("MT", 2025), ("MT", 2026)] if n < 380 else [("HI", 2015), ("HI", 2016)] if n < 460 else [("OH", 2026)]):
            for way in WAYS:
                add(n, year, state, k, "ordinary", way, p)
    n = 1000
    for kind, count in MIX:
        for _ in range(count):
            k, p = drawn(r, kind)
            for state, year in (("MT", 2025), ("MT", 2026), ("HI", 2015), ("HI", 2016)):
                for way in WAYS + MORE:
                    add(n, year, state, k, "drawn", way, p)
            n += 1
    return out
