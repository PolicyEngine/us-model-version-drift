"""On a GitHub runner: the reader's own draw of households, main against the new commit, with the law worked out here in whole cents. Prints counts and at most 200 rows."""
import json, os, pathlib, random, subprocess, sys, time
from collections import Counter, OrderedDict
from fractions import Fraction as F
W = pathlib.Path("/w/reader-run")
LIM = {2019: 6000, 2020: 6000, 2022: 6000, 2023: 6500, 2024: 7000, 2025: 7000, 2026: 7500}
START = {2019: 64000, 2020: 65000, 2022: 68000, 2023: 73000, 2024: 77000, 2025: 79000, 2026: 81000}
CAP = {2026: 7500}
DED, AGI, MT = "dependent_traditional_ira_deduction", "dependent_adjusted_gross_income", "mt_elderly_homeowner_or_renter_credit"

def ss86(other, ss):
    prov = other + F(ss, 2)
    first = min(F(ss, 2), max(prov - 2500000, 0) / 2)
    if prov <= 3400000: return first
    return min(ss * F(85, 100), (prov - 3400000) * F(85, 100) + min(F(450000), first))

def law(x, taxed):
    """x: cents. taxed: the taxable part of the benefits (Form 2441 line 26)."""
    y = x["y"]; pay = x["box1"] + taxed; rest = x["int"] + x["div"]; cap = LIM[y] * 100
    if x["plan"]:
        m = pay + rest + x["uc"]; m = round(m + ss86(m, x["ss"])); over = m - START[y] * 100
        if over >= 1000000: cap = 0
        elif over > 0: cap = max(cap - (F(cap * over, 1000000) // 1000) * 1000, 20000)
    ded = min(x["ira"], pay, cap); a = pay + rest - ded; a = a + ss86(a + x["uc"], x["ss"])
    out = min(x["uc"], 1020000) if y == 2020 and a < 15000000 else 0
    return F(ded), a + x["uc"] - out

def mtcredit(gross, tax):
    inc = max(gross - 1260000, 0); assert inc >= 1200000
    c = min(max(tax - inc * F(5, 100), 0), 115000)
    return c * (1 if gross < 3500000 else F(4, 10) if gross <= 3750000 else F(3, 10) if gross <= 4000000 else F(2, 10) if gross <= 4250000 else F(1, 10) if gross < 4500000 else 0)

KIDS = {  # who else is at home, and whether the entries leave a possible qualifying person of the dependent's own
    "nobody": (None, False), "child 12, no ids": (dict(age=12), True), "child 13": (dict(age=13), False), "child 5, student's": (dict(age=5, parent_1_id=2), True),
    "child 3, parent at home": (dict(age=3, parent_1_id=1), False), "child 4, one id elsewhere": (dict(age=4, parent_1_id=9), True), "child 4, two ids elsewhere": (dict(age=4, parent_1_id=9, parent_2_id=8), False),
    "child 7, the same id twice": (dict(age=7, parent_1_id=9, parent_2_id=9), True), "brother 16, disabled": (dict(age=16, is_incapable_of_self_care=True), True), "grandmother, disabled": (dict(age=80, is_incapable_of_self_care=True), True),
    "toddler, disabled, claimed elsewhere": (dict(age=2, parent_1_id=2, is_incapable_of_self_care=True, claimed_as_dependent_on_another_return=True), True)}

def draw(n):
    R = random.Random(906132650); H = []
    m = lambda lo, hi: (lambda v: v // 5000 * 5000 if R.random() < .3 else v)(R.randint(lo * 100, hi * 100))
    for i in range(n):
        kind = R.choice([*KIDS, "nobody"]); kid, open_ = KIDS[kind]; y = R.choice([2019, 2020, 2022, 2023, 2024, 2025, 2025, 2025, 2026])
        none = R.random() < .08; box1 = m(0, 9000); b = 0 if none else m(100, 7000)
        x = dict(y=y, box1=box1, b=b, int=m(5, 9000) if R.random() < .4 else 0, div=0, ss=m(5000, 33000) if R.random() < .3 else 0, uc=0, plan=R.random() < .25)
        if x["plan"] and R.random() < .6: x["int"] = 0; x["box1"] = box1 = max(START[y] * 100 + R.randint(-200000, 1200000) - R.choice([0, b]) - (x["ss"] * 85 // 100), 100000)
        if y == 2020 and R.random() < .5: x["uc"] = m(1000, 12000); x["div"] = R.randint(1400, 1499) * 10000; x["plan"] = False; x["ss"] = 0; x["box1"] = box1 = m(500, 9000)
        x["ira"] = R.choice([0, box1, box1 + b, box1 + b, box1 + b // 2, m(100, 7500), box1 + b + 1, max(box1 + b - 1, 0)]); x["ira"] = min(x["ira"], 900000)
        rep = None
        if b and R.random() < .25: rep = R.choice([0, b, b // 2])
        waits = bool(b and rep is None and open_)
        full = b if rep is None else rep; out_ = max(b - min(CAP.get(y, 5000) * 100, box1), 0)
        state = R.choice(["TX", "OK", "MT"]) if y == 2025 else R.choice(["TX", "MT"]) if y in (2022, 2023, 2024) else "TX"
        if x["plan"] and box1 > 3000000: state = "TX"
        s = dict(age=R.choice([17, 18, 19, 20, 21, 22]), is_full_time_student=True, is_tax_unit_dependent=True, person_id=2, employment_income=(box1 + b) / 100)
        for k, v in (("dependent_care_employer_benefits", b), ("traditional_ira_contributions", x["ira"]), ("taxable_interest_income", x["int"]), ("qualified_dividend_income", x["div"]), ("social_security_survivors", x["ss"]), ("unemployment_compensation", x["uc"])):
            if v: s[k] = v / 100
        if x["plan"]: s["ira_active_participant"] = True
        if rep is not None: s["taxable_dependent_care_benefits_reported"] = rep / 100
        reads = [full, out_] if waits else [full]; L = [law(x, t) for t in reads]; pension = tax = 0; unit = {}
        own = box1 + b + x["int"] + x["ss"]
        if state == "OK":
            pension = 5000000 - own + int(L[0][0]) + R.choice([0, 1, -1, R.randint(-700000, 700000)])
            if pension < 1500000: state = "TX"
        if state == "MT":
            pension, tax = m(26000, 40000), m(500, 4000); unit = {"income_tax_refundable_credits": 0}
        parent = dict(age=47, is_tax_unit_head=True, person_id=1, employment_income=65000) if state == "TX" else dict(age=70, is_tax_unit_head=True, person_id=1, taxable_pension_income=pension / 100)
        if state == "MT": parent["real_estate_taxes"] = tax / 100
        P = {"parent": parent, "student": s}; T = {"u": dict(members=["parent", "student"], **unit)}
        if kid:
            P["kid"] = dict(kid, person_id=3)
            if "claimed elsewhere" in kind: T["k"] = dict(members=["kid"], **unit)
            else: P["kid"]["is_tax_unit_dependent"] = True; T["u"]["members"].append("kid")
        want = [{DED: float(d) / 100, AGI: float(a) / 100} for d, a in L]
        for w, (d, a), t in zip(want, L, reads):
            if state == "OK": g = pension + own - d; w["ok_stc_gross_income"] = float(g) / 100; w["ok_stc"] = 40.0 * len(T["u"]["members"]) if g <= 5000000 else 0.0
            if state == "MT": w[MT] = float(mtcredit(pension + box1 + t + x["int"] + x["ss"] - d, tax)) / 100
        H.append(dict(id=f"R{i:04d}", y=y, state=state, kind=kind, waits=waits, none=not b, want=want, people=P, units=T, size=len(P)))
    return H

def recorded():
    """The 5,486 and 600 households of the change's own count: only their entries are used."""
    sys.path.insert(0, os.environ["COUNTDIR"]); import count_remote as C
    A, B = C.recorded(), C.new(); keep = []; mine = 0; theirs = 0
    for h in A + B:
        P = h["input"]["people"]; dep = next(n for n in C.DEP if n in P); s = P[dep]; ids = {p.get("person_id"): n for n, p in P.items() if p.get("person_id") and n != "father"}
        got = round(100 * (s.get("dependent_care_employer_benefits") or 0)) - round(100 * (s.get("dependent_care_employer_benefits_forfeited_or_carried_forward") or 0)) > 0
        entered = "taxable_dependent_care_benefits_reported" in s or "taxable_dependent_care_benefits" in s
        can = False
        for n, p in P.items():
            if n in (dep, "father"): continue
            one, two = p.get("parent_1_id") or 0, p.get("parent_2_id") or 0; named = [q for q in (one, two) if q]
            if p.get("is_incapable_of_self_care"): can = True
            elif p.get("age", 40) < 13:
                if s.get("person_id") in named: can = True
                elif len(set(named)) < 2 and not any(q in ids for q in named): can = True
        mine += got and not entered and can; theirs += C.unsettled(h)
        if h["kind"] in ("child under 13 at home, benefits taxable", "own child under 13 at home, benefits excludable"):
            keep.append(dict(id=h["id"], y=h["period"], state="TX", kind=h["kind"], waits=True, none=False, people=P, units=h["input"]["tax_units"], size=len(P), dep=list(P).index(dep), want=[{AGI: float(q) / 100} for q in (C.law(C.facts(h))[1], C.law(C.facts(h), True)[1])], excluded=h["excluded"]))
    print("homes of the change's count that wait, by my reading of the entries:", mine, "| by its script:", theirs, "| of", len(A) + len(B), flush=True)
    return keep

def side(tree, homes, target):
    from policyengine_us import CountryTaxBenefitSystem
    from policyengine_core.simulations import SimulationBuilder
    system = CountryTaxBenefitSystem(); homes = json.load(open(homes)); G = OrderedDict(); res = {}
    calc = {}
    def worked(k):
        if k not in calc: v = system.get_variable(k); calc[k] = bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))
        return calc[k]
    for h in homes: G.setdefault((h["y"], h["state"], tuple(sorted({k for p in h["people"].values() for k in p if worked(k)})), tuple(sorted({k for u in h["units"].values() for k in u}))), []).append(h)
    t = time.time(); print(len(homes), "homes in", len(G), "groups", flush=True)
    for (y, state, *_), g in G.items():
        S = dict(people={}, tax_units={}, marital_units={}, households={}); at = []; pn = tn = 0
        for i, h in enumerate(g):
            for n, p in h["people"].items():
                p = dict(p)
                for k in ("person_id", "parent_1_id", "parent_2_id"):
                    if p.get(k): p[k] = i * 10 + p[k]
                S["people"][f"h{i}_{n}"] = p; S["marital_units"][f"h{i}_{n}"] = {"members": [f"h{i}_{n}"]}
            for u, v in h["units"].items(): S["tax_units"][f"h{i}_{u}"] = {**v, "members": [f"h{i}_{q}" for q in v["members"]]}
            S["households"][f"h{i}"] = {"members": [f"h{i}_{n}" for n in h["people"]], "state_code": state}
            at.append((pn, tn)); pn += len(h["people"]); tn += len(h["units"])
        b = SimulationBuilder(); b.set_default_period(y); sim = b.build_from_dict(system, S)
        names = [DED, AGI, "income_tax", "medicaid_magi"] + (["household_net_income"] if (y, state) == (2025, "TX") else []) + (["ok_stc", "ok_stc_gross_income"] if state == "OK" else [MT] if state == "MT" else [])
        for name in names:
            try: a = sim.calculate(name, y)
            except Exception as e: res.setdefault("failed", {})[f"{name} {y}"] = repr(e)[:160]; continue
            e = system.get_variable(name).entity
            for i, h in enumerate(g):
                p0, t0 = at[i]; k = p0 + h.get("dep", 1) if e.is_person and name in (DED, AGI) else p0 if e.is_person else t0 if e.key == "tax_unit" else i
                res.setdefault(h["id"], {})[name] = float(a[k])
        print(y, state, len(g), round(time.time() - t), "s", flush=True)
    json.dump(res, open(target, "w"))

def main_():
    root = pathlib.Path(os.environ["COUNTDIR"]); W.mkdir(parents=True, exist_ok=True); word = lambda n: (root / n).read_text().split()[0]; core = next(p for p in sys.path if "/runtime/core-" in p)
    git = lambda t, *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    for t in ("main", "new"):
        subprocess.run(["git", "init", "-q", str(W / t)], check=True)
        for _ in range(3):
            if not subprocess.run(["git", "-C", str(W / t), "fetch", "-q", "--depth", "2", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        git(W / t, "checkout", "-q", "FETCH_HEAD")
    git(W / "new", "apply", "--index", str(root / "change.patch")); print("tree is the new commit's:", git(W / "new", "write-tree") == word("tree.txt"), word("head"), "against", word("base"), flush=True)
    H = draw(3600); K = recorded(); json.dump(H + K, open(W / "homes.tmp", "w"))
    go = lambda t: subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{core!r}, {str(W / t)!r}]\nos.chdir({str(W / t)!r})\nimport runpy\nrunpy.run_path({str(pathlib.Path(__file__).resolve())!r}, run_name='reader')['side']({str(W / t)!r}, {str(W / 'homes.tmp')!r}, {str(W / (t + '.tmp'))!r})"])
    jobs = [go("main"), go("new")]; codes = [j.wait() for j in jobs]; print("codes", codes, flush=True)
    if any(codes): sys.exit(1)
    X, Y = json.load(open(W / "main.tmp")), json.load(open(W / "new.tmp")); print("failed:", X.pop("failed", {}), Y.pop("failed", {}))
    T, losers, gap, waitmove, moved_none, big = OrderedDict(), [], {}, Counter(), 0, {}
    for h in H:
        x, y = X[h["id"]], Y[h["id"]]
        if h["waits"]:
            waitmove["waiting homes"] += 1
            for k in x: waitmove[k + " moves"] += abs(x[k] - y[k]) > .021
        if h["none"]: waitmove["homes without benefits"] += 1; moved_none += any(abs(x[k] - y[k]) > .021 for k in x)
        for k in h["want"][0]:
            for r, w in enumerate(h["want"]):
                a, b = abs(x[k] - w[k]) <= .021, abs(y[k] - w[k]) <= .021
                t = T.setdefault((k, "waits, benefits " + ("excluded" if r else "taxable") if h["waits"] else "settled"), Counter()); t["n"] += 1; t["both" if a and b else "now" if b else "main" if a else "neither"] += 1
                far = abs(y[k] - w[k]) > abs(x[k] - w[k]) + .021; t["further"] += far
                if a and not b or far or (not h["waits"] and not b): losers.append([k, h["id"], h["y"], h["state"], h["kind"], round(w[k], 2), round(x[k], 2), round(y[k], 2), h["people"]])
                if abs(y[k] - w[k]) > gap.get(k, [0])[0] + .02: gap[k] = [round(abs(y[k] - w[k]), 2), h["id"], h["y"], h["kind"]]
            d = round(y[k] - x[k], 2); big.setdefault(k, [0, 0]); big[k] = [min(big[k][0], d), max(big[k][1], d)]
    print("\nresult | group | homes | right in both | only now | only on main | neither | further")
    for (k, g), t in T.items(): print(k, "|", g, "|", " | ".join(str(t[z]) for z in ("n", "both", "now", "main", "neither", "further")))
    print("by kind:", dict(Counter(h["kind"] for h in H))); print("by year and state:", dict(Counter(f"{h['y']} {h['state']}" for h in H)))
    print("waiting homes against main:", dict(waitmove), "| homes without benefits that move:", moved_none); print("largest gap at the new commit, either reading:", gap); print("largest moves:", big)
    c = Counter()
    for h in K:
        x, y = X[h["id"]][AGI], Y[h["id"]][AGI]; tax, ex = h["want"][0][AGI], h["want"][1][AGI]; lawful = ex if h["excluded"] else tax
        c["homes"] += 1; c["moves with the wait"] += abs(x - y) > .021; c["without the wait: comes right"] += abs(tax - lawful) <= .021 < abs(x - lawful); c["without the wait: further from the law"] += abs(tax - lawful) > abs(x - lawful) + .021
    print("the 600 with a child under 13:", dict(c)); print("LOSERS AND SETTLED HOMES THAT STAY WRONG:", len(losers))
    for r in losers[:60]: print(json.dumps(r))
if __name__ == "__main__": main_()
