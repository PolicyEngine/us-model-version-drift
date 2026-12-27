"""Homes that the earlier generators don't draw: somebody besides the parents claims a child or a young parent, a parent in another home claims the child, and mixed homes."""
import random
import homes as H
from law2 import Mine

NAMES = ["unmarried parents, older child claimed by a third person", "mother of 16 to 18 claimed by her parent, an aunt or the father", "child claimed by the parent in another home, lives with father and stepmother", "mixed homes with a third adult"]


def finish(h, r, links, counts=.85, some=False):
    for q in h.p: q.absent = 1 if q.parents and None in q.parents else None
    for u in {q.unit for q in h.p}: h.files.setdefault(u, True); h.flag.setdefault(u, False)
    c = r.random() < counts; from law2 import parents
    for i, q in enumerate(h.p): q.own = sum(i in parents(h, j) and h.together(i, j) for j in range(len(h.p))) if c else 0
    h.links = links
    for q in h.p: q.linked = bool(q.parents) and (links == "all" or (links == "some" and r.random() < .5))
    h.roles = r.random() < .5
    return h


def put(h, i, unit, role, home=0): q = h.p[i]; q.unit, q.role, q.home = unit, role, home


def build(r, k):
    y = r.choice(list(H.FPG)); h = Mine(y, NAMES[k])
    if k == 0:
        f, m = h.add(r.randint(34, 55)), h.add(r.randint(33, 52)); put(h, f, 0, "head"); put(h, m, 1, "head"); h.files[1] = r.random() < .8
        for _ in range(r.choice([1, 1, 2])): a = h.add(r.randint(0, 13)); h.p[a].parents = [f, m]; put(h, a, r.choice([0, 0, 1]) if h.files[1] else 0, "dep")
        b = h.add(r.randint(15, 18)); h.p[b].parents = [f, m]; g = h.add(r.choice([40, 60, 63])); apart = r.random() < .75
        put(h, b, 2, "dep"); put(h, g, 2, "head", int(apart)); h.files[2] = r.random() < .9
        return finish(h, r, r.choice(["all", "all", "none", "some"]))
    if k == 1:
        f, m = h.add(r.randint(18, 30)), h.add(r.randint(16, 18)); c = h.add(r.randint(0, 2)); h.p[c].parents = [f, m]
        put(h, f, 0, "head"); put(h, c, 0, "dep"); who = r.choice(["mother", "aunt", "aunt", "father", "herself"]); h.p[m].parents = [None, None]
        if who in ("mother", "aunt"):
            g = h.add(r.randint(36, 60)); put(h, g, 2, "head", 1); put(h, m, 2, "dep"); h.files[2] = r.random() < .9
            if who == "mother": h.p[m].parents = [g, None]
        else: put(h, m, 0 if who == "father" else 1, "dep" if who == "father" else "head")
        return finish(h, r, r.choice(["all", "all", "none"]))
    if k == 2:
        f, w, x = h.add(r.randint(25, 50)), h.add(r.choice([17, 18, 18, 19, 22, 30])), h.add(r.randint(25, 50)); h.p[f].spouse, h.p[w].spouse = w, f
        put(h, f, 0, "head"); put(h, x, 1, "head", 1); v = r.choice(["parent", "aunt", "own", "joint"] if h.p[w].age < 23 else ["own", "joint"])
        for _ in range(r.choice([1, 1, 2])): c = h.add(r.randint(0, 9)); h.p[c].parents = [f, x]; put(h, c, 1 if r.random() < .7 else 0, "dep")
        h.p[w].parents = [None, None]
        if v in ("parent", "aunt"):
            g = h.add(h.p[w].age + r.randint(20, 32)); put(h, g, 2, "head", 2); put(h, w, 2, "dep"); h.p[w].parents = [g if v == "parent" else None, None]
        else: put(h, w, 0 if v == "joint" else 3, "spouse" if v == "joint" else "head")
        if v != "joint" and r.random() < .9:
            h.flag[0] = True
            if v == "own": h.flag[3] = True
        return finish(h, r, r.choice(["all", "all", "none"]))
    shape = r.choice(["married", "married", "unmarried", "single"]); ages = [17, 18, 18, 19, 20, 22, 25, 32, 41, 55]
    a = h.add(r.choice(ages[1:])); b = None if shape == "single" else h.add(r.choice(ages)); put(h, a, 0, "head"); g = None
    if shape == "married": h.p[a].spouse, h.p[b].spouse = b, a
    if r.random() < .65:
        g = h.add(r.choice([38, 45, 56, 62])); put(h, g, 5, "head", int(r.random() < .6))
        for z in (a, b):
            if z is not None and h.p[z].age < 23 and r.random() < .4: h.p[z].parents = [g, None]; h.p[g].age = max(h.p[g].age, 40)
    if b is not None:
        v = r.random()
        if shape == "married" and v < .4: put(h, b, 0, "spouse")
        elif g is not None and h.p[b].age < 24 and v < .75: put(h, b, 5, "dep")
        elif shape == "unmarried" and v > .85: put(h, b, 0, "dep")
        else: put(h, b, 1, "head")
    for _ in range(r.choices([0, 1, 2, 3], [15, 40, 30, 15])[0]):
        top = min(h.p[a].age, h.p[b].age if b is not None else 99) - 15; age = r.randint(0, max(0, min(top, 21))); v = r.random(); c = h.add(age)
        both = b is not None and top >= age and v < .75; h.p[c].parents = [a, b] if both else [a, None] if h.p[a].age >= age + 15 else [None, None]
        if h.p[c].parents == [None, None] and not age: h.p[c].age = 1
        units = [0, 0, 0] + ([1] if b is not None and h.p[b].unit == 1 and both else []) + ([5, 5] if g is not None else [])
        put(h, c, r.choice(units), "dep")
        if age >= 17 and r.random() < .3: put(h, c, 10 + c, "head")
    for u in {q.unit for q in h.p}: h.files[u] = r.random() < .8; h.flag[u] = False
    if shape == "married" and h.p[b].unit != 0 and r.random() < .85:
        h.flag[0] = True
        if h.p[b].role != "dep": h.flag[h.p[b].unit] = True
    return finish(h, r, r.choice(["all", "all", "none", "some"]))


def draw(n, seed, k):
    r = random.Random(f"{seed} {k}"); hs = []
    while len(hs) < n:
        h = build(r, k); h.set = "my own kinds"; h.group = NAMES[k]
        for _ in range(15):
            if H.money(h, r): hs.append(h); break
    return hs
