"""On a GitHub runner: made-up homes with a dependent's own care benefits, at main, at the commit before this one ("before") and at the new one.
Open benefits: every result at the new commit must be main's, to the last stored bit. No open benefits: every result must be that of "before". Prints counts and at most 200 rows."""
import json, os, pathlib, random, subprocess, sys, time, traceback
from collections import Counter, OrderedDict

W = pathlib.Path("/w/count-run"); YEARS = range(2019, 2027)
DED, DAGI, UC = "dependent_traditional_ira_deduction", "dependent_adjusted_gross_income", "taxable_unemployment_compensation"
PERSON = [DED, DAGI, UC, "dependent_taxable_ss_magi", "dependent_taxable_social_security", "dependent_taxable_uc_agi", "dependent_tax_exempt_social_security", "dependent_gross_income", "dependent_income_tax", "taxable_dependent_care_benefits"]
MORE = ["mt_elderly_homeowner_or_renter_credit_gross_household_income", "mt_elderly_homeowner_or_renter_credit", "pell_grant", "filing_status", "adjusted_gross_income", "medicaid_magi", "ok_stc_gross_income", "ok_stc", "va_low_income_tax_credit", "income_tax", "state_income_tax", "household_state_income_tax", "household_net_income"]
TOLD = [UC, DED, DAGI, "income_tax", "dependent_income_tax", "state_income_tax", "household_net_income"]
d = lambda c: c / 100

# ---------- the limits, from main's own parameters ----------
def limits(target):
    from policyengine_us import CountryTaxBenefitSystem
    P = CountryTaxBenefitSystem().parameters; out = {}
    for y in YEARS:
        p = P(f"{y}-01-01").gov.irs; f = p.ald.ira.phase_out; t = p.social_security.taxability.threshold; u = p.unemployment_compensation.exemption; q = lambda v: round(min(float(v), 1e9) * 100)
        def scalar(v):
            try: return q(v)
            except TypeError: return q(v["SINGLE"])
        out[y] = dict(start=q(f.start["SINGLE"]), width=q(f.width["SINGLE"]), sep_start=q(f.start["SEPARATE"]), sep_width=q(f.width["SEPARATE"]), ira=q(p.gross_income.retirement_contributions.limit.ira), base=scalar(t.base.main), adjusted=scalar(t.adjusted_base.main), cutoff=scalar(u.cutoff))
    json.dump(out, open(target, "w")); print("limits", out, flush=True)

# ---------- the homes ----------
def step(value, up):
    """the next amount that 32 bits can store"""
    import numpy as np
    return float(np.nextafter(np.float32(value), np.float32(np.inf if up else -np.inf)))

def student(R, y, L):
    """entries of the dependent, the limit they aim at and the side they are on"""
    m = lambda lo, hi: (lambda v: v // 10000 * 10000 if R.random() < .3 else v)(R.randint(lo * 100, hi * 100))
    aims = {"start of the phaseout": 14, "end of the phaseout": 28, "$10 step of the phaseout": 22, "Social Security limit": 14, "compensation": 12, "separate phaseout": 5, "none": 5}
    if y == 2020: aims = {"2020 cutoff": 38, "start of the phaseout": 8, "end of the phaseout": 16, "$10 step of the phaseout": 12, "Social Security limit": 10, "compensation": 8, "separate phaseout": 4, "none": 4}
    aim = R.choices(list(aims), list(aims.values()))[0]; side = R.choice(["cent below", "at", "cent above", "stored step below", "stored step above"]); with_b = R.random() < .5
    e = Counter(); b = max(m(50, 6000), 5000); k = m(0, 3000) if R.random() < .5 else 0; ss = 0; plan = False; ira = 0; free = R.choice(["taxable_interest_income", "non_qualified_dividend_income", "qualified_dividend_income", "employment_income"])
    counted = b if with_b else 0
    def fill(total, share):
        """spreads the income over its parts; the free part takes what is left"""
        box1 = int(total * R.uniform(*share)); e["employment_income"] = box1 + b + k; left = total - counted - box1
        for n in ("taxable_interest_income", "qualified_dividend_income", "non_qualified_dividend_income", "short_term_capital_gains", "tax_exempt_interest_income"):
            if n != free and left > 20000 and R.random() < .4 and not (n == "tax_exempt_interest_income" and aim != "Social Security limit"): v = R.randint(100, max(int(left * .7), 101)); e[n] += v; left -= v
        e[free] += left
    if aim in ("2020 cutoff", "start of the phaseout", "end of the phaseout", "$10 step of the phaseout"):
        total = L["cutoff"] if aim == "2020 cutoff" else L["start"] if aim.startswith("start") else L["start"] + L["width"] if aim.startswith("end") else L["start"] + round(R.randint(1, L["ira"] // 1000 - 1) * 1000 * L["width"] / L["ira"])
        if R.random() < .25: ss = R.randint(60, 300) * 10000; total -= ss * 85 // 100
        fill(total, (.2, .95) if counted + 100000 < total * .05 else (.2, .85))
        if aim == "2020 cutoff":
            e["unemployment_compensation"] = R.choice([1020000, 1020000, 1019999, 1020001, m(500, 20000), m(500, 20000)]); ira = m(100, 6000) if R.random() < .15 else 0; plan = R.random() < .1
        else: plan = True; ira = L["ira"] if R.random() < .7 else m(100, L["ira"] // 100)
    elif aim == "Social Security limit":
        ss = R.randint(60, 340) * 10000; total = R.choice([L["base"], L["adjusted"]]) - ss // 2; b = min(b, total // 4); counted = b if with_b else 0; fill(total, (.1, .7)); ira = m(100, 4000) if R.random() < .2 else 0
    elif aim == "separate phaseout":
        b = min(b, 250000); counted = b if with_b else 0; k = min(k, 50000); plan = True; ira = L["ira"] if R.random() < .5 else m(100, 5000)
        fill(L["sep_start"] + R.choice([L["sep_width"], R.randint(300, 990) * 1000]), (.3, .6))
    else:
        box1 = m(300, 9000); e["employment_income"] = box1 + b + k; free = "traditional_ira_contributions_desired"; ira = R.choice([box1, box1 + b]) if aim == "compensation" else m(0, 7000)
        if R.random() < .4: e["taxable_interest_income"] = m(10, 14000)
        if R.random() < .3: ss = R.randint(60, 300) * 10000
        plan = R.random() < .3
    if ira: e["traditional_ira_contributions_desired"] = ira
    if aim != "none": e[free] += {"cent below": -1, "cent above": 1}.get(side, 0)
    if min(e.values(), default=0) < 0 or e["employment_income"] < b + k: return None
    v = {n: d(c) for n, c in e.items() if c}
    if aim != "none" and side.startswith("stored") and v.get(free): v[free] = step(v[free], side.endswith("above"))
    v.setdefault("employment_income", 0.0)
    v.update(age=R.choice([17, 18, 19, 20, 21, 22, 23]), is_full_time_student=True, dependent_care_employer_benefits=d(b), traditional_401k_contributions=d(k), social_security_survivors=d(ss), ira_active_participant=plan)
    if R.random() < .1: v["cost_of_attending_college"] = 24000
    return v, aim, side if aim != "none" else "none"

def kid(R, kind):
    """(entries, in the claimant's unit)"""
    toddler = lambda **more: dict(age=R.randint(0, 12), **more); away = lambda k: dict(k, claimed_as_dependent_on_another_return=True)
    return {"own toddler": lambda: (away(toddler(parent_1_id=2)), False), "own toddler, disabled": lambda: (away(toddler(parent_1_id=2, is_incapable_of_self_care=True)), False),
        "one id elsewhere": lambda: (toddler(parent_1_id=9), True) if R.random() < .5 else (away(toddler(parent_1_id=9)), False), "no ids": lambda: (toddler(), True),
        "disabled brother": lambda: (dict(age=R.randint(13, 17), is_incapable_of_self_care=True), True), "disabled sister": lambda: (dict(age=R.randint(23, 40), is_incapable_of_self_care=True), True),
        "two ids elsewhere": lambda: (toddler(parent_1_id=9, parent_2_id=8), True), "claimant's child": lambda: (toddler(parent_1_id=1), True)}[kind]()
MAYBE = ["own toddler", "own toddler", "one id elsewhere", "one id elsewhere", "no ids", "no ids", "disabled brother", "disabled sister", "own toddler, disabled"]

def home(R, y, L, group):
    while (s := student(R, y, L)) is None: pass
    s, aim, side = s; b = s["dependent_care_employer_benefits"]; people = OrderedDict(); unit, others = ["claimant", "student"], []; kind = ""
    state = R.choices(["TX", "OK", "MT", "VA", "NY", "CA"], [70, 6, 6, 6, 6, 6])[0] if y <= 2021 else R.choice(["TX", "OK", "OK", "MT", "MT", "VA", "NY", "CA", "AL", "WI", "MI", "MN", "AZ", "VT", "NJ", "GA", "MD", "IL"])
    if state in ("OK", "MT") or R.random() < .1: people["claimant"] = {"age": 70, "employment_income": 0.0, "taxable_private_pension_income": d(R.randint(1000000, 5000000)), "real_estate_taxes": d(R.randint(30000, 400000))}
    else: people["claimant"] = {"age": 47, "employment_income": float(R.choice([R.randint(15000, 60000), R.randint(30000, 130000), 220000]))}
    people["student"] = s; k = None
    if group in ("open", "sibling"): kind = R.choice(MAYBE); k = kid(R, kind)
    else:
        kind = R.choice(["no benefits"] * 4 + ["reported"] * 5 + ["nobody else", "two ids elsewhere", "claimant's child", "forfeited"])
        if kind == "nobody else": pass
        elif kind in ("two ids elsewhere", "claimant's child"): k = kid(R, kind)
        else:
            k = kid(R, R.choice(MAYBE + ["two ids elsewhere", "claimant's child"]))
            if kind == "no benefits": s["employment_income"] = max(round(s["employment_income"] - b, 2), 0.0); s["dependent_care_employer_benefits"] = 0.0
            elif kind == "forfeited": s["dependent_care_employer_benefits_forfeited_or_carried_forward"] = b
            else: s["taxable_dependent_care_benefits_reported"] = R.choice([0.0, 0.0, b, b, round(b * R.random(), 2), b + 500])
    if k:
        people["kid"] = k[0]; (unit if k[1] else others).append("kid")
    if group == "sibling":
        while (z := student(R, y, L)) is None or z[1] == "separate phaseout": pass
        z = z[0]; z["employment_income"] = max(round(z["employment_income"] - z["dependent_care_employer_benefits"], 2), 0.0); z["dependent_care_employer_benefits"] = 0.0; people["sibling"] = z; unit.append("sibling")
    couple = aim == "separate phaseout"
    if couple: people["partner"] = {"age": 22, "employment_income": 30000.0}; others.append("partner")
    ids = {"claimant": 1, "student": 2, "kid": 3, "sibling": 4, "partner": 5}
    for n, p in people.items(): p["person_id"] = ids[n]; p["tax_unit_role_input"] = "HEAD" if n == "claimant" or n in others else "DEPENDENT"
    return dict(year=y, group=group, kind=kind, aim=aim, side=side, state=state, people=people, units=[unit, *[[o] for o in others]], couples=[["student", "partner"]] + [[n] for n in people if n not in ("student", "partner")] if couple else [[n] for n in people])

def low_pension(R):
    """Oklahoma, 2025: a claimant of 70 with a pension under $12,000 and a student whose benefits are all taxable; income near the credit's $50,000. The lawful credit, by hand."""
    pension = R.randint(30000, 1184000); want_income = 5000000 + R.randint(-650000, 650000); b = R.randint(10000, 500000); box1 = R.randint(50000, 700000); compensation = box1 + b
    ira = R.choice([compensation, compensation, box1 + R.randint(0, b), R.randint(10000, 700000)]); ded = min(ira, compensation, 700000)
    supplement = 1160400 - max(pension - 24000, 0)  # Supplemental Security Income: $967 a month, less the pension above $20 a month
    interest = want_income - pension - supplement - compensation + ded; income = pension + supplement + compensation + interest - ded
    if interest < 0: return low_pension(R)
    s = dict(age=20, is_full_time_student=True, employment_income=d(box1 + b), dependent_care_employer_benefits=d(b), taxable_interest_income=d(interest), traditional_ira_contributions_desired=d(ira), traditional_401k_contributions=0.0, social_security_survivors=0.0, ira_active_participant=False, person_id=2, tax_unit_role_input="DEPENDENT")
    c = {"age": 70, "employment_income": 0.0, "taxable_private_pension_income": d(pension), "person_id": 1, "tax_unit_role_input": "HEAD"}
    return dict(year=2025, group="low pension", kind="", aim="none", side="none", state="OK", people={"claimant": c, "student": s}, units=[["claimant", "student"]], couples=[["claimant"], ["student"]], law=[income / 100, 80.0 if income <= 5000000 else 0.0])

def named():
    """the homes of the report"""
    out = []; uc = dict(employment_income=81000.0, dependent_care_employer_benefits=1000.0, taxable_interest_income=69999.99, unemployment_compensation=10200.0, traditional_401k_contributions=0.0, ira_active_participant=False)
    ira = dict(employment_income=91000.02, dependent_care_employer_benefits=1000.0, traditional_401k_contributions=1000.05, taxable_interest_income=0.02, traditional_ira_contributions_desired=7000.0, ira_active_participant=True)
    for y, e in ((2020, uc), (2025, ira)):
        for i, who in ((2, "own child"), (9, "one id elsewhere")):
            for reported in (None, 1000.0, 0.0):
                s = dict(e, age=22, is_full_time_student=True, social_security_survivors=0.0, person_id=2, tax_unit_role_input="DEPENDENT")
                if reported is not None: s["taxable_dependent_care_benefits_reported"] = reported
                P = {"claimant": {"age": 47, "employment_income": 220000.0, "person_id": 1, "tax_unit_role_input": "HEAD"}, "student": s, "kid": {"age": 2, "parent_1_id": i, "person_id": 3, "tax_unit_role_input": "HEAD", "claimed_as_dependent_on_another_return": True}}
                out.append(dict(year=y, group="named open" if reported is None else "named entered", kind=f"{who}, line 26 {reported}", aim="report", side="", state="TX", people=P, units=[["claimant", "student"], ["kid"]], couples=[[n] for n in P]))
    s = dict(age=18, is_full_time_student=True, employment_income=5500.0, dependent_care_employer_benefits=2000.0, taxable_interest_income=12000.0, social_security_survivors=24000.0, traditional_ira_contributions_desired=3000.0, cost_of_attending_college=24000, traditional_401k_contributions=0.0, ira_active_participant=False, person_id=2, tax_unit_role_input="DEPENDENT")
    P = {"claimant": {"age": 47, "employment_income": 60000.0, "person_id": 1, "tax_unit_role_input": "HEAD"}, "student": s, "kid": {"age": 2, "parent_1_id": 1, "person_id": 3, "tax_unit_role_input": "DEPENDENT"}}
    out.append(dict(year=2025, group="named grant", kind="Virginia student grant", aim="report", side="", state="VA", people=P, units=[list(P)], couples=[[n] for n in P])); return out

def draw():
    L = {int(y): v for y, v in json.load(open(W / "limits.tmp")).items()}; R = random.Random(1227112); H = []
    for y in YEARS: H += [home(R, y, L[y], "open") for _ in range(900 if y == 2020 else 450)] + [home(R, y, L[y], "settled") for _ in range(450)] + [home(R, y, L[y], "sibling") for _ in range(60)]
    for y in (2020, 2022, 2025):  # contributions entered as made, which replaces the formula for everybody in the run
        for g in ("open", "settled"):
            for _ in range(100):
                h = home(R, y, L[y], g); s = h["people"]["student"]; s["traditional_ira_contributions"] = s.pop("traditional_ira_contributions_desired", 0.0); h["entered"] = "contributions"; H.append(h)
    for y in (2020, 2025):  # the taxable amount entered itself, which does the same
        for _ in range(60):
            h = home(R, y, L[y], "open"); s = h["people"]["student"]; s["taxable_dependent_care_benefits"] = R.choice([0.0, s["dependent_care_employer_benefits"]]); h.update(entered="taxable amount", group="settled", kind="taxable amount entered"); H.append(h)
    H += named() + [low_pension(R) for _ in range(400)]
    for i, h in enumerate(H): h["id"] = i
    json.dump(H, open(W / "homes.tmp", "w")); return H

# ---------- one side ----------
def side(homes, target, alone):
    from policyengine_us import CountryTaxBenefitSystem
    from policyengine_core.simulations import SimulationBuilder
    system = CountryTaxBenefitSystem(); homes = json.load(open(homes)); result = {}; t0 = time.time(); names = [n for n in PERSON + MORE if system.get_variable(n) is not None]; print("not in the model:", [n for n in PERSON + MORE if n not in names], flush=True)
    if alone: homes = random.Random(3).sample([h for h in homes if h["group"] == "open"], 14) + random.Random(4).sample([h for h in homes if h["group"] == "settled" and not h.get("entered")], 6); groups = [[h] for h in homes]; names = [DED, DAGI, UC, "dependent_taxable_ss_magi", "income_tax"]
    else:
        G = OrderedDict()
        for h in homes: G.setdefault((h["year"], h.get("entered", ""), h["year"] <= 2021 and h["state"] != "TX"), []).append(h)
        groups = list(G.values())
    def build(g):
        S = {k: {} for k in ("people", "households", "families", "spm_units", "tax_units", "marital_units")}; at = []; n = 0
        for h in g:
            i = h["id"]; at.append(n); n += len(h["people"])
            for p, v in h["people"].items():
                v = dict(v)
                for k in ("person_id", "parent_1_id", "parent_2_id"):
                    if v.get(k): v[k] = i * 10 + v[k]
                S["people"][f"h{i}_{p}"] = v
            everybody = [f"h{i}_{p}" for p in h["people"]]
            S["households"][f"h{i}"] = {"members": everybody, "state_code": h["state"]}; S["families"][f"h{i}"] = {"members": everybody}; S["spm_units"][f"h{i}"] = {"members": everybody}
            for j, u in enumerate(h["units"]): S["tax_units"][f"h{i}u{j}"] = {"members": [f"h{i}_{p}" for p in u]}
            for j, u in enumerate(h["couples"]): S["marital_units"][f"h{i}m{j}"] = {"members": [f"h{i}_{p}" for p in u]}
        b = SimulationBuilder(); b.set_default_period(g[0]["year"]); return b.build_from_dict(system, S)
    for number, g in enumerate(groups):
        sim = build(g); y = g[0]["year"]
        for name in names:
            v = system.get_variable(name)
            try: a = sim.calculate(name, y)
            except Exception as error: print("NOT CALCULATED:", name, y, g[0].get("entered"), sorted({h["state"] for h in g}), repr(error)[:300], flush=True); sim = build(g); continue
            a = a.decode_to_str() if hasattr(a, "decode_to_str") else a; key = v.entity.key; at = 0
            for h in g:
                size = 1 if key in ("household", "family", "spm_unit") else len(h["units"]) if key == "tax_unit" else len(h["people"]); x = a[at:at + size]; at += size
                result.setdefault(h["id"], {})[name] = [str(q) if a.dtype.kind in "SUO" else float(q) for q in x]
            assert at == len(a), (name, at, len(a))
        print(number + 1, "of", len(groups), "groups,", y, g[0].get("entered", ""), len(g), "homes,", round(time.time() - t0), "s", flush=True)
    json.dump(result, open(target, "w")); print("done", len(result), flush=True)
    if not alone and not os.environ.get("NOPARTS"):
        try:
            from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import AMOUNTS_WITH_PARTS as A
            from policyengine_us.variables.gov.irs.income.dependent_gross_income import DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES as O
        except ImportError: return
        off, seen = [], set()
        for y in YEARS:
            p = system.parameters(f"{y}-01-01").gov.irs.gross_income; todo = [c for s in p.sources for c in O.get(s, [s])] + ["capital_gains", "employment_income", "md_famli_employer_pickup", *p.pre_tax_contributions]
            while todo:
                n = todo.pop()
                if n in seen: continue
                seen.add(n); v = system.get_variable(n); adds = v.adds if isinstance(v.adds, (list, tuple)) else None
                if n not in ("irs_employment_income", "pre_tax_contributions"):
                    if (list(adds) if adds else None) != A.get(n): off.append((n, adds, A.get(n)))
                    todo += list(adds or [])
        print("PARTS LIST:", len(seen), "amounts checked against the model's own definitions, different:", off, "| in the list but not read:", sorted(set(A) - seen), flush=True)

# ---------- compare ----------
def compare(H, main, before, new):
    same = lambda u, v: u == v or (u != u and v != v); rows = []; C = Counter(); T = OrderedDict(); fixed = {}; kinds = Counter(); aims = Counter()
    def tally(what, h, a, b, names, who=None):
        t = T.setdefault(what, Counter()); t["homes"] += 1; off = []
        for n in names:
            if n not in a or n not in b: t["results missing"] += 1; continue
            pairs = list(zip(a[n], b[n])) if who is None else [(a[n][who], b[n][who])]; t["results"] += len(pairs)
            for u, v in pairs:
                if not same(u, v): off.append((n, u, v))
        if off:
            t["different"] += 1; t["different by a cent or more"] += any(isinstance(u, str) or abs(u - v) >= .01 for _, u, v in off)
            for n in {o[0] for o in off}: t["in " + n] += 1
            rows.append((what, h["id"], h["year"], h["state"], h["kind"], h["aim"], h["side"], off[:4]))
    names = PERSON + MORE
    for h in H:
        i = str(h["id"]); X, Y, Z = main[i], before[i], new[i]; g = h["group"]; at = {p: j for j, p in enumerate(h["people"])}
        if g in ("open", "named open"):
            tally("open benefits: new commit against main", h, X, Z, names); kinds[h["kind"]] += 1; aims[(h["aim"], h["side"])] += 1
            moved = {n: max((abs(u - v) for u, v in zip(X[n], Y[n]) if not isinstance(u, str)), default=0) for n in names if n in X and n in Y}
            C["open homes that the commit before moved from main by a cent or more"] += any(v >= .01 for v in moved.values())
            for n in TOLD:
                if moved.get(n, 0) >= .01: C["the commit before moved, " + n] += 1
                if moved.get(n, 0) > fixed.get(n, (0,))[0]: fixed[n] = (round(moved[n], 2), h["id"])
        elif g in ("settled", "named entered", "named grant", "low pension"):
            tally("no open benefits: new commit against the commit before", h, Y, Z, names); C["settled: " + (h["kind"] or g)] += 1; C["settled homes that differ from main by a cent or more"] += any(abs(u - v) >= .01 for n in names if n in X and n in Z for u, v in zip(X[n], Z[n]) if not isinstance(u, str))
        else:
            tally("sibling homes: the student with open benefits against main", h, X, Z, PERSON, at["student"]); tally("sibling homes: the sibling against the commit before", h, Y, Z, PERSON, at["sibling"])
            C["siblings whose own result differs from main by a cent or more"] += any(abs(X[n][at["sibling"]] - Z[n][at["sibling"]]) >= .01 for n in PERSON if n in X and n in Z)
    for what, t in T.items(): print("\n##", what, "|", json.dumps(dict(t)))
    print("\nopen homes by who else is there:", dict(kinds)); print("open homes by limit and side:"); [print("  ", a, "|", s, "|", n) for (a, s), n in sorted(aims.items())]
    print("\nby year, open:", dict(Counter(h["year"] for h in H if h["group"] in ("open", "named open"))), "\nby year, not open:", dict(Counter(h["year"] for h in H if h["group"] == "settled")))
    print("\n", json.dumps(dict(C), indent=1)); print("largest move of the commit before, open homes:", fixed)
    print("\n## homes of the report: main | commit before | new commit")
    for h in H:
        if h["group"].startswith("named"):
            i = str(h["id"])
            for n in ([UC, DED, DAGI, "dependent_income_tax", "household_net_income"] if h["group"] != "named grant" else ["pell_grant", DAGI, "dependent_taxable_social_security"]): print(h["year"], h["kind"], "|", n, "|", *[round(q[i][n][1] if len(q[i].get(n, [])) == len(h["people"]) else q[i].get(n, [float("nan")])[0], 6) for q in (main, before, new)])
    t = Counter(); far = []; big = [0, 0]
    for h in H:
        if h["group"] != "low pension": continue
        i = str(h["id"]); income, credit = h["law"]; x, z = main[i]["ok_stc"][0], new[i]["ok_stc"][0]; a, b = abs(x - credit) < .02, abs(z - credit) < .02; t["homes"] += 1; t["right in both" if a and b else "right only now" if b else "right only on main" if a else "right in neither"] += 1; t["credit moves"] += abs(x - z) > .02; t["income right now"] += abs(new[i]["ok_stc_gross_income"][0] - income) < .02
        moved = z - x; big = [min(big[0], moved), max(big[1], moved)]
        if a and not b: far.append((h["id"], income, credit, x, z, main[i]["ok_stc_gross_income"][0], new[i]["ok_stc_gross_income"][0], h["people"]))
    print("\n## Oklahoma, pension under $12,000:", dict(t), "| moves from", big[0], "to", big[1], "| right only on main:", far[:5])
    print("\nROWS THAT DIFFER:", len(rows)); [print(json.dumps(r)) for r in rows[:200]]; return len(rows)

def main_():
    core = next(p for p in sys.path if "/runtime/core-" in p); root = pathlib.Path(os.environ["COUNTDIR"]); W.mkdir(parents=True, exist_ok=True); word = lambda n: (root / n).read_text().split()[0]
    git = lambda t, *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    for t, sha in (("main", word("main")), ("before", word("base")), ("new", word("base"))):
        subprocess.run(["git", "init", "-q", str(W / t)], check=True)
        for _ in range(3):
            if not subprocess.run(["git", "-C", str(W / t), "fetch", "-q", "--depth", "8", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        git(W / t, "checkout", "-q", "FETCH_HEAD")
    git(W / "new", "apply", "--index", str(root / "change.patch")); print("new commit's tree:", git(W / "new", "write-tree") == word("tree.txt"), word("head"), "| before", word("base"), "| main", word("main"), flush=True)
    here = str(pathlib.Path(__file__).resolve()); quiet = {**os.environ, "OPENBLAS_NUM_THREADS": "1"}
    def start(t, code, **k): return subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{core!r}, {str(W / t)!r}]\nos.chdir({str(W / t)!r})\n" + code], env=quiet, **k)
    call = lambda t, what: start(t, f"import runpy\nrunpy.run_path({here!r}, run_name='count'){what}")
    if call("main", f"['limits']({str(W / 'limits.tmp')!r})").wait(): sys.exit("no limits")
    H = draw(); print(len(H), "homes", dict(Counter(h["group"] for h in H)), flush=True)
    jobs = [call(t, f"['side']({str(W / 'homes.tmp')!r}, {str(W / (t + '.tmp'))!r}, False)") for t in ("main", "before", "new")]; codes = [j.wait() for j in jobs]; print("codes", codes, flush=True)
    if any(codes): sys.exit(1)
    X, Y, Z = (json.load(open(W / (t + ".tmp"))) for t in ("main", "before", "new")); left = compare(H, X, Y, Z)
    call("new", f"['side']({str(W / 'homes.tmp')!r}, {str(W / 'alone.tmp')!r}, True)").wait(); solo = json.load(open(W / "alone.tmp")); off = [(i, k, r[k], Z[i][k]) for i, r in solo.items() for k in r if r[k] != Z[i][k]]; print("\nhomes run alone at the new commit:", len(solo), "different from the common run:", len(off), off[:5], flush=True)
    for t in ("main", "before", "new"):  # the new cases of this commit at each of the three
        r = start(t, f"import policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(root / 'newcases.yaml')!r}], {{'verbose': False}}))", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); text = r.communicate()[0]
        print(f"\nnew cases at {t}:", "\n".join(l[:240] for l in text.splitlines() if "FAILED" in l or l.startswith("___") or " passed" in l or " failed" in l), flush=True)
    try:
        t = W / "new"; subprocess.run(["git", "-C", str(t), "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "t"], check=True); subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("main")])
        r = subprocess.run(["uvx", "--from", "policyengine-core", "policyengine-core", "check-formulas", "--base-ref", word("main")], cwd=t, capture_output=True, text=True, timeout=900); print("\ncheck-formulas rc", r.returncode, (r.stdout + "\n--\n" + r.stderr)[-5000:])
    except Exception as e: print("\ncheck-formulas not run:", repr(e)[:500])
    print("SUMMARY: rows that differ", left)

if __name__ == "__main__": main_()
