"""Second set of made-up D.C. homes for cash aid (TANF), written apart from the first one, with the grant by hand from D.C. Code 4-205.11, .15, .19b, .19f, .19g, .22 and .52. Nothing of the model is imported here."""
import random
YEARS = (2026, 2027)
PAY = (0, 504, 629, 803, 983, 1136, 1335, 1532, 1691, 1863, 2024)     # October 2025 to September 2030
R = random.Random(4205); ch = lambda p: R.random() < p


def A(age, **k): return {"age": age, "w": 0, "h": 0, "o": 0, "s": 0, "sup": 0, "ssi": False, "dep": False, "un": False, **k}
def K(age, **k): return A(age, dep=True, **k)


def home(name, people, returns, parents, kids, enrolled, mode="none", care=0, care_by=None, pooled=0, kind="named"):
    return {"name": name, "people": people, "returns": returns, "parents": parents, "kids": kids, "enrolled": enrolled, "mode": mode, "care": care, "care_by": care_by, "pooled": pooled, "kind": kind}


def law(h, late26, late27):
    """One month. late26: from October 2026 (higher savings limit $4,750), late27: from October 2027 (cut of 25%)."""
    p = h["people"]; kids = [k for k in h["kids"] if not p[k]["ssi"]]; adults = [a for a in h["parents"] if not p[a]["ssi"]]; ssi = [a for a in h["parents"] if p[a]["ssi"]]
    unit = kids + adults
    if not kids: return 0.
    own = sum(p[k]["s"] for k in unit + ssi) if not h["pooled"] else h["pooled"]          # a pooled total is the parents' in these homes
    if round(own, 2) > ((4750 if late26 else 4500) if any(p[k]["age"] >= 60 for k in unit) else 3000): return 0.
    income = sum(max(p[k]["w"] - 160, 0) / (3 if h["enrolled"] else 1) + p[k]["o"] for k in unit)      # child support is disregarded in full since October 2025
    income += sum(max(max(p[a]["w"] - 90, 0) + p[a]["o"] - PAY[1], 0) for a in ssi)
    if h["care_by"] in unit: income = max(income - min(h["care"], sum(200 if p[k]["age"] < 2 else 175 for k in kids)), 0)
    grant = max(PAY[len(unit)] - income, 0); cut = 0
    if h["enrolled"] and adults:
        young = min(p[k]["age"] for k in h["kids"]); need = 35 if len(adults) == 2 else 20 if young < 6 else 30
        exempt = len(adults) == 1 and (young < 1 or p[adults[0]]["age"] > 60)
        if not exempt and sum(p[a]["h"] for a in adults) < need: cut = .25 if late27 else .06
    return grant * (1 - cut)


def by_year(h, y): return round(9 * law(h, y > 2026, False) + 3 * law(h, True, y > 2026), 2)


def named():
    out = []; add = lambda *a, **k: out.append(home(*a, **k))
    def other(name, n, enrolled=False, second=None, real=False, s=None, kids=1, **k):
        p = {"s": A(50, ssi=True, **(s or {}))}; c = {f"c{i}": K(12 - i) for i in range(kids)}; first = ["s", *c]
        if second: p["p"] = A(40, **second); first = ["s", "p", *c]
        p |= {**c, "n": A(35, **n), "u": K(10, un=True)}
        add(name, p, [first, ["n", "u"]], ["s"] + ["p"] * bool(second) + ["n"] * real, list(c), enrolled, **k)
    for enrolled in (False, True):
        for real in (False, True):
            t = "the other parent" if real else "no parent"
            other(f"A1 adult ({t}) gets $300 of child support, wages 160 in 35 h", dict(h=35, w=160, sup=300), enrolled, real=real)
            other(f"A1b the same with $100 of child support", dict(h=35, w=160, sup=100), enrolled, real=real)
            other(f"A3 adult ({t}) earns enough, pays $350 for care", dict(h=35, w=500 if not enrolled else 1180), enrolled, real=real, care=350, care_by="n")
            other(f"A3b adult ({t}) earns enough, pays $100 for care", dict(h=35, w=500 if not enrolled else 1180), enrolled, real=real, care=100, care_by="n")
    other("A1c adult gets $300 of child support, ids entered", dict(h=35, w=160, sup=300), mode="ids")
    for w in (600, 700, 800, 900): other(f"A5 second parent earns {w} in 35 h, adult has $270", dict(o=270, h=35), second=dict(w=w, h=35))
    other("A5e second parent earns 1992 in 25 h, adult has $270", dict(o=270, h=35), True, second=dict(w=1992, h=25))
    other("A5f second parent earns 2391 in 30 h, adult has $270", dict(o=270, h=35), True, second=dict(w=2391, h=30))
    for w, h in ((797, 10), (1195, 15), (1593, 20), (2391, 30), (2789, 35)): other(f"A6 adult earns {w} in {h} h (minimum wage), enrolled", dict(w=w, h=h), True); other(f"A6 adult earns {w} in {h} h (minimum wage), applicant", dict(w=w, h=h))
    p = {"s": A(50, ssi=True), "c": K(12), "n": A(35, o=150, h=35), "u": K(10, un=True), "m": A(36, o=150, h=35), "v": K(9, un=True)}
    for o in (150, 250, 389, 389.01): add(f"A4 two adults claim an unrelated child each, ${o} each", {**p, "n": A(35, o=o, h=35), "m": A(36, o=o, h=35)}, [["s", "c"], ["n", "u"], ["m", "v"]], ["s"], ["c"], True)
    def grown(name, kids, one, two=None, g=None, **k):
        c = {f"c{i}": K(a) for i, a in enumerate(kids)}; ps = {"p": A(*one[:1], **one[1])} | ({"q": A(*two[:1], **two[1])} if two else {})
        add(name, {**ps, **c, "g": A(min(kids) + 12, **(g or {}))}, [[*ps, *c], ["g"]], list(ps), list(c), True, **k)
    for n in range(1, 7): ages = [9, 10, 11, 13, 15, 17][:n]; grown(f"B couple, {n} children, grown child, nobody works", ages, (45, {}), (46, {})); grown(f"B one parent, {n} children, grown child, nobody works", ages, (45, {}))
    for n in (1, 2, 3, 4): grown(f"B1 one parent of 62, {n} children, grown child, nobody works", [14, 15, 16, 17][:n], (62, {}))
    for n in (1, 2, 3, 4): grown(f"B2 one parent works 30 h for 2391, {n} children, grown child", [9, 11, 13, 15][:n], (45, dict(w=2391, h=30))); grown(f"B2b one parent works 20 h for 1593, youngest is 5, {n} children, grown child", [5, 7, 9, 11][:n], (45, dict(w=1593, h=20)))
    grown("B3 couple, child 9, grown child gets $200 of child support", [9], (45, {}), (46, {}), dict(sup=200)); grown("B4 couple, child 9, grown child on SSI", [9], (45, {}), (46, {}), dict(ssi=True)); grown("B5 couple, child 9, grown child with $3,500 saved", [9], (45, {}), (46, {}), dict(s=3500))
    grown("B6 couple, one on SSI with $504, child 9, grown child", [9], (45, {}), (46, dict(ssi=True, o=504))); grown("B7 couple, one of 61 on SSI, the other has $3,500, child 9, grown child", [9], (45, dict(s=3500)), (61, dict(ssi=True))); grown("B8 couple, one of 61 on SSI, the other of 60 has $3,500, child 9, grown child", [9], (60.5, dict(s=3500)), (61, dict(ssi=True)))
    grown("B9 couple, child 9, grown child has $0.01", [9], (45, {}), (46, {}), dict(o=.01)); grown("B10 couple, child 9, grown child has $180", [9], (45, {}), (46, {}), dict(o=180)); grown("B11 couple, child 1, grown child, nobody works", [1], (30, {}), (31, {})); grown("B12 one parent, infant, grown child", [0], (30, {}))
    for e in (True, False): add("Z1 one parent, two children, no work", {"p": A(30), "c": K(4), "d": K(8)}, [["p", "c", "d"]], ["p"], ["c", "d"], e); add("Z2 one parent, two children, 30 h for 2391", {"p": A(30, w=2391, h=30), "c": K(4), "d": K(8)}, [["p", "c", "d"]], ["p"], ["c", "d"], e); add("Z3 couple, two children, 40 h for 3188", {"p": A(30, w=3188, h=40), "q": A(31), "c": K(4), "d": K(8)}, [["p", "q", "c", "d"]], ["p", "q"], ["c", "d"], e); add("Z4 couple, one on SSI, one child", {"p": A(40), "q": A(41, ssi=True), "c": K(8)}, [["p", "q", "c"]], ["p", "q"], ["c"], e)
    return out


def pooled():
    """Homes with one total for everybody's savings: a run of their own."""
    out = []
    for total in (0, 2900, 3000, 3100, 3500, 4749, 4850, 4851):
        for listed in (0, 100):
            for g in (True, False):
                p = {"p": A(45), "q": A(61, ssi=True, s=listed), "c": K(9)} | ({"g": A(20)} if g else {})
                out.append(home(f"D total {total}, the parent of 61 on SSI lists {listed}, {'with' if g else 'without'} a grown child", p, [["p", "q", "c"]] + [["g"]] * g, ["p", "q"], ["c"], True, pooled=total, kind="pooled"))
    return out


def drawn(n=700):
    out = []
    def pay(p=.5): h = R.choice((8, 10, 15, 20, 25, 30, 35, 40)); return {} if ch(p) else {"h": h, "w": round(h * 4.33 * R.choice((18.4, 19, 21, 25)))}
    def also(): return {} if ch(.55) else R.choice((lambda: {"o": R.choice((50, 100, 180, 260, 400, 700))}, lambda: pay(0), lambda: {"sup": R.choice((100, 250, 400))}))()
    def sav(): return {"s": R.choice((300, 1200, 2700, 3300, 4600))} if ch(.12) else {}
    for i in range(n):
        two = ch(.55); a = R.randint(23, 63); ps = {"p": A(a, **pay(.5), **sav())}
        if two: ps["q"] = A(max(21, a + R.randint(-3, 3)), **pay(.65), **sav())
        kind = R.choice(("family", "grown", "grown", "grown", "relative", "claims", "claims"))
        on = kind == "claims" or ch(.3)
        if on: k = R.choice(list(ps)); ps[k] = A(ps[k]["age"], ssi=True, **sav(), **({"o": R.choice((300, 504, 650))} if ch(.12) else {}))
        low = max(0, a - 45); c = {f"c{j}": K(R.randint(low, max(low, min(17, a - 18))), **({"sup": 200} if ch(.1) else {})) for j in range(R.choice((1, 1, 2, 2, 3, 4, 5)))}; ps0, returns, parents = list(ps), [[*ps, *c]], list(ps); people = {**ps, **c}; mode = R.choice(("none", "none", "count", "ids"))
        if kind == "grown":
            g = R.randint(19, 24)
            if a - g < 16: kind = "family"
            else: people["g"] = A(g, **also()); returns.append(["g"])
        if kind == "relative": people["x"] = A(R.randint(25, 72), **also(), **sav()); returns.append(["x"])
        if kind == "claims":
            real = not two and ch(.3); people["n"] = A(R.randint(25, 55), **also(), **sav()); people["u"] = K(R.randint(0, 17), un=True); returns.append(["n", "u"]); parents = parents + ["n"] * real; kind = "claims, the other parent" if real else "claims, no parent"
        care = R.choice((100, 200, 400)) if ch(.15) and any(q["w"] for q in people.values()) else 0
        by = next((k for k, q in people.items() if q["w"]), None) if care else None
        out.append(home(f"{kind}{', somebody on SSI' if on else ''}", people, returns, parents, list(c), ch(.65), mode, care, by, kind="drawn"))
    return out


def homes(): R.seed(4205); return named() + drawn()


def situation(pairs, years=YEARS, extra=()):
    """Every home enters the same variables. extra: 'pooled' enters the total, 'parent' enters is_parent."""
    y = lambda v: {str(k): v for k in years}; s = {k: {} for k in ("people", "tax_units", "spm_units", "households")}; months = [f"{k}-{m:02}" for k in years for m in range(1, 13)]
    for number, (name, h) in enumerate(pairs):
        p = h["people"]; ids = {k: number * 30 + i + 1 for i, k in enumerate(p)}; par = {k: (0, 0) for k in p}; own = {k: 0 for k in p}
        first = [k for k in h["returns"][0] if not p[k]["dep"]]
        for k in [*h["kids"], *(["g"] if "g" in p else [])]:
            have = h["parents"] if k != "g" else first; par[k] = tuple(([ids[a] for a in have] + [number * 30 + 28, number * 30 + 29])[:2])
            for a in have: own[a] += 1
        for k in p:
            if p[k]["un"]: par[k] = (number * 30 + 26, number * 30 + 27)
            q = p[k]; e = {"age": q["age"], "employment_income": q["w"] * 12, "weekly_hours_worked": q["h"], "is_tax_unit_dependent": q["dep"], "ssi": 9600 if q["ssi"] else 0, "veterans_benefits": 0 if q["ssi"] else round(q["o"] * 12, 2), "social_security_disability": q["o"] * 12 if q["ssi"] else 0,
                           "is_disabled": q["ssi"] and q["age"] < 65, "is_related_to_head_or_spouse": not q["un"], "bank_account_assets": q["s"], "child_support_received": q["sup"] * 12, "person_id": ids[k]}
            if h["mode"] == "count": e["own_children_in_household"] = own[k]
            if h["mode"] == "ids": e["parent_1_id"], e["parent_2_id"] = par[k]
            if "parent" in extra: e["is_parent"] = False
            s["people"][f"{name}_{k}"] = {a: y(v) for a, v in e.items()}
        members = [f"{name}_{k}" for k in p]; s["spm_units"][name] = {"members": members, "is_tanf_enrolled": {m: h["enrolled"] for m in months}, "childcare_expenses": y(h["care"] * 12)}; s["households"][name] = {"members": members, "state_code": y("DC")}
        if "pooled" in extra: s["spm_units"][name]["spm_unit_cash_assets"] = y(h["pooled"])
        for i, r in enumerate(h["returns"]): s["tax_units"][f"{name}_{i}"] = {"members": [f"{name}_{k}" for k in r]}
    return s


if __name__ == "__main__":
    import collections
    hs = homes(); print(len(hs), collections.Counter(h["name"] if h["kind"] == "drawn" else "named" for h in hs))
    for h in hs + pooled():
        assert sorted(k for r in h["returns"] for k in r) == sorted(h["people"]), h["name"]
        if h["kind"] != "drawn": print(h["name"], "enrolled" if h["enrolled"] else "applicant", h["mode"], by_year(h, 2026), by_year(h, 2027))
