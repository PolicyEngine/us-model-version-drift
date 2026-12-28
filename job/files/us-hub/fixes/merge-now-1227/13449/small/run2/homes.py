"""Made-up D.C. homes for cash aid (TANF) and the grant by hand from the D.C. Code: 4-205.11, .15, .19b, .19f, .19g, .22, .52 and 4-217.05. Nothing of the model is imported here."""
import random
YEARS = (2025, 2026, 2027)
# Monthly payment for 0 to 9 people: 29 DCMR 7200.1 for fiscal year 2025, the state plan of October 2026 after that (frozen until September 2030).
PAY = {2025: (0, 490, 612, 781, 956, 1104, 1298, 1489, 1644, 1811), 2026: (0, 504, 629, 803, 983, 1136, 1335, 1532, 1691, 1863)}
MONTH = 4.33                                                       # weeks a month
R = random.Random(20261228); pick, chance = R.choice, lambda p: R.random() < p


def P(age, **k):                                                   # w wages a month, h hours a week, o benefits a month, s savings, sup child support a month
    return {"age": age, "w": 0, "h": 0, "o": 0, "s": 0, "sup": 0, "ssi": 0, "dep": False, "un": False, "stu": False, **k}


def kid(age, **k): return P(age, dep=True, **k)
def home(name, set_, people, returns, parents, kids, relative=None, mode="none", enrolled=True, truth="", rule=None, grown=()):
    return {"name": name, "set": set_, "people": people, "returns": returns, "parents": list(parents), "kids": list(kids), "relative": relative, "mode": mode, "enrolled": enrolled, "truth": truth, "rule": rule, "grown": dict(grown)}


def law(h, year, month):
    """The grant of one month. The unit: the children, and their parents without SSI. Everybody else is out (4-205.15), an unrelated child has a unit of its own (4-205.05a)."""
    pay = PAY[2025 if (year, month) < (2025, 10) else 2026]; p = h["people"]; limits = (3000, 4750 if (year, month) >= (2026, 10) else 4500); best = 0
    kids = [k for k in h["kids"] if not p[k]["ssi"]]; adults = [a for a in h["parents"] if not p[a]["ssi"]]; on_ssi = [a for a in h["parents"] if p[a]["ssi"]]
    choices = [adults] if h["parents"] else [[], [h["relative"]]]    # without a parent the caretaker relative is in the unit if they ask for it
    deemed = sum(max(0, max(p[a]["w"] - 90, 0) + p[a]["o"] - pay[1]) for a in on_ssi)                                    # 4-205.11(b), 4-205.22(b)(2)
    for who in choices:
        unit = kids + who
        if not kids or not unit: continue
        if round(sum(p[k]["s"] for k in unit) + sum(p[a]["s"] for a in on_ssi), 2) > limits[any(p[k]["age"] >= 60 for k in unit)]: continue
        earned = sum(max(p[k]["w"] - 160, 0) / (3 if h["enrolled"] else 1) for k in unit); support = sum(p[k]["sup"] for k in unit)
        counted = earned + sum(p[k]["o"] for k in unit) + deemed + (max(support - 150, 0) if (year, month) < (2025, 10) else 0)
        cut = 0
        if h["enrolled"] and who:                                   # an applicant has no hours to work (4-205.19b(a)(2))
            young = min(p[k]["age"] for k in h["kids"]); need = 35 if len(who) > 1 else 20 if young < 6 else 30
            exempt = len(who) == 1 and (young < 1 or p[who[0]]["age"] > 60 or p[who[0]]["stu"])
            if not exempt and sum(p[a]["h"] for a in who) < need: cut = .25 if (year, month) >= (2027, 10) else .06      # 4-205.19f and its note
        best = max(best, max(0, pay[min(len(unit), 9)] - counted) * (1 - cut))
    return best


def by_year(h, year): return round(9 * law(h, year, 1) + 3 * law(h, year, 10), 2)


def work(p_none=.5):                                               # wages at $18 to $24 an hour
    if chance(p_none): return {}
    h = pick((8, 10, 12, 20, 25, 30, 35, 40, 40)); return {"h": h, "w": round(h * MONTH * pick((18, 18.4, 20, 24)))}


def other_income(p_none=.6):                                       # of a grown child or a relative
    if chance(p_none): return {}
    return pick((lambda: {"o": pick((60, 120, 180, 250, 350, 500, 900))}, lambda: work(0), lambda: work(0)))()


def saved(p=.15): return {"s": pick((200, 800, 1500, 2500, 2990, 3500))} if chance(p) else {}
def children(n, parent, tag="c"): return {f"{tag}{i}": kid(R.randint(max(0, parent - 45), min(17, parent - 17)), **({"s": 400} if chance(.04) else {})) for i in range(n)}
def ssi_parent(age, **k): return P(age, **{"ssi": 800, **saved(.15), **({"o": pick((300, 504, 700, 900)), "ssi": 100} if chance(.12) else {}), **k})
def modes(): return pick(("none", "none", "count", "ids"))


def draw():
    out = []; add = lambda *a, **k: out.append(home(*a, enrolled=k.pop("enrolled", chance(.65)), mode=k.pop("mode", modes()), **k))
    many = lambda n: range(n)
    for _ in many(80):
        a = R.randint(20, 55); c = children(pick((1, 1, 2, 3)), a); add("one parent", "ordinary", {"p": P(a, **work(), **saved(), sup=pick((0, 0, 0, 100, 300))), **c}, [["p", *c]], ["p"], c)
    for _ in many(80):
        a = R.randint(22, 55); c = children(pick((1, 1, 2, 3)), a); add("couple", "ordinary", {"p": P(a, **work(), **saved()), "q": P(max(20, a + R.randint(-4, 4)), **work(.65)), **c}, [["p", "q", *c]], ["p", "q"], c)
    for _ in many(60):
        a = R.randint(20, 50); c = children(pick((1, 1, 2)), a); add("two unmarried parents", "ordinary", {"p": P(a, **work(), **saved()), "q": P(max(20, a + R.randint(-4, 4)), **work(.6)), **c}, [["p", *c], ["q"]], ["p", "q"], c)
    def with_grown(two, ssi, n, set_, name, dep=False):
        for _ in many(n):
            g = R.randint(19, 24); a = R.randint(max(36, g + 18), 58); c = {f"c{i}": kid(R.randint(max(0, g - 14), 17)) for i in range(pick((1, 1, 2)))}; one = {"p": ssi_parent(a) if ssi == "p" else P(a, **work(.6), **saved(.1))}
            if two: one["q"] = ssi_parent(a + 1) if ssi == "q" else P(a + 1, **work(.75))
            x = P(g, **other_income(.45), stu=chance(.25), dep=dep); r = [[*one, *c, *(["g"] if dep else [])], *([] if dep else [["g"]])]; add(name, set_, {**one, **c, "g": x}, r, list(one), c, grown={"g": list(one)})
    with_grown(True, "", 170, "ordinary", "couple, grown child with an own return"); with_grown(True, "", 40, "ordinary", "couple, grown child on their return", True); with_grown(False, "", 110, "ordinary", "one parent, grown child with an own return")
    for _ in many(50):
        a = R.randint(22, 50); c = children(pick((1, 1, 2)), a); add("one parent and a relative", "ordinary", {"p": P(a, **work()), **c, "x": P(R.randint(25, 70), **other_income(), **saved(.2))}, [["p", *c], ["x"]], ["p"], c)
    for _ in many(40):
        a = R.randint(50, 72); c = {"c0": kid(R.randint(2, 17))}; add("grandparent and grandchild", "ordinary", {"p": P(a if a != 60 else 59, **work(.7)), **c}, [["p", *c]], [], c, relative="p")
    for _ in many(80):
        a = R.randint(24, 58); c = children(pick((1, 1, 2)), a); add("couple, one on SSI", "somebody on SSI", {"p": P(a, **work(.5), **saved(.1)), "s": ssi_parent(a), **c}, [["p", "s", *c]], ["p", "s"], c)
    for _ in many(50):
        a = R.randint(24, 58); c = children(pick((1, 1, 2)), a); add("one parent on SSI", "somebody on SSI", {"s": ssi_parent(a), **c}, [["s", *c]], ["s"], c)
    with_grown(False, "p", 90, "somebody on SSI", "parent on SSI, grown child with an own return"); with_grown(True, "q", 90, "somebody on SSI", "couple, one on SSI, grown child with an own return")
    for _ in many(70):
        a = R.randint(28, 58); c = children(pick((1, 1, 2)), a); add("parent on SSI and a relative", "somebody on SSI", {"s": ssi_parent(a), **c, "x": P(R.randint(25, 58), **other_income(.4), **saved(.2))}, [["s", *c], ["x"]], ["s"], c)
    def claimant(two, truth, n, name):
        for _ in many(n):
            a = R.randint(28, 58); c = children(pick((1, 1, 1, 2)), a); one = {"s": ssi_parent(a)}
            if two: one["p"] = P(a, **work(.6))
            inc = pick(({}, {"o": pick((40, 90, 150, 200, 230, 300, 450))}, {"o": pick((40, 90, 150, 200, 230, 300, 450))}, work(0), {"h": pick((20, 30, 35)), "w": pick((161, 200, 300, 380, 460))}))
            add(name, "adult who claims only an unrelated child", {**one, **c, "n": P(R.randint(25, 55), **inc, **saved(.15)), "u": kid(R.randint(0, 17), un=True)}, [[*one, *c], ["n", "u"]], [*one, *(["n"] if truth == "other parent" else [])], c, truth=truth, enrolled=chance(.7))
    claimant(False, "no parent", 150, "beside a parent on SSI, no parent"); claimant(False, "other parent", 60, "beside a parent on SSI, the other parent"); claimant(True, "no parent", 70, "beside a couple with one on SSI, no parent")
    for _ in many(40):
        a = R.randint(28, 55); c = {"c0": kid(R.randint(6, min(17, a - 17)))}; add("couple, one on SSI, unrelated baby or young child", "somebody on SSI", {"p": P(a, **work(.6)), "s": ssi_parent(a), **c, "u": kid(pick((0, 0, 3, 5)), un=True)}, [["p", "s", *c, "u"]], ["p", "s"], c)
    for _ in many(30):
        a = R.randint(24, 55); c = children(1, a); w = pick((160, 160, 300, 500, 900)); add("couple, only the one on SSI works", "somebody on SSI", {"p": P(a), "s": ssi_parent(a, w=w, h=35, ssi=100), **c}, [["p", "s", *c]], ["p", "s"], c, enrolled=chance(.3))
    for _ in many(30):
        a = R.randint(22, 42); c = children(1, a); add("parent, relative and grandparent on SSI with savings", "somebody on SSI", {"p": P(a, h=pick((0, 35)), w=pick((0, 460, 715, 780))), **c, "x": P(R.randint(25, 58), s=pick((1500, 2500, 2990))), "s": P(R.randint(65, 78), ssi=800, s=pick((500, 1500, 1970)))}, [["p", *c], ["x"], ["s"]], ["p"], c)
    return out


def fixed():
    """Homes of the before-and-after table, and both sides of each limit. rule: 'main' = as on main, 'before' = as at 1322a0f12a, 'both' = all the same."""
    out = []; add = lambda name, people, returns, parents, kids, **k: out.append(home(name, "fixed", people, returns, parents, kids, **k))
    def couple(name, rule, g=20, c=9, ssi=False, **inc):
        q = P(41, ssi=800) if ssi else P(41); add(f"couple, child {c}, grown child {g} with {name}", {"p": P(40), "q": q, "c": kid(c), "g": P(g, **inc)}, [["p", "q", "c"], ["g"]], ["p", "q"], ["c"], rule=rule)
    couple("nothing", "before"); couple("$180 of benefits", "main", o=180)
    for o in (.01, 50, 89, 90, 360): couple(f"${o} of benefits", "main", o=o)
    couple("$160 of wages", "before", w=160); couple("$160.03 of wages", "main", w=160.03); couple("$430 of wages", "main", w=430); couple("$2,000 in 25 hours", "main", w=2000, h=25)
    for g in (23, 24): couple("nothing", "before", g=g); couple("$180 of benefits", "main", g=g, o=180)
    couple("$180 of benefits, one parent on SSI", "main", ssi=True, o=180); couple("nothing, one parent on SSI", "before", ssi=True)
    for o in (.01, 283, 284, 500): couple(f"${o} of benefits, one parent on SSI", "main", ssi=True, o=o)
    for w, rule in ((160, "before"), (160.03, "main"), (1559, "main")): couple(f"${w} of wages, one parent on SSI", rule, ssi=True, w=w)
    def relative(name, rule, kids=1, **inc):
        c = {f"c{i}": kid(8 - 2 * i) for i in range(kids)}; add(f"parent on SSI, {kids} child, relative with {name}", {"s": P(45, ssi=800), **c, "x": P(35, **inc)}, [["s", *c], ["x"]], ["s"], list(c), rule=rule)
    for kids in (1, 2):
        relative("nothing", "before", kids)
        for o in (.01, 100, 206, 207, 250, 500): relative(f"${o} of benefits", "main", kids, o=o)
    for g, saved_, rule in ((20, 3000, "before"), (20, 3000.01, "main"), (20, 3500, "main"), (20, 4500, "main"), (20, 4750.01, "main")):
        add(f"couple, one on SSI, the other has ${saved_}, child 9, grown child {g} with nothing", {"p": P(40, s=saved_), "q": P(41, ssi=800), "c": kid(9), "g": P(g)}, [["p", "q", "c"], ["g"]], ["p", "q"], ["c"], rule=rule)
    add("couple, one on SSI, each has $1,750, child 9, grown child 20 with nothing", {"p": P(40, s=1750), "q": P(41, ssi=800, s=1750), "c": kid(9), "g": P(20)}, [["p", "q", "c"], ["g"]], ["p", "q"], ["c"], rule="before")
    def claims(name, rule, n=None, mode="none", enrolled=False, second=False, kids=1, relative=False, truth="no parent", s=None):
        p = {"s": P(61, **{"ssi": 800, **(s or {})})}
        if second: p["p"] = P(40, h=35, w=160)
        c = {f"c{i}": kid(12 - 2 * i) for i in range(kids)}; one = [*p, *c]; p.update(c); p["n"] = P(35, h=35, **(n or {})); p["u"] = kid(10, un=True); r = [one, ["n", "u"]]
        if relative: p["x"] = P(50); r.append(["x"])
        add(f"parent on SSI{' and a second parent' if second else ''}, {kids} child, adult with {name} claims an unrelated child{', relative' if relative else ''}", p, r, ["s"] + ["p"] * second + ["n"] * (truth != "no parent"), list(c), mode=mode, enrolled=enrolled, truth=truth, rule=rule)
    for w, rule in ((160, "main"), (160.01, "main"), (161, "main"), (371.99, "main"), (372, "main"), (372.01, "before"), (373, "before"), (459, "before"), (1400, "before")): claims(f"${w} of wages", rule, {"w": w})
    claims("$161 of wages, the other parent,", "main", {"w": 161}, truth="other parent")
    for o, rule in ((.01, "main"), (100, "main"), (211.99, "main"), (212, "main"), (212.01, "before"), (300, "before")): claims(f"${o} of benefits", rule, {"o": o}, enrolled=True)
    for o, rule in ((264, "main"), (264.01, "before")): claims(f"${o} of benefits", rule, {"o": o}, second=True)
    for o, rule in ((389, "main"), (389.01, "before")): claims(f"${o} of benefits", rule, {"o": o}, relative=True)
    claims("$161 of wages", "both", {"w": 161}, kids=2); claims("$161 of wages", "before", {"w": 161}, mode="ids"); claims("$161 of wages", "before", {"w": 161}, mode="count"); claims("$161 of wages", "main", {"w": 161}, mode="zeros")
    claims("$161 of wages (the parent on SSI has $100)", "before", {"w": 161}, s={"o": 100, "ssi": 700}); claims("$3,500 saved", "before", {"s": 3500}); claims("$3,500 saved", "before", {"s": 3500}, mode="ids"); claims("$3,500 saved, the other parent,", "before", {"s": 3500}, mode="ids", truth="other parent")
    add("couple, only the one on SSI works 35 hours for $160, applicant", {"p": P(40), "s": P(41, ssi=100, h=35, w=160), "c": kid(12)}, [["p", "s", "c"]], ["p", "s"], ["c"], enrolled=False, rule="before")
    add("the same for $1,100", {"p": P(40), "s": P(41, ssi=100, h=35, w=1100), "c": kid(12)}, [["p", "s", "c"]], ["p", "s"], ["c"], enrolled=False, rule="before")
    add("parent earns $715, relative with $2,990, grandparent on SSI with $1,970", {"p": P(40, h=35, w=715), "c": kid(8), "x": P(35, s=2990), "s": P(70, ssi=800, s=1970)}, [["p", "c"], ["x"], ["s"]], ["p"], ["c"], enrolled=False, rule="before")
    add("couple, one on SSI, child 8, unrelated baby, enrolled", {"p": P(40), "s": P(41, ssi=800), "c": kid(8), "u": kid(0, un=True)}, [["p", "s", "c", "u"]], ["p", "s"], ["c"], rule="before")
    add("one parent, one child, $160 in 35 hours", {"p": P(40, h=35, w=160), "c": kid(8)}, [["p", "c"]], ["p"], ["c"], enrolled=False, rule="both")
    return out


def homes():
    R.seed(20261228); return draw() + fixed()


def situation(pairs, years=YEARS):
    """Every home enters the same variables that the model can calculate, so they may share a simulation. Counts and parent ids are plain inputs."""
    y = lambda v: {str(k): v for k in years}; s = {k: {} for k in ("people", "tax_units", "spm_units", "households")}; months = [f"{k}-{m:02}" for k in years for m in range(1, 13)]
    for number, (name, h) in enumerate(pairs):
        p = h["people"]; ids = {k: number * 20 + i + 1 for i, k in enumerate(p)}; own = {k: 0 for k in p}; par = {k: (0, 0) for k in p}
        for k in (*h["kids"], *h["grown"]):
            have = h["parents"] if k in h["kids"] else h["grown"][k]; par[k] = tuple(([ids[a] for a in have] + [number * 20 + 18, number * 20 + 19])[:2])
            for a in have: own[a] += 1
        for k in p:
            if p[k]["un"]: par[k] = (number * 20 + 16, number * 20 + 17)
        for k, q in p.items():
            e = {"age": q["age"], "employment_income": round(q["w"] * 12, 2), "weekly_hours_worked": q["h"], "is_tax_unit_dependent": q["dep"], "ssi": q["ssi"] * 12, "veterans_benefits": 0 if q["ssi"] else round(q["o"] * 12, 2), "social_security_disability": round(q["o"] * 12, 2) if q["ssi"] else 0,
                 "is_disabled": bool(q["ssi"]) and q["age"] < 65, "is_related_to_head_or_spouse": not q["un"], "bank_account_assets": q["s"], "is_full_time_college_student": q["stu"], "child_support_received": q["sup"] * 12, "person_id": ids[k]}
            if h["mode"] in ("count", "zeros"): e["own_children_in_household"] = own[k] if h["mode"] == "count" else 0
            if h["mode"] == "ids": e["parent_1_id"], e["parent_2_id"] = par[k]
            s["people"][f"{name}_{k}"] = {a: y(v) for a, v in e.items()}
        members = [f"{name}_{k}" for k in p]; s["spm_units"][name] = {"members": members, "is_tanf_enrolled": {m: h["enrolled"] for m in months}}; s["households"][name] = {"members": members, "state_code": y("DC")}
        for i, r in enumerate(h["returns"]): s["tax_units"][f"{name}_{i}"] = {"members": [f"{name}_{k}" for k in r]}
    return s


if __name__ == "__main__":
    import collections
    hs = homes(); print(len(hs), collections.Counter(h["set"] for h in hs)); assert all(sorted(k for r in h["returns"] for k in r) == sorted(h["people"]) for h in hs)
    for h in hs:
        if h["set"] == "fixed": print(h["rule"], h["name"], h["mode"], "enrolled" if h["enrolled"] else "applicant", [by_year(h, y) for y in YEARS])
