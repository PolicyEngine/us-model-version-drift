"""homes.py: my own made-up Florida homes for April 2026: what is true, what is entered, and the lawful amounts by my own reading of the rules. No model code, nothing taken from another count."""
import random

FULL = {1: 180, 2: 241, 3: 303, 4: 364, 5: 426, 6: 487, 7: 549, 8: 610, 9: 671}   # 414.095(10), over $50 of shelter
NIL = {1: 95, 2: 158, 3: 198, 4: 254, 5: 289, 6: 346, 7: 392, 8: 438, 9: 485}      # no shelter
CNS = {1: 1330, 2: 1804, 3: 2277, 4: 2750, 5: 3224, 6: 3697, 7: 4170}
WAGE = [60, 90, 150, 200, 240, 290, 331, 360, 450, 600, 900, 1200]
MONEY = [25, 45, 62, 90, 110, 140, 185, 210, 235, 241, 255, 303, 330, 420]


def person(age, **k):
    d = dict(age=age, student=False, ssi=False, wages=0, benefits=0, benefits_for=None, support=0, support_for=None, parents=[], spouse=None, turns=None, preg=False)
    d.update(k); return d


def minor(q):
    if q["spouse"]: return False
    lim = 19 if q["student"] else 18
    if q["turns"]: return q["turns"] != 1        # the birthday at the limit is this month
    return q["age"] < lim


def lawful(H, teen_tier=True):
    """Every amount the rules allow for the whole home. teen_tier: a teen parent who heads a group in a relative's home gets the standard without shelter (65A-4.220(2)(a), DCF 1420.0601)."""
    P = H["people"]; kids = {n: [c for c in P if n in P[c]["parents"]] for n in P}; mino = {n for n in P if minor(P[n])}
    heads = {n for n in mino if kids[n] and not P[n]["parents"]}; child = mino - heads
    seen, parts = set(), []
    for c in sorted(child):
        if c in seen: continue
        part, todo = set(), [c]
        while todo:
            n = todo.pop()
            if n in part: continue
            part.add(n)
            if n in child: todo += P[n]["parents"]
            todo += [k for k in kids[n] if k in child]
        seen |= part; parts.append(part)
    lone = [x for x in parts if len(x) == 1 and not P[next(iter(x))]["parents"]]; parts = [x for x in parts if x not in lone]
    if lone: parts.append(set().union(*lone))
    std = NIL if H["rent"] is None else FULL

    def pay(group, table, deemed=0):
        g = {n for n in group if not P[n]["ssi"]}
        if not g: return 0
        got = deemed
        for n, q in P.items():
            if q["benefits"] and (q["benefits_for"] or n) in g: got += q["benefits"]
            if q["support"] and q["support_for"] in g: got += q["support"]
        w = [P[n]["wages"] for n in g if P[n]["wages"] and not (n in child and P[n]["student"])]
        s = table[len(g)]; test = sum(max(x - 90, 0) for x in w) + got
        net = sum(max(x - 200, 0) / 2 for x in w) + got if test < s else test
        a = int(s - net + 1e-9) if s > net else 0
        return a if a >= 10 else 0
    total = [0]
    for part in parts:
        grown = [n for n in part if n not in child]
        opts = []
        if not any(P[c]["parents"] for c in part if c in child):       # nobody's parent is here: a relative may join or stay out
            rel = [n for n in P if n not in mino and not P[n]["ssi"] and H["rel"].get(n)]
            opts.append(pay(part, std)); opts += [pay(part | {r}, std) for r in rel]
            if len(P) == len(part): opts = [0]
        elif grown and all(n in heads for n in grown) and teen_tier and any(H["rel"].get(n) == "relative" for n in P if n not in part and n not in mino):
            opts.append(pay(part, NIL))                                 # a teen parent in a relative's home
        else:
            base = pay(part, std); opts.append(base)
            for t in [n for n in part if n in child and kids[n]]:       # a minor parent beside her own parent
                hers = {t, *kids[t]} | {q for k in kids[t] for q in P[k]["parents"]}
                without = part - (hers - {t}); opts.append(pay(without, std))    # her child, and then the child's other parent, are optional (DCF 2220.0404.04)
                if not base or P[t]["ssi"]:
                    old = [q for q in P[t]["parents"] if not P[q]["ssi"]]; more = [c for c in part if c in child and c not in hers and not P[c]["ssi"] and set(P[c]["parents"]) & set(old)]
                    d = max(0, sum(max(P[q]["wages"] - 90, 0) + (P[q]["benefits"] if not P[q]["benefits_for"] else 0) for q in old) - CNS[len(old) + len(more)]) if old else 0
                    mine = pay(hers, NIL, d); rest = part - hers
                    opts.append(mine + (pay(rest, std) if any(n in child for n in rest) else 0))
        total = [x + y for x in total for y in dict.fromkeys(opts)]
    if not parts:
        total = [pay({n}, std) for n in P if P[n]["preg"]][:1] or [0]
    return sorted({float(x) for x in total})


R = random.Random(20261227); may = lambda x: R.random() < x; pick = R.choice


def money(P, n, carers, w=.25, b=.12, s=.35):
    """Income of one person, and support for a child that a carer or the child itself has in the entries."""
    q = P[n]
    if q["age"] >= 16 and may(w): q["wages"] = pick(WAGE)
    if may(b):
        q["benefits"] = pick(MONEY); kid = [c for c in P if n in P[c]["parents"]]
        q["benefits_for"] = pick(kid) if kid and may(.45) else None
    if carers is not None and may(s):
        who = n if may(.55) else pick(carers)
        if not P[who]["support"]: P[who]["support"] = pick(MONEY); P[who]["support_for"] = n


def close(P, rel, groups, units=None, entry=None):
    rent = max(P, key=lambda n: P[n]["age"]) if may(.85) else None
    return dict(people=P, rel=rel, returns=[r for r in groups if r], units=units, rent=rent, entry=entry or R.choices(["none", "marks", "ids", "ids1", "ids:small", "mark one"], [38, 18, 24, 8, 6, 6])[0], mu=may(.6))


def couple():
    """One or two adults, the second a parent, a brother or sister or a partner, with one to three children."""
    a = R.randint(19, 48); P = dict(ann=person(a, ssi=may(.18))); rel = {"ann": "relative"}; par = ["ann"]; two = may(.65)
    if two:
        b = max(16, a + R.randint(-14, 16)); st = b <= 19 and may(.85); P["bob"] = person(b, student=st, ssi=may(.18)); dad = may(.72)
        rel["bob"] = "relative" if not dad and may(.5) else None
        if dad: par.append("bob")
    for i in range(R.choices([1, 2, 3], [55, 33, 12])[0]):
        top = min(P[x]["age"] for x in par) - 15; P[f"kid{i}"] = person(R.randint(0, max(0, min(top, 17))), ssi=may(.3), parents=list(par))
    for n in list(P): money(P, n, par if n.startswith("kid") else None, w=.35 if n == "bob" else .2)
    if two and "bob" in par and may(.3): P["ann"]["spouse"], P["bob"]["spouse"] = "bob", "ann"
    n = list(P); return close(P, rel, [n] if may(.6) or not two else [[x for x in n if x != "bob"], ["bob"]] if may(.7) else [["ann"], n[1:]])


def teen():
    """A student parent of 16 to 18 beside the other parent, a sister, an own parent or two of them."""
    t = pick([16, 17, 18, 18]); st = may(.88); P = {}; rel = {}; what = pick(["partner", "partner", "partner", "sister", "mother", "mother", "both", "alone"])
    if what in ("mother", "both"): P["gran"] = person(t + R.randint(16, 30), ssi=may(.25)); rel["gran"] = "relative"
    if what in ("partner", "both"): P["mate"] = person(max(16, t + R.randint(-1, 14)), ssi=may(.12)); P["mate"]["student"] = P["mate"]["age"] <= 19 and may(.8)
    if what == "sister": P["sis"] = person(max(19, t + R.randint(1, 14)), ssi=may(.08)); rel["sis"] = "relative"
    P["teen"] = person(t, student=st, ssi=may(.22), parents=["gran"] if "gran" in P else []); par = ["teen"] + (["mate"] if "mate" in P else [])
    for i in range(1 + may(.22)): P[f"kid{i}"] = person(R.randint(0, t - 14), ssi=may(.42), parents=list(par))
    if "gran" in P and may(.25): P["own"] = person(R.randint(3, 16), parents=["gran"], ssi=may(.15))
    for n in list(P): money(P, n, par if n.startswith("kid") else None, w=.45 if n == "teen" else .2)
    n = list(P); first = n[0]
    return close(P, rel, [n] if may(.55) or first == "teen" else [[first], [x for x in n if x != first]] if may(.7) else [[x for x in n if x != "teen"], ["teen"]])


def three():
    """A grandmother, a grown mother and her child, with or without an uncle, a father or an own child of the grandmother."""
    m = R.randint(19, 32); P = dict(gran=person(m + R.randint(15, 32), ssi=may(.25))); rel = {"gran": "relative"}
    P["mum"] = person(m, student=m == 19 and may(.7), ssi=may(.3), parents=["gran"]); par = ["mum"]
    if may(.2): P["dad"] = person(max(19, m + R.randint(-4, 9)), ssi=may(.1)); par.append("dad")
    if may(.2): P["uncle"] = person(R.randint(19, 30), ssi=may(.3), parents=["gran"]); P["uncle"]["student"] = P["uncle"]["age"] == 19; rel["uncle"] = "relative"
    if may(.2): P["own"] = person(R.randint(3, 17), parents=["gran"], ssi=may(.15))
    for i in range(1 + may(.3)): P[f"kid{i}"] = person(R.randint(0, max(0, min(m - 16, 12))), ssi=may(.22), parents=list(par))
    for n in list(P): money(P, n, par + ["gran"] if n.startswith("kid") else None, w=.2)
    n = list(P); her = [x for x in n if x in ("mum", "dad") or x.startswith("kid")]
    return close(P, rel, [n] if may(.5) else [[x for x in n if x not in her], her])


def older():
    """A parent or two with a small child and an older one: a student of 19, or a grown child."""
    a = R.randint(36, 58); P = dict(ann=person(a, ssi=may(.2))); rel = {"ann": "relative"}; par = ["ann"]
    if may(.35): P["bob"] = person(a + R.randint(-10, 9), ssi=may(.12)); par.append("bob")
    g = pick([19, 19, 19, 20, 21, 23]); P["old"] = person(g, student=g == 19 and may(.85), ssi=may(.4), parents=list(par)); rel["old"] = "relative"
    for i in range(1 + may(.35)): P[f"kid{i}"] = person(R.randint(0, 17), ssi=may(.22), parents=list(par))
    for n in list(P): money(P, n, par if n.startswith("kid") else None, w=.3 if n == "old" else .15)
    if P["old"]["student"] or P["old"]["ssi"]:
        if may(.25) and not P["old"]["support"]: P["old"]["support"] = pick(MONEY); P["old"]["support_for"] = "old"
    n = list(P); return close(P, rel, [n] if may(.6) else [[x for x in n if x != "old"], ["old"]])


def birthday():
    """A child who turns 18, or 19 in school, this month, beside a mother who may be in the ninth month."""
    a = R.randint(36, 50); P = dict(ann=person(a, ssi=may(.08), preg=may(.7))); rel = {"ann": "relative"}; par = ["ann"]
    if may(.6):
        P["bob"] = person(a + R.randint(-8, 14), ssi=may(.4))
        if may(.6): par.append("bob")
    st = may(.4); P["kid0"] = person(19 if st else 18, student=st, turns=pick([1, 2, 9, 17, 28]), ssi=may(.12), parents=list(par))
    if may(.2): P["kid1"] = person(R.randint(1, 16), ssi=may(.25), parents=list(par))
    for n in list(P): money(P, n, par if n.startswith("kid") else None, w=.18, b=.08, s=.45)
    if "bob" in par and may(.35): P["ann"]["spouse"], P["bob"]["spouse"] = "bob", "ann"
    n = list(P); return close(P, rel, [n] if may(.6) or "bob" not in P else [[x for x in n if x != "bob"], ["bob"]])


def split():
    """One home in two SPM units: two or more children, or a young mother with her child, in a unit without an adult."""
    H = couple() if may(.75) else teen(); P = H["people"]; small = [n for n in P if n.startswith("kid") or n == "own"]
    if "teen" in P and may(.6): small.append("teen")
    rest = [n for n in P if n not in small]
    if not rest or not small: return split()
    if len(small) > 2 and may(.3): rest.append(small.pop())
    H["units"] = [rest, small]; H["rent"] = pick([rest[0], small[0], small[0], None]); return H


KINDS = dict(couple=(couple, 5200), teen=(teen, 5200), three=(three, 3200), older=(older, 3000), birthday=(birthday, 2400), split=(split, 2000))


def fits(H):
    P = H["people"]; own = {x for q in P.values() for x in q["parents"]}
    if any(minor(q) and not q["parents"] and n not in own for n, q in P.items()): return False      # a minor relative without a parent here: not part of this count
    return any(minor(q) for q in P.values()) and len(P) > 1 and all(P[x]["age"] - q["age"] >= 13 for q in P.values() for x in q["parents"])


def draw(scale=1):
    out = []
    for name, (make, n) in KINDS.items():
        k = 0
        while k < n * scale:
            H = make()
            if fits(H): H["kind"] = name; H["law"] = lawful(H); H["law1"] = lawful(H, False); out.append(H); k += 1
    return out


def situation(rows):
    people, m, t, s, h = {}, {}, {}, {}, {}
    for k, H in rows:
        P, e_, nm = H["people"], H["entry"], lambda n: f"p{k}_{n}"; ids = {n: i + 1 for i, n in enumerate(P)}; done = set(); marked = False
        for n, q in P.items():
            e = {"age": {"2026": q["age"] - (1 if q["turns"] else 0)}}
            if n == H["rent"]: e["pre_subsidy_rent"] = {"2026": 9600}
            if q["student"]: e["is_in_secondary_school"] = {"2026": True}; e["is_full_time_student"] = {"2026": True}
            if q["ssi"]: e["ssi"] = {"2026-04": 400}
            if q["wages"]: e["employment_income_before_lsr"] = {"2026": q["wages"] * 12}
            if q["benefits"]: e["survivor_benefits"] = {"2026": q["benefits"] * 12}
            if q["support"]: e["child_support_received"] = {"2026": q["support"] * 12}
            if q["turns"]: e["monthly_age"] = {"2026-03": q["age"] - 1, "2026-04": q["age"]}; e["social_security_birth_day"] = {"2026": q["turns"]}
            if q["preg"]: e["is_pregnant"] = {"2026": True}; e["current_pregnancy_month"] = {"2026-04": 9}
            own = sum(n in x["parents"] for x in P.values())
            if "inside" in H: e["fl_tca_is_in_filing_unit"] = {"2026-04": H["inside"][n]}
            if own and (e_ == "marks" or e_ == "marks:" + n or (e_ == "mark one" and not marked)): e["own_children_in_household"] = {"2026": own}; marked = True
            if e_.startswith("ids"):
                e["person_id"] = {"2026": ids[n]}
                if e_ != "ids:small" or n.startswith("kid"):
                    for i, x in enumerate(q["parents"][:1 if e_ == "ids1" else 2]): e[f"parent_{i + 1}_id"] = {"2026": ids[x]}
            people[nm(n)] = e
            if n not in done:
                pair = [n] + ([q["spouse"]] if q["spouse"] else []); done |= set(pair); m[f"m{k}_{n}"] = {"members": [nm(x) for x in pair]}
        for j, r in enumerate(H["returns"]): t[f"t{k}_{j}"] = {"members": [nm(x) for x in r]}
        for j, r in enumerate(H["units"] or [list(P)]): s[f"s{k}_{j}"] = {"members": [nm(x) for x in r]}
        h[f"h{k}"] = {"members": [nm(x) for x in P], "state_code": {"2026": "FL"}}
    out = {"people": people, "tax_units": t, "spm_units": s, "households": h}
    if rows[0][1]["mu"]: out["marital_units"] = m
    return out


def short(H):
    P = H["people"]; f = lambda n, q: n + "(" + " ".join(str(x) for x in [q["age"], "pupil" if q["student"] else "", "ssi" if q["ssi"] else "", f"w{q['wages']}" if q["wages"] else "", f"b{q['benefits']}->{q['benefits_for'] or n}" if q["benefits"] else "", f"s{q['support']}->{q['support_for']}" if q["support"] else "", f"day{q['turns']}" if q["turns"] else "", "preg" if q["preg"] else "", "m" if q["spouse"] else "", "of " + "+".join(q["parents"]) if q["parents"] else ""] if x) + ")"
    return " ".join(f(n, q) for n, q in P.items()) + f" | {H['entry']} mu{int(H['mu'])} rent={H['rent']} returns={H['returns']}" + (f" units={H['units']}" if H["units"] else "")


if __name__ == "__main__":
    import collections
    H = draw(.05); print(len(H), collections.Counter(h["kind"] for h in H), sum(h["law"] != h["law1"] for h in H))
    for h in H[::60]: print(h["law"], h["law1"], short(h))
