"""Second set: more spouses under 19 on separate returns, parents and children in two homes, teen mothers, roles left to the model, would_file entries."""
import random
import homes as H
from homes import *
naive = lambda h, i: (h.p[i].wages > STD[h.y] * 100 or h.p[i].interest > SMALL[h.y] * 100)


def build(r):
    y = r.choice(list(FPG)); h = Home(y, ""); kind = []
    shape = r.choices(["couple", "separate", "unmarried", "single", "grandmother"], [22, 34, 20, 8, 16])[0]
    teen = r.random() < .45; ages = [19, 20, 21, 24, 30, 42, 58]
    a = h.add(r.choice(ages), student=r.random() < .1); b = None
    if shape != "single": b = h.add(r.choice([18, 18, 17] if teen and shape != "grandmother" else ages), student=r.random() < .15)
    if shape in ("couple", "separate"): h.p[a].spouse, h.p[b].spouse = b, a
    if shape == "grandmother": h.p[b].age = r.choice([45, 55, 62]); h.p[a].age = r.choice([16, 17, 18, 18, 19, 24, 30]); h.p[a].parents = [b, None]
    apart = shape in ("separate", "unmarried") and r.random() < .3
    if apart: h.p[b].home = 1; kind.append("two homes")
    if teen and shape != "grandmother": kind.append("teen")
    kids = r.choices([0, 1, 2], [45, 35, 20])[0]
    for _ in range(kids):
        top = min(h.p[a].age, 99 if b is None or shape == "grandmother" else h.p[b].age) - 16
        g = r.randint(0, max(1, min(top, 20))); k = h.add(g, student=g > 17 and r.random() < .7); q = h.p[k]
        v = r.random(); q.parents = [a, b] if shape in ("couple", "separate", "unmarried") and v < .7 else [a, None] if v < .95 else [None, None]
        if apart and r.random() < .5: q.home = 1 if b in q.parents else 0
    for q in h.p: q.absent = 1 if q.parents and None in q.parents else None
    for q in h.p:
        if q.age >= 16 and r.random() < .05: q.preg = 1
    h.p[a].unit, h.p[a].role = 0, "head"; n = 1
    if b is not None:
        v = r.random()
        if shape == "couple": h.p[b].unit, h.p[b].role = 0, "spouse"
        elif shape == "grandmother" and h.p[a].age < 25 and v < .75:
            h.p[b].unit, h.p[b].role, h.p[a].role = 0, "head", "dep"; kind.append("claimed mother")
        else: h.p[b].unit, h.p[b].role = 1, "head"
    for i, q in enumerate(h.p):
        if q.unit is not None: continue
        if q.age >= 18 and r.random() < .2: q.unit, q.role = 10 + i, "head"
        else: q.unit = h.p[r.choice([z for z in (a, a, a, b) if z is not None])].unit
    for w in {q.unit for q in h.p}: h.files[w] = r.random() < .6; h.flag[w] = False
    if shape == "separate" and not apart and r.random() < .85: h.flag[0] = h.flag[1] = True
    if shape == "couple" and r.random() < .3: h.flag[0] = True
    counts = r.random() < .9
    for i, q in enumerate(h.p): q.own = sum(i in h.par(j) and h.together(i, j) for j in range(len(h.p))) if counts else 0
    h.links = r.choices(["none", "all", "some"], [68, 25, 7])[0]
    h.roles = r.random() < .5                                       # False: leave the dependents under 18 to the model
    h.kind = ", ".join([shape] + kind + ([] if counts else ["no child count"]) + ([] if h.links == "none" else [h.links + " links"]))
    return h


def money(h, r):
    keep = H.Home.must
    H.Home.must = lambda s, i: naive(s, i)                          # aim at what a simpler filing test would leave out, then test with the true one
    try: ok = H.money(h, r)
    finally: H.Home.must = keep
    if not ok: return False
    return all(abs(h.law_parts(k)[1] - limit(h.y, g, h.p[k].pct, o)) >= 6 for k in range(len(h.p)) for g in range(1, len(h.p) + 3) for o in (True, False))


def draw(n, seed):
    r = random.Random(seed); hs = []
    while len(hs) < n:
        h = build(r)
        for q in h.p: q.linked = bool(q.parents) and any(j is not None for j in q.parents) and (h.links == "all" or (h.links == "some" and r.random() < .5))
        for _ in range(15):
            if money(h, r): hs.append(h); break
    return hs


def batch(hs, name, out):
    t = H.batch(hs, name, out); base = 0
    for h in hs:                                                    # roles that the model infers by itself
        if not h.roles:
            for i, q in enumerate(h.p):
                line = f"p{base + i}: {{person_id: {base + i + 1}, "
                if q.role != "dep": t = t.replace(line, line.replace("person_id", "@person_id"))
        base += len(h.p)
    rows = []
    for x in t.split("\n"):
        if "@person_id" in x: x = x.replace("@", "").replace("is_tax_unit_dependent: false, ", "").replace(", is_tax_unit_dependent: false", "")
        rows.append(x)
    return "\n".join(rows)
