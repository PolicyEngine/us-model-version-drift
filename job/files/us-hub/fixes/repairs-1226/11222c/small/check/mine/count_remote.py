"""On a GitHub runner: made-up households on main and at the new commit, against the lawful amount worked out here in cents. Prints counts and at most 200 rows."""
import json, os, pathlib, random, re, subprocess, sys, time
from collections import Counter, OrderedDict
from fractions import Fraction as F

W = pathlib.Path("/w/count-run")
c = lambda v: round(float(v or 0) * 100)
d = lambda v: v / 100

# ---------- the law, in cents ----------
IRA = {2020: 6000, 2025: 7000}
START = {2020: 65000, 2025: 79000}

def law(h, excluded=False):
    """(deduction, AGI, line 26, AGI before the 85(c) exclusion and without Social Security) on the dependent's own return.
    26 USC 129(a)(2), 219(b), (g), 86, 85(c); 26 CFR 1.219-1(c)(1)."""
    y = h["year"]
    if h["supplied"] is not None: line26 = h["supplied"]
    elif h["reported"] is not None: line26 = h["reported"]
    else:
        line26 = max(h["box10"] - h["forfeited"], 0)
        if excluded: line26 = max(line26 - min(500000, h["box1"]), 0)
    comp = h["box1"] + line26; base = comp + h["interest"] + h["dividends"]; ss, uc = h["ss"], h["uc"]
    def taxable_ss(income):
        p = income + uc + h["exempt"] + F(ss, 2)
        if h["spouse"]: return min(F(85, 100) * ss, F(85, 100) * max(p, 0))
        one = min(F(ss, 2), max(p - 2500000, 0) / F(2))
        return one if p <= 3400000 else min(F(85, 100) * ss, F(85, 100) * (p - 3400000) + min(one, F(450000)))
    limit = (IRA[y] + 1000 * (h["age"] >= 50)) * 100; allowed = F(limit)
    if h["plan"]:
        magi = round(base + uc + taxable_ss(base)); start = 0 if h["spouse"] else START[y] * 100
        part = min(max(F(magi - start, 1000000), 0), 1)
        allowed = F(0) if part == 1 else max(F(20000), limit - limit * part // 1000 * 1000)
    ded = min(h["ira"], comp, allowed); income = base - ded; agi = income + taxable_ss(income)
    free = min(uc, 1020000) if y == 2020 and uc and round(agi) < 15000000 else 0
    return F(ded), agi + uc - free, line26, base - ded

RATE = [0, 0, 6, 16, 24, 28, 32, 35, 39, 42, 45, 48, 50]
def montana(gross, tax):
    """MCA 15-30-2340: gross household income and property tax."""
    net = max(gross - 1260000, 0); credit = min(max(tax - net * F(RATE[min(int(net // 100000), 12)], 1000), 0), 115000)
    return credit * (100 if gross < 3500000 else 40 if gross <= 3750000 else 30 if gross <= 4000000 else 20 if gross <= 4250000 else 10 if gross < 4500000 else 0) / 100
ssi = lambda pension: max(1160400 - max(pension - 24000, 0), 0)  # 2025: 967 a month, 20 a month left out

# ---------- the households ----------
DEP = ("student", "mother")
def facts(home):
    P = home["input"]["people"]; s = next(P[n] for n in DEP if n in P); g = lambda k: c(s.get(k))
    opt = lambda k: c(s[k]) if k in s else None
    return dict(year=home["period"], age=s["age"], box10=g("dependent_care_employer_benefits"), box1=max(g("employment_income") - g("dependent_care_employer_benefits") - g("traditional_401k_contributions"), 0),
        forfeited=g("dependent_care_employer_benefits_forfeited_or_carried_forward"), reported=opt("taxable_dependent_care_benefits_reported"), supplied=opt("taxable_dependent_care_benefits"),
        interest=g("taxable_interest_income"), exempt=g("tax_exempt_interest_income"), dividends=g("dividend_income") + g("qualified_dividend_income") + g("non_qualified_dividend_income"),
        ss=g("social_security_survivors") + g("social_security_retirement"), uc=g("unemployment_compensation"), ira=g("traditional_ira_contributions"), plan=bool(s.get("ira_active_participant")), spouse="partner" in P)

def recorded():
    L = __import__("yaml"); load = getattr(L, "CSafeLoader", L.SafeLoader); root = pathlib.Path(os.environ["COUNTDIR"])
    kinds = json.load(open(root / "kinds.json")); out = []
    for name in ("recorded.yaml", "steps.yaml"):
        for h in L.load(open(root / name), Loader=load):
            n = h["name"].split(" ")[0]; k, want = kinds[n]; h.update(id=n, kind=k, want=want, excluded="excludable" in k or k == "own child: claimed outside the home"); out.append(h)
    return out

def new(n=600):
    R = random.Random(1122226); out = []
    def m(lo, hi): v = R.randint(lo * 100, hi * 100); return v // 10000 * 10000 if R.random() < .35 else v
    types = ["toddler, no ids"] * 100 + ["student's toddler"] * 80 + ["student's toddler, disabled, claimed elsewhere"] * 80 + ["toddler, one id elsewhere"] * 60 + ["disabled brother"] * 120 + ["disabled adult sister"] * 40 + ["toddler, two other parents named"] * 40 + ["brother whose parent is at home"] * 40 + ["taxable amount entered"] * 40
    for i, t in enumerate(types):
        w = m(500, 7000) if R.random() < .75 else m(3000, 14000); b = min(w, m(100, 6500)); box1 = w - b
        s = {"age": R.choice([17, 18, 19, 20, 21, 22]), "is_full_time_student": True, "is_tax_unit_dependent": True, "employment_income": d(w), "dependent_care_employer_benefits": d(b)}
        ira = R.choice([w, w, w + m(10, 500), min(w + m(10, 2000), 900000), box1, m(100, 7000), max(w - m(10, 400), 0), 0])
        if ira: s["traditional_ira_contributions"] = d(ira)
        if R.random() < .4: s["taxable_interest_income"] = d(m(10, 9000))
        if R.random() < .3: s["social_security_survivors"] = d(m(6000, 32000))
        if R.random() < .2: s["ira_active_participant"] = True
        settled = t in ("toddler, two other parents named", "brother whose parent is at home", "taxable amount entered"); excluded = not settled and i % 2 == 0
        h = dict(period=2025, id=f"Z{i:04d}", kind="new: " + t, want=None, excluded=excluded)
        P = {"parent": {"age": 47, "is_tax_unit_head": True, "employment_income": 65000}, "student": s}; units = {"unit": {"members": ["parent", "student"]}}
        if t == "disabled brother": kid = {"age": R.randint(13, 17), "is_incapable_of_self_care": True, "is_tax_unit_dependent": True}
        elif t == "disabled adult sister": kid = {"age": R.randint(23, 40), "is_incapable_of_self_care": True, "is_tax_unit_dependent": True}
        elif t == "taxable amount entered":
            kid = {"age": R.randint(2, 16), "is_incapable_of_self_care": True, "is_tax_unit_dependent": True}
            s["employment_income"] = d(box1); del s["dependent_care_employer_benefits"]; s["taxable_dependent_care_benefits"] = d(b)
        elif t == "brother whose parent is at home": kid = {"age": R.randint(3, 12), "is_tax_unit_dependent": True}
        else: kid = {"age": R.randint(0, 5), "is_tax_unit_dependent": True}
        ids = {"student's toddler": (2, 0), "student's toddler, disabled, claimed elsewhere": (2, 0), "toddler, one id elsewhere": (9, 0), "toddler, two other parents named": (9, 8), "brother whose parent is at home": (1, 0)}.get(t)
        if ids:
            P["parent"]["person_id"], s["person_id"], kid["person_id"], kid["parent_1_id"] = 1, 2, 3, ids[0]
            if ids[1]: kid["parent_2_id"] = ids[1]
        P["kid"] = kid
        if "claimed elsewhere" in t:
            del kid["is_tax_unit_dependent"]; kid.update(is_incapable_of_self_care=True, claimed_as_dependent_on_another_return=True); units["kid_unit"] = {"members": ["kid"]}
        else: units["unit"]["members"].append("kid")
        h["input"] = dict(people=P, tax_units=units, marital_units={f"m_{p}": {"members": [p]} for p in P}, households={"home": {"members": list(P), "state_code": "TX"}})
        if not settled and R.random() < .12: s["taxable_dependent_care_benefits_reported"] = d(law(facts(h), excluded)[2])
        out.append(h)
    return out

MTI, DED, DAGI = "mt_elderly_homeowner_or_renter_credit_gross_household_income", "dependent_traditional_ira_deduction", "dependent_adjusted_gross_income"
def as_state(h, state, R):
    """The same home in another state, with a claimant of 70 (Virginia: a parent with low wages) in the parent's place."""
    f = facts(h); P = h["input"]["people"]
    if "mother" in P or "partner" in P or f["year"] != 2025: return None
    head = next(iter(P)); ded, agi, line26, _ = law(f); n = json.loads(json.dumps(h["input"])); unit = next(iter(n["tax_units"].values()))
    ident = {"person_id": P[head]["person_id"]} if "person_id" in P[head] else {}
    own = f["box1"] + max(f["box10"], line26) + f["interest"] + f["dividends"] + f["exempt"] + f["ss"]
    if state == "OK":
        pension = 5000000 + R.randint(-650000, 650000) - own + int(ded)
        if pension < 1200000: return None  # below 11,844 the claimant would get Supplemental Security Income
        n["people"][head] = {"age": 70, "is_tax_unit_head": True, "taxable_pension_income": d(pension), **ident}
        members = [p for p in unit["members"] if p == head or P[p].get("is_tax_unit_dependent")]
        def want(ex):
            dd, _, l26, _ = law(f, ex); income = pension + own - dd  # the household received excluded benefits too: Form 538-S, page 3
            return dict(ok_stc_gross_income=income / 100, ok_stc=F(40 * len(members)) if income <= 5000000 else F(0))
        unit.pop("income_tax_refundable_credits", None)
    elif state == "MT":
        if own - ded > 4600000: return None
        pension, tax = R.randint(1400000, 4400000), R.randint(30000, 400000)
        n["people"][head] = {"age": 70, "is_tax_unit_head": True, "taxable_pension_income": d(pension), "real_estate_taxes": d(tax), **ident}; unit["income_tax_refundable_credits"] = 0
        def want(ex):
            dd, _, l26, _ = law(f, ex); gross = pension + ssi(pension) + f["box1"] + l26 + f["interest"] + f["dividends"] + f["exempt"] + f["ss"] - dd
            return dict(mt_elderly_homeowner_or_renter_credit=montana(gross, tax) / 100)
    else:
        size = len(unit["members"]); wages = 1565000 + 550000 * (size - 1) - int(agi) + R.randint(-150000, 150000)
        if wages < 100000: return None
        n["people"][head] = {"age": 47, "is_tax_unit_head": True, "employment_income": d(wages), **ident}; next(n["people"][p] for p in DEP if p in P)["cost_of_attending_college"] = 30000
        unit.pop("income_tax_refundable_credits", None); want = lambda ex: {}
    for q in n["households"].values(): q["state_code"] = state
    return dict(period=2025, id=h["id"] + state, kind=h["kind"], input=n, excluded=h["excluded"], law={k: float(v) for k, v in want(h["excluded"]).items()}, other={k: float(v) for k, v in want(not h["excluded"]).items()} if unsettled(h) else None)

def college(h, R):
    """The same home with a parent who earns more and a student with college costs, for the Pell Grant."""
    P = h["input"]["people"]
    if "mother" in P or "partner" in P or h["period"] != 2025 or "parent" not in P: return None
    n = json.loads(json.dumps(h["input"])); n["people"]["parent"].update(employment_income=R.randint(30000, 90000)); n["people"]["parent"].pop("taxable_pension_income", None); n["people"]["parent"].pop("real_estate_taxes", None); n["people"]["parent"]["age"] = 47
    n["people"]["student"]["cost_of_attending_college"] = 30000
    for u in n["tax_units"].values(): u.pop("income_tax_refundable_credits", None)
    for q in n["households"].values(): q["state_code"] = "TX"
    return dict(period=2025, id=h["id"] + "ED", kind=h["kind"], input=n, excluded=h["excluded"], law={}, other=None)

def unsettled(h):
    """Benefits of a dependent who could have a qualifying person of their own, with neither line 26 nor the taxable amount entered."""
    f = facts(h); P = h["input"]["people"]
    if f["box10"] - f["forfeited"] <= 0 or f["reported"] is not None or f["supplied"] is not None: return False
    for n, p in P.items():
        if n in ("parent", "student", "claimant", "filer", "mother", "father", "partner"): continue
        one, two = p.get("parent_1_id", 0), p.get("parent_2_id", 0); at_home = {q.get("person_id") for m, q in P.items() if m != n and m != "father"}
        if p.get("is_incapable_of_self_care"): return True
        if p["age"] < 13 and not (one and two and one != two) and (not one or one == 2 or one not in at_home): return True
    return False

def outputs(h):
    s = h["id"][-2:]
    if s == "OK": return ["ok_stc", "ok_stc_gross_income", DED, DAGI]
    if s == "MT": return ["mt_elderly_homeowner_or_renter_credit", DED, DAGI]
    if s == "VA": return ["va_low_income_tax_credit", "va_income_tax_before_refundable_credits", "state_income_tax", "pell_grant", DAGI]
    if s == "ED": return ["pell_grant", DAGI]
    o = h.get("output") or {}; names = list(o) if "people" not in o else [MTI]
    return list(dict.fromkeys([*names, DED, DAGI]))

# ---------- one side ----------
def side(tree, homes, target, alone):
    from policyengine_us import CountryTaxBenefitSystem
    from policyengine_core.simulations import SimulationBuilder
    system = CountryTaxBenefitSystem(); homes = json.load(open(homes)); result = {}; missing = set()
    if alone: pick = random.Random(5).sample(homes, 90); groups = [[h] for h in pick]
    else:
        G = OrderedDict(); plain = {}
        def worked_out(k):  # an entry that replaces a formula for everybody in the run; the others hold their default where they are missing
            if k not in plain: v = system.get_variable(k); plain[k] = not v.formulas and not getattr(v, "adds", None) and not getattr(v, "subtracts", None)
            return not plain[k]
        for h in homes:
            i = h["input"]; key = (h["period"], tuple(outputs(h)), tuple(sorted({k for p in i["people"].values() for k in p if worked_out(k)})), tuple(sorted({(e, k) for e in i if e != "people" for u in i[e].values() for k in u})))
            G.setdefault(key, []).append(h)
        groups = [g[j:j + 400] for g in G.values() for j in range(0, len(g), 400)]
    t0 = time.time(); print(len(homes), "homes in", len(groups), "groups", flush=True)
    for number, g in enumerate(groups):
        S, starts = {}, []
        for i, h in enumerate(g):
            e = h["input"]
            for p, v in e["people"].items():
                v = dict(v)
                for k in ("person_id", "parent_1_id", "parent_2_id"):
                    if v.get(k): v[k] = i * 10 + v[k]
                S.setdefault("people", {})[f"h{i}_{p}"] = v
            for entity in e:
                if entity == "people": continue
                for u, v in e[entity].items(): S.setdefault(entity, {})[f"h{i}_{u}"] = {**v, "members": [f"h{i}_{p}" for p in v["members"]]}
            starts.append((len(e["people"]), len(e["tax_units"])))
        b = SimulationBuilder(); b.set_default_period(g[0]["period"]); sim = b.build_from_dict(system, S)
        for name in outputs(g[0]):
            variable = system.get_variable(name)
            if variable is None: missing.add(name); continue
            a = sim.calculate(name, g[0]["period"]); a = a.decode_to_str() if hasattr(a, "decode_to_str") else a
            person = variable.entity.is_person; at = 0
            for h, (np_, nt) in zip(g, starts):
                size = np_ if person else nt; v = a[at:at + size]; at += size
                result.setdefault(h["id"], {})[name] = [str(x) if isinstance(x, str) or a.dtype.kind in "SUO" else float(x) for x in v]
            assert at == len(a), (name, at, len(a))
        if number % 25 == 0: print(number, round(time.time() - t0), "s", flush=True)
    json.dump(result, open(target, "w")); print("done", len(result), round(time.time() - t0), "s; not in the model:", sorted(missing), flush=True)

# ---------- compare ----------
def compare(homes, main, new_):
    rows, T, gaps, moves, losers, equal = [], OrderedDict(), {}, {}, [], Counter()
    bad = []
    def tally(q, h, want, x, y, other=None):
        near = lambda v, w: v == w if isinstance(w, str) else abs(v - w) <= .021
        a, b = near(x, want), near(y, want); t = T.setdefault((q, h["kind"]), Counter()); t["all"] += 1; t["both" if a and b else "now" if b else "main" if a else "neither"] += 1
        further = not isinstance(want, str) and any(abs(y - w) > abs(x - w) + .021 for w in ([want] if other is None else [want, other]))
        t["further"] += further
        if a and not b or further: losers.append((q, h["id"], h["kind"], want, other, x, y))
        t["same as main"] += isinstance(want, str) and not a and not b and x == y
        if isinstance(want, str): return
        t["same as main"] += not a and not b and abs(x - y) <= .021
        for w in ([want] if other is None else [want, other]):
            if abs(y - w) > gaps.get(q, (0,))[0] + .001: gaps[q] = (round(abs(y - w), 2), h["id"], round(w, 2), round(x, 2), round(y, 2))
        if y - x < moves.get(q, [(0,), (0,)])[0][0]: moves.setdefault(q, [(0,), (0,)])[0] = (round(y - x, 2), h["id"], h["kind"], round(x, 2), round(y, 2))
        if y - x > moves.get(q, [(0,), (0,)])[1][0]: moves.setdefault(q, [(0,), (0,)])[1] = (round(y - x, 2), h["id"], h["kind"], round(x, 2), round(y, 2))
    for h in homes:
        X, Y = main[h["id"]], new_[h["id"]]; P = list(h["input"]["people"]); at = next(P.index(n) for n in DEP if n in P); state = h["id"][-2:]; wait = unsettled(h)
        if wait: equal["homes that wait"] += 1; equal["of them different from main"] += any(abs(u - v) > .021 for k in X for u, v in zip(X[k], Y[k]) if not isinstance(u, str))
        if state in ("OK", "MT"):
            for k, w in h["law"].items(): tally({"ok_stc": "Oklahoma credit", "ok_stc_gross_income": "Oklahoma income"}.get(k, "Montana credit"), h, w, X[k][0], Y[k][0], h["other"][k] if h["other"] else None)
            continue
        if state in ("VA", "ED"):
            where = "Virginia home: " if state == "VA" else "College home: "
            for k in X:
                if k != DAGI:
                    u, v = (X[k][at], Y[k][at]) if len(X[k]) == len(P) else (X[k][0], Y[k][0]); e = moves.setdefault(where + k, [(0,), (0,)]); equal[where + k + " moves"] += abs(v - u) > .021; equal[where + "all, " + k] += 1
                    if v - u < e[0][0]: e[0] = (round(v - u, 2), h["id"], h["kind"], round(u, 2), round(v, 2))
                    if v - u > e[1][0]: e[1] = (round(v - u, 2), h["id"], h["kind"], round(u, 2), round(v, 2))
            k = "va_low_income_tax_credit"; tax = "va_income_tax_before_refundable_credits"
            if k in X and tax in X and abs(Y[k][0] - X[k][0]) > .021 and abs(Y[tax][0] - X[tax][0]) <= .021: equal["Virginia homes: credit moves and tax doesn't"] += 1
            continue
        f = facts(h); L = law(f, h["excluded"]); O = law(f, not h["excluded"]) if wait else None
        tally("IRA deduction", h, float(L[0] / 100), X[DED][at], Y[DED][at], float(O[0] / 100) if O else None); tally("AGI", h, float(L[1] / 100), X[DAGI][at], Y[DAGI][at], float(O[1] / 100) if O else None)
        if h["want"] is not None:
            o = h["output"]; k = MTI if "people" in o else next(iter(o)); i = at if len(X[k]) == len(P) and k != "mt_elderly_homeowner_or_renter_credit" else 0
            tally("recorded result", h, h["want"], X[k][i], Y[k][i])
            mine = {DAGI: L[1], DED: L[0]}.get(k)
            if mine is not None and abs(float(mine / 100) - h["want"]) > .021: bad.append((h["id"], h["kind"], h["want"], round(float(mine / 100), 2)))
    print("\nlaw here against the recorded law, different:", len(bad), bad[:8])
    for q in dict.fromkeys(k[0] for k in T):
        print(f"\n## {q}\nkind | all | both | only now | only main | neither | same as main | further"); S = Counter()
        for (r, k), t in T.items():
            if r == q: S.update(t); print(k, "|", " | ".join(str(t[z]) for z in ("all", "both", "now", "main", "neither", "same as main", "further")))
        print("ALL |", " | ".join(str(S[z]) for z in ("all", "both", "now", "main", "neither", "same as main", "further")))
    print("\n", dict(equal)); index = {h["id"]: h for h in homes}
    print("\nlargest gap that stays (under either reading):"); [print(q, g) for q, g in gaps.items()]
    late = [n for n in ("Virginia home: va_low_income_tax_credit", "College home: pell_grant") if n in moves]; print("\nstate and college homes that move:", late)
    print("\nlargest moves:"); [print(q, m) for q, m in moves.items()]
    seen = {g[1] for g in gaps.values()} | {e[1] for q, m in moves.items() for e in m if len(e) > 1}
    print("\nentries of the homes named above:"); [print(i, json.dumps(index[i]["input"]["people"])) for i in sorted(seen)][:0]
    print("\nLOSERS:", len(losers)); [print(json.dumps(r)) for r in losers[:200]]
    return len(losers)

def main_():
    core = next(p for p in sys.path if "/runtime/core-" in p); root = pathlib.Path(os.environ["COUNTDIR"]); W.mkdir(parents=True, exist_ok=True); word = lambda n: (root / n).read_text().split()[0]
    git = lambda t, *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    for t, sha in (("main", word("main")), ("new", word("base"))):
        subprocess.run(["git", "init", "-q", str(W / t)], check=True)
        for _ in range(3):
            if not subprocess.run(["git", "-C", str(W / t), "fetch", "-q", "--depth", "8", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        git(W / t, "checkout", "-q", "FETCH_HEAD")
    git(W / "new", "apply", "--index", str(root / "change.patch")); print("new commit's tree:", git(W / "new", "write-tree") == word("tree.txt"), word("head"), "| main", word("main"), flush=True)
    R = random.Random(20251226); A, B = recorded(), new(); V = [q for h in A + B for s in ("OK", "MT") if (q := as_state(h, s, R))]; V += [q for h in [*A[:1700], *B] if (q := as_state(h, "VA", R))]; R2 = random.Random(20251227); V += [q for h in [*A[:1700], *B] if (q := college(h, R2))]
    homes = A + B + V; print(len(A), "recorded,", len(B), "new,", Counter(h["id"][-2:] for h in V), flush=True); json.dump(homes, open(W / "homes.tmp", "w"))
    def start(t, alone): return subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{core!r}, {str(W / t)!r}]\nos.chdir({str(W / t)!r})\nimport runpy\nrunpy.run_path({str(pathlib.Path(__file__).resolve())!r}, run_name='count')['side']({str(W / t)!r}, {str(W / 'homes.tmp')!r}, {str(W / (t + ('-alone' if alone else '') + '.tmp'))!r}, {alone})"])
    jobs = [start("main", False), start("new", False)]; codes = [j.wait() for j in jobs]; print("codes", codes, flush=True)
    if any(codes): sys.exit(1)
    j = start("new", True); j.wait(); X, Y = json.load(open(W / "main.tmp")), json.load(open(W / "new.tmp"))
    solo = json.load(open(W / "new-alone.tmp")); off = [(i, k) for i, r in solo.items() for k in r if any((abs(u - v) > .011) if not isinstance(u, str) else u != v for u, v in zip(r[k], Y[i][k]))]; print("homes run alone:", len(solo), "different from the group run:", len(off), off[:5])
    left = compare(homes, X, Y)
    try:
        t = W / "new"; subprocess.run(["git", "-C", str(t), "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "t"], check=True)
        r = subprocess.run(["uvx", "--from", "policyengine-core", "policyengine-core", "check-formulas", "--base-ref", word("main")], cwd=t, capture_output=True, text=True, timeout=600); print("\ncheck-formulas rc", r.returncode, (r.stdout + "\n--\n" + r.stderr)[-6000:])
    except Exception as e: print("\ncheck-formulas not run:", repr(e)[:500])
    print("SUMMARY: losers", left)

if __name__ == "__main__": main_()
