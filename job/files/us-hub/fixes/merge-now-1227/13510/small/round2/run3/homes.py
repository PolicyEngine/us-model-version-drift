"""Made-up Hawaii homes with a child in care, their entries, and the amount by law from the facts (chapter 17-798.3, sections 2, 9(b)(3), 10(a), 14, 15, Exhibits I and II; plan 3.3.1). Imports nothing of the model.
A person: age, unit (tax return), role H/S/D, mar (marriage), inc (pay a month), hrs (weekly hours in fact), blank (hours not entered), work (works now), stu, dis, dib (disability insurance a month), own, p1, p2 (entries), ct (caretaker in fact), par (one of the two parents in fact)."""
import random
LIMIT = [3632, 4749, 5867, 6985, 8102, 9220]          # Exhibit II, families of 1 to 6
TOPS = [[1198, 1377, 1557, 1737, 1916, 2096, 2276, 2455, 2755, 3632], [1621, 1864, 2107, 2350, 2593, 2836, 3079, 3323, 3728, 4749], [2045, 2351, 2658, 2965, 3272, 3578, 3885, 4192, 4703, 5867],
        [2468, 2838, 3208, 3578, 3948, 4319, 4689, 5059, 5676, 6985], [2891, 3324, 3758, 4191, 4625, 5059, 5492, 5926, 6649, 8102], [3315, 3812, 4309, 4806, 5304, 5801, 6298, 6795, 7624, 9220]]
POOR = {2025: (17990, 6330), 2026: (18360, 6530)}      # poverty guidelines for Hawaii: first person, each further one


def P(age, unit="F", role="H", **k):
    d = dict(age=age, unit=unit, role=role, mar=None, inc=0, hrs=0, blank=False, work=None, stu=False, dis=False, dib=0, own=0, p1=0, p2=0, ct=False, par=False, care=0, fam=None)
    d.update(k); d["work"] = d["hrs"] > 0 if d["work"] is None else d["work"]; return d


def K(age=4, unit="F", care=30, **k): return P(age, unit, "D", care=care, **k)


def law(people, year):
    cts = [p for p in people if p["ct"]]; kids = [p for p in people if p["age"] < 18]; size = len(cts) + len(kids)
    income = sum(round(100 * (p["inc"] + p["dib"])) for p in cts) / 100
    for p in cts:
        if p["work"] or p["stu"]: continue
        if p["dis"] and p["par"] and any(q["par"] and q is not p and (q["work"] or q["stu"]) for q in cts): continue
        return 0.0
    if income > LIMIT[size - 1]: return 0.0
    first, more = POOR[year]; rate = 0 if income <= (first + more * (size - 1)) / 12 else next(i for i, t in enumerate(TOPS[size - 1]) if income <= t) / 100
    hours = [p["hrs"] * 52 / 12 for p in cts if p["work"] and not p["stu"] and p["hrs"] > 0]
    care = min([max(k["care"] for k in kids) * 52 / 12] + hours)
    return round(12 * max((600 if care >= 87 else 334) - rate * income, 0), 2)


def make(name, people, year, **k): return dict(name=name, people=people, law=law(people, year), **k)


def link(people, mode):
    """Entries of a home from the facts. people[0] is the first parent; ids are the places in the list, from 1."""
    pars = [i + 1 for i, p in enumerate(people) if p["par"]]
    for p in people:
        if p["age"] >= 18: continue
        if mode in ("both names", "one parent elsewhere named", "names as in the survey"): p["p1"] = pars[0]; p["p2"] = pars[1] if len(pars) > 1 else 99 if mode != "names as in the survey" else 0
        if mode in ("one name", "one name and count"): p["p1"] = pars[0]
    n = sum(p["age"] < 18 for p in people)
    if mode in ("both names", "one parent elsewhere named", "names as in the survey"):
        for p in people:
            if p["par"]: p["own"] = n + p.get("grown", 0)
            if p.get("elder"): p["own"] = 1
    if mode in ("count of the first parent", "one name and count"): people[0]["own"] = n


def work(r, p, idle, part):
    x = r.random()
    if x < idle: return p
    if x < idle + part: p.update(hrs=r.randint(10, 20)); p.update(inc=50 * round(p["hrs"] * 52 / 12 * r.uniform(15, 30) / 50))
    else: p.update(hrs=r.choice([30, 35, 40, 40, 40, 40]), inc=50 * r.randint(34, 84), blank=r.random() < .1)
    p["work"] = True; return p


def ordinary(year, n=440, seed=135100):
    r = random.Random(seed + year); out = []
    for _ in range(n):
        age = r.randint(24, 46); kind = r.choices(["one parent", "couple on one return", "parents on two returns"], [.45, .32, .23])[0]
        ps = [work(r, P(age, ct=True, par=True), .06, .1)]
        if kind != "one parent":
            q = work(r, P(max(20, age + r.randint(-8, 8)), ct=True, par=True), .1, .2)
            if kind == "couple on one return": q.update(role="S", mar="c"); ps[0].update(mar="c")
            else: q.update(unit="A")
            ps.append(q)
        extra = r.choices([None, "grandparent", "parent's brother or sister", "grown child"], [.5, .2, .2, .1])[0]
        if extra == "grown child" and age < 36: extra = "grandparent"
        alone = r.random() < .65
        if extra:
            a = {"grandparent": age + r.randint(18, 34), "parent's brother or sister": max(18, age + r.randint(-9, 9)), "grown child": r.randint(18, max(18, min(25, age - 17)))}[extra]
            e = work(r, P(a, "X" if alone else "F", "H" if alone else "D"), .45, .2); e["elder"] = extra == "grandparent"
            if not alone: e.update(inc=min(e["inc"], 400))
            if extra == "grown child":
                for p in ps: p["grown"] = 1
            ps.append(e)
        ps.append(K(r.choice([3, 4, 5])))
        for _ in range(r.choices([0, 1, 2], [.55, .32, .13])[0]): ps.append(K(r.randint(6, 12), care=0))
        mode = r.choices(["nothing", "names as in the survey", "one parent elsewhere named" if kind == "one parent" else "both names", "one name", "count of the first parent"], [.55, .15, .15, .08, .07])[0]
        link(ps, mode); out.append(make(kind + (f", {extra} {'on an own return' if alone else 'as a dependent'}" if extra else ""), ps, year, set="ordinary", mode=mode, fact="fixed"))
    return out


def similar(year, n, part, seed=135200):
    """A working lone parent beside another adult on an own return; the entries name one parent only. Who the adult is follows the Census count of 2023 to 2026 (second parent, somebody else)."""
    r = random.Random(seed + year + part); out = []
    C = {0: {"near": (924, 451), "older": (20, 849), "younger": (36, 172)}, 1: {"near": (230, 137), "older": (3, 135), "younger": (6, 81)}}[part]
    for _ in range(n):
        g = r.choices(list(C), [sum(v) for v in C.values()])[0]; second = r.random() < C[g][0] / sum(C[g]); age = r.randint(36, 46) if g == "younger" else r.randint(23, 45)
        first = P(age, ct=True, par=True, hrs=r.choice([25, 30, 35, 40, 40, 40]), inc=50 * r.randint(34, 92))
        a = {"near": max(19, age + r.randint(-14, 14)), "older": age + r.randint(15, 35), "younger": max(18, age - r.randint(15, 24))}[g]
        x = P(a, "X", ct=second, par=second)
        if part: h = r.randint(10, 20); x.update(hrs=h, work=True, inc=50 * round(h * 52 / 12 * r.uniform(15, 30) / 50))
        ps = [first, x, K(r.choice([3, 4, 5]))] + [K(r.randint(6, 12), care=0) for _ in range(r.choices([0, 1], [.65, .35])[0])]; mode = r.choices(["one name", "one name and count", "count of the first parent"], [.5, .25, .25])[0]
        near = abs(a - age) < 15; link(ps, mode); out.append(make(f"working parent, {'idle' if not part else 'part-time'} adult {'less than 15 years apart' if near else '15 or more years apart'}", ps, year, set="one parent known", mode=mode, fact="second parent" if second else "somebody else"))
    return out


def dependents(year, n=160, seed=135300):
    r = random.Random(seed + year); out = []
    for _ in range(n):
        d = r.randint(18, 30); gp = work(r, P(d + r.randint(17, 34), ct=True), 0, .08); w = r.random(); D = P(d, role="D", ct=True, par=True)
        if w < .4: D["stu"] = True
        elif w < .7: h = r.randint(10, 24); D.update(hrs=h, work=True, inc=50 * r.randint(6, 16))
        who = r.choices([None, "father", "uncle"], [.34, .23, .43])[0]; ps = [gp, D]
        if who: ps.append(work(r, P(max(18, d + r.randint(-5, 8)), "X", ct=who == "father", par=who == "father"), .3, .15))
        ps.append(K(r.choice([3, 4, 5]))); x = r.random(); kid = ps[-1]
        if x < .6: D["own"] = 1; mode = "the dependent parent reports the child"
        elif x < .8: kid["p1"] = 2; mode = "one name"
        else: kid.update(p1=2, p2=3 if who == "father" else 99); mode = "both names"
        out.append(make("grandparent claims a parent" + (", a man of about the same age files alone" if who else ""), ps, year, set="dependent parent", mode=mode, fact=who or "fixed"))
    return out


def tell(home, year):
    """The home enters for each person whether they belong to the family, as in fact."""
    for p in home["people"]: p["fam"] = p["age"] < 18 or p["ct"]
    home["set"] = "family entered"; home["law"] = law(home["people"], year); return home


def told(year):
    r = random.Random(135400 + year); out = [tell(h, year) for h in ordinary(year, 220, 135500)]
    out += [tell(h, year) for h in similar(year, 60, 0, 135600) + similar(year, 30, 1, 135600)]
    for h in dependents(year, 70, 135700):
        if r.random() < .5: h["people"][0]["ct"] = False; h["name"] += ", who isn't a caretaker"
        out.append(tell(h, year))
    return out


def siblings(year, n=160):
    """A working lone parent, a child in care, one or two older children without care whose entries differ, and another adult on an own return."""
    r = random.Random(135800 + year); out = []
    for _ in range(n):
        age = r.randint(26, 46); first = P(age, ct=True, par=True, hrs=r.choice([25, 30, 35, 40, 40, 40]), inc=50 * r.randint(34, 92)); second = r.random() < .3; near = r.random() < .7
        x = work(r, P(max(18, age + r.randint(-14, 14)) if near else age + r.randint(15, 32), "X", ct=second, par=second), .5, .3)
        ps = [first, x, K(r.choice([3, 4, 5]))] + [K(r.randint(6, 12), care=0) for _ in range(r.choice([1, 1, 2]))]; both = r.random() < .75; kid = ps[2]; kid["p1"] = 1; kid["p2"] = (2 if second else 99) if both else 0
        mode = r.choices(["no entry", "one name", "both names"], [.45, .35, .2] if both else [.2, .2, .6])[0]
        for o in ps[3:]: o["p1"] = 0 if mode == "no entry" else 1; o["p2"] = (2 if second else 99) if mode == "both names" else 0
        out.append(make(f"child in care: {'both names' if both else 'one name'}, older child: {mode}", ps, year, set="older child without care", mode="near age" if abs(x["age"] - age) < 15 else "15 or more years apart", fact="second parent" if second else "somebody else"))
    return out


def fixed(year):
    """Homes with known amounts for 2026: main, 7048ae4532, the new commit; the law comes from the facts."""
    out = []
    def h(name, ps, *want): out.append(make(name, ps, year, set="fixed", mode="", fact="", want=want))
    F = lambda **k: P(35, **{**dict(hrs=40, inc=3200, ct=True, par=True), **k}); C = lambda **k: K(**k)
    X = lambda age=32, **k: P(age, "X", **k); S = dict(ct=True, par=True); G = lambda inc=3000: P(52, hrs=40, inc=inc, ct=True); D = lambda **k: P(k.pop("age", 22), role="D", ct=True, par=True, **k)
    h("named parent, idle second parent of 32", [F(), X(**S), C(p1=1)], 0, 4512, 0); h("named parent, idle aunt of 32", [F(), X(), C(p1=1)], 0, 4512, 0)
    h("named parent, second parent 10 hours", [F(), X(hrs=10, inc=1600, **S), C(p1=1)], 1320, 4512, 1320); h("named parent, aunt 10 hours", [F(), X(hrs=10, inc=1600), C(p1=1)], 1320, 4512, 1320)
    h("nobody named, parent reports 1, idle second parent", [F(own=1), X(**S), C()], 0, 4512, 0); h("nobody named, parent reports 1, idle aunt", [F(own=1), X(), C()], 0, 4512, 0)
    h("disabled parent 1,000, second parent 1,500", [F(hrs=0, inc=0, dis=True, dib=1000), X(hrs=40, inc=1500, **S), C(p1=1)], 7200, 0, 7200)
    h("disabled parent 1,000, aunt 1,500", [F(hrs=0, inc=0, dis=True, dib=1000), X(hrs=40, inc=1500), C(p1=1)], 7200, 0, 7200)
    h("disabled parent 2,000, second parent 2,400", [F(hrs=0, inc=0, dis=True, dib=2000), X(hrs=40, inc=2400, **S), C(p1=1)], 7200, 0, 7200)
    h("disabled parent 2,000, aunt 2,400, both parents named", [F(hrs=0, inc=0, dis=True, dib=2000), X(hrs=40, inc=2400), C(p1=1, p2=99)], 7200, 0, 0)
    h("back pay, no current work, idle aunt of 32", [F(hrs=0, inc=500, work=False), X(), C(p1=1)], 0, 7200, 0); h("back pay, no current work, alone", [F(hrs=0, inc=500, work=False), C(p1=1)], 7200, 7200, 7200)
    couple = lambda: [F(inc=2000, mar="c"), P(32, role="S", mar="c", hrs=40, inc=2000, **S)]
    h("couple 4,000, idle grandparent apart", couple() + [X(65), C()], 0, 3840, 3840); h("couple 4,000, idle brother of 32 apart", couple() + [X(32), C()], 0, 3840, 3840); h("couple 4,000", couple() + [C()], 3840, 3840, 3840)
    h("named parent, idle grandmother of 65", [F(), X(65), C(p1=1)], 0, 4512, 4512); h("named parent, idle aunt, second parent named elsewhere", [F(), X(), C(p1=1, p2=99)], 0, 4512, 4512)
    h("named parent, idle second parent of 32 who is named", [F(), X(**S), C(p1=1, p2=2)], 0, 0, 0); h("named parent, idle second parent of 32 who reports 1", [F(), X(own=1, **S), C(p1=1)], 0, 0, 0)
    h("grandparent 3,000, idle dependent parent", [G(), D(own=1), C()], 5040, 0, 0); h("grandparent 3,000, dependent parent 10 hours 400", [G(), D(own=1, hrs=10, inc=400), C()], 5040, 1968, 1968)
    for a, new in ((19, 4512), (20, 4512), (21, 0), (49, 0), (50, 4512), (51, 4512)): h(f"named parent of 35, idle aunt of {a}", [F(), X(a), C(p1=1)], 0, 4512, new)
    for a, ten in ((20, 4512), (21, 1320), (49, 1320), (50, 4512)): h(f"named parent of 35, aunt of {a} with 10 hours", [F(), X(a, hrs=10, inc=1600), C(p1=1)], 1320, 4512, ten)
    for hrs, v in ((20, 1320), (21, 4512)): h(f"named parent, aunt with {hrs} hours", [F(), X(hrs=hrs, inc=1600), C(p1=1)], v, 4512, v)
    for inc, v in ((4749, 2071.08), (4749.01, 0)): h(f"parent {inc:,.2f}, idle aunt, both parents named", [F(inc=inc), X(), C(p1=1, p2=99)], 0, v, v); h(f"parent {inc:,.2f}, aunt of 32 with a job, one name", [F(inc=inc), X(hrs=40, inc=2000), C(p1=1)], v, v, v)
    m = lambda **k: P(k.pop("age", 22), "X", **{**dict(hrs=40, inc=2500), **k}); d20 = lambda: D(age=20, own=1, stu=True)
    h("grandparent 2,000, student daughter of 20, father of 22 with 2,500", [G(2000), d20(), m(**S), C()], 2880, 7200, 7200); h("the same, an uncle", [G(2000), d20(), m(), C()], 2880, 7200, 7200)
    h("the same, an uncle of 34", [G(2000), d20(), m(age=34), C()], 2880, 7200, 7200); h("the same, an uncle of 35", [G(2000), d20(), m(age=35), C()], 2880, 7200, 7200)
    h("grandparent 2,000, student daughter, idle father", [G(2000), d20(), m(hrs=0, inc=0, **S), C()], 0, 7200, 7200); h("the same, an idle uncle", [G(2000), d20(), m(hrs=0, inc=0), C()], 0, 7200, 7200)
    h("the child names the student daughter, uncle with 2,500", [G(2000), D(age=20, stu=True), m(), C(p1=2)], 7200, 7200, 7200)
    h("the child names the student daughter, idle father", [G(), D(age=20, stu=True), m(hrs=0, inc=0, **S), C(p1=2)], 0, 5760, 5760); h("the child names the student daughter, idle uncle", [G(), D(age=20, stu=True), m(hrs=0, inc=0), C(p1=2)], 0, 5760, 5760)
    h("back pay, no current work, idle grandmother of 65", [F(hrs=0, inc=500, work=False), X(65), C(p1=1)], 0, 7200, 7200); h("disabled parent 1,000, second parent of 50 with 1,500", [F(hrs=0, inc=0, dis=True, dib=1000), X(50, hrs=40, inc=1500, **S), C(p1=1)], 7200, 0, 0)
    h("named parent of 34, idle second parent of 49 who reports 1", [P(34, hrs=40, inc=3200, **S), X(49, own=1, **S), C(p1=1)], 0, 4512, 4512); h("named parent of 34, idle grandmother of 49 who reports 1", [P(34, hrs=40, inc=3200, **S), X(49, own=1), C(p1=1)], 0, 4512, 4512)
    h("named parent 2,000, second parent 3,150 not named, idle grandparent", [F(inc=2000), P(36, "A", hrs=40, inc=3150, **S), X(65), C(p1=1)], 0, 7200, 7200); h("the same without the grandparent", [F(inc=2000), P(36, "A", hrs=40, inc=3150, **S), C(p1=1)], 7200, 7200, 7200)
    h("nothing entered, named by nobody, idle aunt", [F(), X(), C()], 0, 0, 0); h("nothing entered, parents 2,400 and 2,100", [F(inc=2400), X(hrs=40, inc=2100, **S), C()], 2880, 2880, 2880)
    for h_ in out: h_["want"] = (h_["want"][0], h_["want"][2], h_["want"][2])
    def e(name, ps, *want):
        for p in ps: p["fam"] = p["age"] < 18 or p["ct"]
        h(name, ps, *want)
    O = lambda **k: K(12, care=0, **k); dd = lambda **k: P(35, hrs=0, inc=0, dis=True, dib=1000, ct=True, par=True, **k); gm = lambda **k: P(52, **k)
    e("entered: one name, idle aunt of 31 outside", [F(), X(31), C(p1=1)], 0, 0, 4512); e("entered: no names, idle aunt of 31 outside", [F(), X(31), C()], 0, 0, 4512); e("entered: parent reports 1, idle aunt of 31 outside", [F(own=1), X(31), C()], 0, 0, 4512)
    e("entered: one name, aunt with 10 hours outside", [F(), X(31, hrs=10, inc=1600), C(p1=1)], 1320, 1320, 4512); e("entered: idle second parent of 32 inside", [F(), X(**S), C(p1=1)], 0, 0, 0); e("entered: second parent with 10 hours inside", [F(), X(hrs=10, inc=1600, **S), C(p1=1)], 0, 0, 0)
    for a in (20, 21, 49, 50): e(f"entered: idle aunt of {a} outside", [F(), X(a), C(p1=1)], 0, 4512 if a in (20, 50) else 0, 4512)
    e("entered: idle grandmother of 65 outside", [F(), X(65), C(p1=1)], 0, 4512, 4512); e("entered: disabled parent 1,000, aunt 1,500 outside", [dd(), X(hrs=40, inc=1500), C(p1=1)], 7200, 7200, 0); e("entered: disabled parent 1,000, second parent 1,500 inside", [dd(), X(hrs=40, inc=1500, **S), C(p1=1)], 7200, 7200, 7200)
    e("entered: idle grandmother outside, student daughter inside", [gm(), P(22, role="D", stu=True, ct=True, par=True), C()], 0, 0, 7200); e("entered: idle grandmother outside, idle daughter inside", [gm(), P(22, role="D", ct=True, par=True), C()], 0, 0, 0); e("entered: grandmother with a job outside, idle daughter inside", [gm(hrs=40, inc=3000), P(22, role="D", ct=True, par=True), C()], 7200, 7200, 0)
    for inc, v in ((4749, 2071.08), (4749.01, 0)): e(f"entered: parent {inc:,.2f}, idle aunt outside", [F(inc=inc), X(), C(p1=1)], 0, 0, v)
    h("child in care both names, child of 12 one name, idle aunt", [F(), X(31), C(p1=1, p2=99), O(p1=1)], 0, 0, 5664); h("child in care both names, child of 12 no name, idle aunt", [F(), X(31), C(p1=1, p2=99), O()], 0, 0, 5664)
    h("child in care both names, child of 12 one name, aunt 10 hours", [F(), X(31, hrs=10, inc=1600), C(p1=1, p2=99), O(p1=1)], 2472, 2472, 5664); h("child in care one name, child of 12 both names, idle aunt", [F(), X(31), C(p1=1), O(p1=1, p2=99)], 0, 0, 0)
    h("child in care one name, child of 12 both names, idle second parent", [F(), X(31, **S), C(p1=1), O(p1=1, p2=2)], 0, 0, 0); h("child in care both names, child of 12 no name, idle grandmother", [F(), X(65), C(p1=1, p2=99), O()], 0, 5664, 5664)
    h("child in care one name, child of 12 for one hour a week both names, idle second parent", [F(), X(31, **S), C(p1=1, p2=99), K(12, care=1, p1=1)], 0, 0, 0)
    h("child in care both names, child of 12 no name, disabled parent 1,000, aunt 1,500", [dd(), X(hrs=40, inc=1500), C(p1=1, p2=99), O()], 7200, 7200, 0)
    for inc, v in ((5867, 863.64), (5867.01, 0)): h(f"child in care both names, child of 12 one name, parent {inc:,.2f}, idle aunt", [F(inc=inc), X(31), C(p1=1, p2=99), O(p1=1)], 0, 0, v)
    return out


def extra(year):
    """Rare homes of this round: entries for some persons only, dependents entered as members, an older child with after-school hours, a sister on a joint return, a brother with the same mother. want: main, 135110eec3, the new commit."""
    out = []
    def h(name, ps, want, law_=None):
        home = make(name, ps, year, set="fixed", mode="", fact="", want=want); home["law"] = home["law"] if law_ is None else law_; out.append(home)
    F = lambda **k: P(35, **{**dict(hrs=40, inc=3200, ct=True, par=True), **k}); X = lambda age=31, **k: P(age, "X", **k)
    G = lambda **k: P(52, **{**dict(hrs=40, inc=3000, ct=True), **k}); D = lambda **k: P(22, role="D", ct=True, par=True, **k); O = lambda **k: K(12, care=0, **k)
    y, n = dict(fam=True), dict(fam=False)
    h("nobody entered: one name, idle aunt", [F(), X(), K(p1=1)], (0, 0, 0)); h("nobody entered: one name, aunt 10 hours", [F(), X(hrs=10, inc=1600), K(p1=1)], (1320, 1320, 1320))
    h("nobody entered: both names, idle aunt", [F(), X(), K(p1=1, p2=99)], (0, 4512, 4512)); h("nobody entered: parent alone", [F(), K(p1=1)], (4512, 4512, 4512))
    h("everybody entered: idle aunt false", [F(**y), X(**n), K(p1=1, **y)], (0, 0, 4512)); h("everybody entered: aunt 10 hours false", [F(**y), X(hrs=10, inc=1600, **n), K(p1=1, **y)], (1320, 1320, 4512))
    h("only the aunt entered, false: idle", [F(), X(**n), K(p1=1)], (0, 0, 0)); h("only the aunt entered, false: 10 hours", [F(), X(hrs=10, inc=1600, **n), K(p1=1)], (4008, 4008, 1320)); h("only the aunt entered, false: 40 hours 2,000", [F(), X(hrs=40, inc=2000, **n), K(p1=1)], (7200, 7200, 4512))
    h("only the aunt entered, false, both names: idle", [F(), X(**n), K(p1=1, p2=99)], (0, 0, 4512)); h("only the parent entered, true: idle aunt", [F(**y), X(), K(p1=1)], (0, 0, 3744)); h("only the child entered, true: idle aunt", [F(), X(), K(p1=1, **y)], (0, 0, 0))
    h("parent and aunt entered, child not: idle aunt", [F(**y), X(**n), K(p1=1)], (0, 0, 3744)); h("parent and child true, aunt left blank: idle", [F(**y), X(), K(p1=1, **y)], (0, 0, 4512))
    h("all true: idle aunt", [F(**y), X(**y), K(p1=1, **y)], (0, 0, 0)); h("all false: idle aunt", [F(**n), X(**n), K(p1=1, **n)], (0, 0, 0)); h("all false: parent alone", [F(**n), K(p1=1, **n)], (7200, 7200, 4512))
    h("entered: grandparent true with a job, idle daughter true, no other entry", [G(**y), D(**y), K(**y)], (5760, 5760, 5760)); h("entered: the same, daughter 10 hours 400", [G(**y), D(hrs=10, inc=400, **y), K(**y)], (5160, 5160, 5160)); h("entered: the same, idle daughter reports 1", [G(**y), D(own=1, **y), K(**y)], (5760, 0, 0))
    h("entered: idle grandparent false, daughter of 17 in school true", [G(hrs=0, inc=0, ct=False, **n), P(17, role="D", stu=True, ct=True, par=True, **y), K(**y)], (0, 0, 0), 7200)
    h("older child of 14 with 10 hours of care, one name; child of 4 both names, idle aunt", [F(), X(), K(p1=1, p2=99), K(14, care=10, p1=1)], (0, 0, 0)); h("the same, child of 14 without care", [F(), X(), K(p1=1, p2=99), K(14, care=0, p1=1)], (0, 0, 5664))
    s_ = lambda **k: [F(inc=3400, **k), X(31, role="H", mar="j", **({"fam": False} if k else {})), P(33, "X", "S", mar="j", hrs=40, inc=3000, **({"fam": False} if k else {}))]
    h("idle sister on a joint return with her husband, one name", s_() + [K(p1=1)], (0, 0, 0)); h("the same, both entered false", s_(fam=True) + [K(p1=1, **y)], (0, 0, 3936)); h("the same, both parents named", s_() + [K(p1=1, p2=99)], (0, 3936, 3936))
    h("idle brother who names the same mother, one name", [F(inc=3400, p1=98), X(p1=98), K(p1=1)], (0, 0, 0)); h("the same, he is entered false", [F(inc=3400, p1=98, **y), X(p1=98, **n), K(p1=1, **y)], (0, 0, 3936))
    h("parent whose hours are blank, idle aunt entered false", [F(blank=True, **y), X(**n), K(p1=1, **y)], (0, 0, 4512))
    h("two children in care, one of them one name, idle aunt", [F(), X(), K(p1=1, p2=99), K(5, p1=1)], (0, 0, 0), 0); h("two aunts, idle, entered false", [F(**y), X(30, **n), P(40, "Y", **n), K(p1=1, **y)], (0, 0, 4512)); h("two aunts, idle, one name", [F(), X(30), P(40, "Y"), K(p1=1)], (0, 0, 0))
    return out


def homes(year): return extra(year)


def entered(h):
    """The calculated variables that a home enters: homes with the same set share a simulation."""
    ps = h["people"]; s = []
    if any(p["p1"] or p["p2"] for p in ps): s.append("person_id")
    if any(p["stu"] for p in ps): s.append("is_full_time_student")
    if any(p["dib"] for p in ps): s.append("social_security_disability")
    if any(p["fam"] is not None for p in ps): s.append("family")
    return "+".join(s) or "none"


if __name__ == "__main__":
    import collections
    for y in (2025, 2026):
        H = homes(y); print(y, len(H), collections.Counter(h["set"] for h in H), collections.Counter(entered(h) for h in H), "paid by law", sum(h["law"] > 0 for h in H))
        for h in H:
            if h["set"] == "fixed" and y == 2026: print(f"{h['name'][:75]:75} {h['want']} law {h['law']}")
