import os, sys, random, importlib.util, json, collections, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "repo")
import policyengine_us
assert policyengine_us.__file__.startswith(ROOT), policyengine_us.__file__
from policyengine_us import CountryTaxBenefitSystem, Simulation
NAME = "medicaid_person_is_required_to_file"
tbs = CountryTaxBenefitSystem()
var = tbs.variables[NAME]
key = list(var.formulas.keys())
assert len(key) == 1, key
def fn(path):
    spec = importlib.util.spec_from_file_location("m" + os.path.basename(path)[:-3], path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return getattr(m, NAME).formula
new = var.formulas[key[0]]
F = {"new": new, "old": fn(HERE + "/old_formula.py"), "noguard": fn(HERE + "/mutant_guard.py"), "alt": fn(HERE + "/alt_aca.py")}
def use(k): var.formulas[key[0]] = F[k]

OUT = [NAME, "medicaid_magi", "medicaid_household_income", "medicaid_income_level", "medicaid_magi_person", "aca_magi"]
AUX = ["is_tax_unit_head", "is_tax_unit_spouse", "is_tax_unit_dependent", "is_aca_filer", "medicaid_irs_gross_income"]
def run(sit, y, which, outs=OUT):
    use(which)
    s = Simulation(tax_benefit_system=tbs, situation=sit)
    r = {v: np.array(s.calculate(v, y)) for v in outs}
    r["fs"] = np.array(s.calculate("filing_status", y).decode_to_str()) if hasattr(s.calculate("filing_status", y), "decode_to_str") else np.array(s.calculate("filing_status", y))
    r["_s"] = s
    return r

# ---------- part A: named cases
def sit(people, tus, mus, y, hh=None):
    P = {n: {k: {str(y): v} for k, v in d.items()} for n, d in people.items()}
    T = {n: {"members": m, **({"filing_status": {str(y): st}} if st else {})} for n, (m, st) in tus.items()}
    s = {"people": P, "tax_units": T, "households": {"h": {"members": list(people)}}}
    if mus is not None:
        s["marital_units"] = {f"m{i}": {"members": m} for i, m in enumerate(mus)}
    return s
H, D = {"tax_unit_role_input": "HEAD"}, {"tax_unit_role_input": "DEPENDENT"}
def pr(name, people, tus, mus, years=(2025, 2026)):
    for y in years:
        s = sit(people, tus, mus, y)
        line = {}
        for k in ("old", "new", "alt"):
            r = run(s, y, k)
            line[k] = ([bool(x) for x in r[NAME]], [round(float(x)) for x in r["medicaid_magi"]], [round(float(x)) for x in r["medicaid_household_income"]], "aca_magi", [round(float(x)) for x in r["aca_magi"]])
        aux = {v: [int(x) for x in np.array(r["_s"].calculate(v, y))] for v in AUX}
        print("CASE", name, y, list(people), "\n   old", line["old"], "\n   new", line["new"], "\n   is_aca_filer variant", line["alt"], "\n   ", aux, list(r["fs"]))
par = {"age": 45, "employment_income": 25000}
pr("PR example (Sam's parent SEPARATE)", {"pp": {**par, **H}, "pat": {"age": 18, "employment_income": 1000, **D}, "sp": {**par, **H}, "sam": {"age": 18, **D}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sp", "sam"], "SEPARATE")}, [["pp"], ["pat", "sam"], ["sp"]])
pr("PR example (Sam's parent HOH)", {"pp": {**par, **H}, "pat": {"age": 18, "employment_income": 1000, **D}, "sp": {**par, **H}, "sam": {"age": 18, **D}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sp", "sam"], "HEAD_OF_HOUSEHOLD")}, [["pp"], ["pat", "sam"], ["sp"]])
pr("PR example, no roles entered", {"pp": par, "pat": {"age": 18, "employment_income": 1000}, "sp": par, "sam": {"age": 18}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sp", "sam"], "SEPARATE")}, [["pp"], ["pat", "sam"], ["sp"]])
pr("same, both 20, no roles entered", {"pp": par, "pat": {"age": 20, "employment_income": 1000, "is_full_time_student": True}, "sp": par, "sam": {"age": 20}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sp", "sam"], "SEPARATE")}, [["pp"], ["pat", "sam"], ["sp"]])
for a in (18, 17, 16):
    pr(f"Sam aged {a} alone on own SEPARATE return, no roles entered", {"pp": par, "pat": {"age": 18, "employment_income": 1000}, "sam": {"age": a, "employment_income": 5000}},
       {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sam"], "SEPARATE")}, [["pp"], ["pat", "sam"]])
pr("Sam aged 17 with own baby on own SEPARATE return, no roles entered", {"pp": par, "pat": {"age": 18, "employment_income": 1000}, "sam": {"age": 17, "employment_income": 5000}, "baby": {"age": 0}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sam", "baby"], "SEPARATE")}, [["pp"], ["pat", "sam"], ["baby"]])
pr("Sam aged 17 alone, role HEAD entered", {"pp": {**par, **H}, "pat": {"age": 18, "employment_income": 1000, **D}, "sam": {"age": 17, "employment_income": 5000, **H}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sam"], "SEPARATE")}, [["pp"], ["pat", "sam"]])
pr("Sam 18 claimed elsewhere (flag) and heads own SEPARATE return", {"pp": {**par, **H}, "pat": {"age": 18, "employment_income": 1000, **D}, "sp": {**par, **H}, "sam": {"age": 18, "employment_income": 500, "claimed_as_dependent_on_another_return": True, **H}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sp"], "SINGLE"), "c": (["sam"], "SEPARATE")}, [["pp"], ["pat", "sam"], ["sp"]])
pr("Sam 18 claimed elsewhere (flag) and heads own SINGLE-status unit", {"pp": {**par, **H}, "pat": {"age": 18, "employment_income": 1000, **D}, "sp": {**par, **H}, "sam": {"age": 18, "employment_income": 500, "claimed_as_dependent_on_another_return": True, **H}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sp"], "SINGLE"), "c": (["sam"], "SINGLE")}, [["pp"], ["pat", "sam"], ["sp"]])
pr("control: Sam 18 own SEPARATE, Pat $1", {"pp": {**par, **H}, "pat": {"age": 18, "employment_income": 1, **D}, "sam": {"age": 18, **H}},
   {"a": (["pp", "pat"], "HEAD_OF_HOUSEHOLD"), "b": (["sam"], "SEPARATE")}, [["pp"], ["pat", "sam"]])
sys.stdout.flush()

# ---------- part B: random households
ST = ["SINGLE", "HEAD_OF_HOUSEHOLD", "SEPARATE", "SEPARATE", "SEPARATE"]
def inc(rng, adult):
    d = {}
    if rng.random() < .75: d["employment_income"] = rng.choice([1, 4, 5, 600, 1000, 1350, 3000, 12000, 15750, 16100, 25000, 60000])
    if rng.random() < .25: d["taxable_interest_income"] = rng.choice([1, 200, 1000, 1351, 3000])
    if rng.random() < .10: d["self_employment_income"] = rng.choice([-2000, 500, 5000])
    if rng.random() < .05: d["social_security_survivors"] = rng.choice([4000, 9000])
    return d
KINDS = ["dep_dep", "dep_head", "head_head", "joint", "single", "parent_child_same", "parent_child_diff", "single_parent", "dep_dep_young", "minor_filer"]
def household(rng, i, roles, status):
    k = KINDS[i % len(KINDS)]; pre = f"{i:03d}{k}_"
    P, T, M = {}, {}, []
    def add(n, age, role, **kw):
        P[pre + n] = {"age": age, **inc(rng, age >= 18), **kw, "_role": role}; return pre + n
    def tu(n, m, st=None): T[pre + n] = {"members": m, "_st": st or rng.choice(ST)}
    a = lambda lo, hi: rng.randint(lo, hi)
    if k in ("dep_dep", "dep_dep_young"):
        lo, hi = (18, 23) if k == "dep_dep" else (15, 18)
        p1, p2 = add("par1", a(40, 60), "HEAD"), add("par2", a(40, 60), "HEAD")
        d1, d2 = add("d1", a(lo, hi), "DEPENDENT"), add("d2", a(lo, hi), "DEPENDENT")
        sib = [add("sib", a(1, 15), "DEPENDENT")] if rng.random() < .3 else []
        tu("a", [p1, d1]); tu("b", [p2, d2] + sib); M += [[p1], [d1, d2], [p2]] + [[x] for x in sib]
    elif k in ("dep_head", "minor_filer"):
        p1 = add("par1", a(40, 60), "HEAD"); d1 = add("d1", a(16, 21), "DEPENDENT")
        s = add("s", a(18, 25) if k == "dep_head" else a(15, 17), "HEAD")
        baby = [add("baby", 0, "DEPENDENT")] if rng.random() < .3 else []
        tu("a", [p1, d1]); tu("b", [s] + baby); M += [[p1], [d1, s]] + [[x] for x in baby]
    elif k == "head_head":
        x, z = add("x", a(20, 80), "HEAD"), add("z", a(20, 80), "HEAD")
        c = [add("c", a(1, 18), "DEPENDENT")] if rng.random() < .6 else []
        tu("a", [x] + c, "SEPARATE"); tu("b", [z], "SEPARATE"); M += [[x, z]] + [[q] for q in c]
    elif k == "joint":
        x, z = add("x", a(20, 80), "HEAD"), add("z", a(20, 80), "SPOUSE")
        c = [add("c", a(1, 18), "DEPENDENT")] if rng.random() < .7 else []
        tu("a", [x, z] + c, "JOINT"); M += [[x, z]] + [[q] for q in c]
    elif k == "single":
        x = add("x", a(18, 85), "HEAD"); tu("a", [x], "SINGLE"); M += [[x]]
    elif k == "parent_child_same":
        x, c = add("x", a(35, 60), "HEAD"), add("c", a(10, 18), "DEPENDENT")
        tu("a", [x, c]); M += [[x, c]]
    elif k == "parent_child_diff":
        x, c, g = add("x", a(35, 60), "HEAD"), add("c", a(10, 18), "DEPENDENT"), add("g", a(61, 85), "HEAD")
        tu("a", [x]); tu("b", [g, c]); M += [[x, c], [g]]
    elif k == "single_parent":
        x, c, c2 = add("x", a(35, 60), "HEAD"), add("c", a(5, 18), "DEPENDENT"), add("c2", a(5, 18), "DEPENDENT")
        tu("a", [x, c, c2]); M += [[x], [c], [c2]]
    use_roles = {"all": True, "none": False, "mix": rng.random() < .5}[roles]
    for n in P:
        r = P[n].pop("_role"); P[n]["_r"] = r if use_roles else None
        if use_roles: P[n]["tax_unit_role_input"] = r
    for t in T.values():
        st = t.pop("_st")
        if status: t["filing_status"] = st
    return P, T, M, use_roles

def compare(y, n, roles, status, seed):
    rng = random.Random(seed)
    P, T, M, HH = {}, {}, [], []
    for i in range(n):
        p, t, m, _ = household(rng, i, roles, status)
        P.update(p); T.update(t); M += m; HH.append(list(p))
    rin = {q: d.pop("_r") for q, d in P.items()}
    s = {"people": {q: {k: {str(y): v} for k, v in d.items()} for q, d in P.items()},
         "tax_units": {q: {"members": d["members"], **({"filing_status": {str(y): d["filing_status"]}} if "filing_status" in d else {})} for q, d in T.items()},
         "marital_units": {f"m{i}": {"members": m} for i, m in enumerate(M)},
         "households": {f"h{i}": {"members": m} for i, m in enumerate(HH)}}
    R = {k: run(s, y, k) for k in ("old", "new", "alt")}
    names = list(P); idx = {q: i for i, q in enumerate(names)}
    tn = list(T); pt = {m: q for q, d in T.items() for m in d["members"]}
    part = {m[0]: m[1] for m in M if len(m) == 2}; part.update({m[1]: m[0] for m in M if len(m) == 2})
    sim = R["new"]["_s"]; aux = {v: np.array(sim.calculate(v, y)) for v in AUX}; fs = {t: str(x).split(".")[-1] for t, x in zip(tn, R["new"]["fs"])}
    old, neu, alt = (R[k][NAME].astype(bool) for k in ("old", "new", "alt"))
    cats, ex, unexplained = collections.Counter(), {}, []
    diffs = [names[i] for i in np.where(old != neu)[0]]
    for q in diffs:
        j = part.get(q); tj = pt.get(j)
        ok = j and tj != pt[q] and fs[tj] in ("SEPARATE", "Separate") and not aux["is_tax_unit_head"][idx[j]] and not aux["is_tax_unit_spouse"][idx[j]] and old[idx[q]] and not neu[idx[q]]
        if not ok: unexplained.append(q); continue
        alone = not any(aux["is_tax_unit_head"][idx[m]] for m in T[tj]["members"])
        kind = q[3:].split("_")[0:-1]
        c = ("partner is the unit's only possible filer (no head inferred)" if alone else "partner is a dependent on another's return", "roles entered" if rin[j] else "roles inferred", "_".join(kind))
        cats[c] += 1; ex.setdefault(c, q)
    # who else moved
    hh_of = {m: k for k, h in enumerate(HH) for m in h}
    dh = {hh_of[q] for q in diffs}
    other = 0
    for v in OUT[1:]:
        a, b = R["old"][v], R["new"][v]
        w = np.where(~np.isclose(a, b, equal_nan=True))[0]
        ent = tn if v in ("medicaid_magi", "aca_magi") else names
        for i in w:
            h = hh_of[T[ent[i]]["members"][0]] if ent is tn else hh_of[ent[i]]
            if h not in dh: other += 1
    # statute check, 2026 on: a dependent whose spouse is claimed by another taxpayer has no (iv) exception
    claimed_wrong_new = claimed_right_old = tot = 0
    if y >= 2026:
        for q in diffs:
            j = part[q]
            if any(aux["is_tax_unit_head"][idx[m]] for m in T[pt[j]]["members"]):
                tot += 1; claimed_right_old += bool(old[idx[q]]); claimed_wrong_new += (not neu[idx[q]])
    print(f"RANDOM y={y} roles={roles} status={'entered' if status else 'computed'} seed={seed}: {n} households, {len(names)} people, "
          f"{len(diffs)} people differ in {len(dh)} households; unexplained {len(unexplained)}; other values moved outside those households {other}")
    for c, k in sorted(cats.items()): print("    ", k, c, "e.g.", ex[c])
    if y >= 2026: print(f"     of {tot} differing people whose spouse is claimed by another taxpayer: old says required {claimed_right_old}, new says not required {claimed_wrong_new}")
    print("     is_aca_filer variant vs new differs on", int((alt != neu).sum()), "people; vs old on", int((alt != old).sum()))
    sys.stdout.flush()
for y in (2017, 2024, 2025, 2026, 2027):
    compare(y, 400, "mix", True, 12765 + y)
for y in (2025, 2026):
    compare(y, 400, "all", True, 99 + y); compare(y, 400, "none", True, 199 + y); compare(y, 200, "mix", False, 299 + y)

# ---------- part C: the PR's YAML file under three formulas
os.environ["PYTEST_ADDOPTS"] = "-p no:cacheprovider -rA -q"
from policyengine_core.tools.test_runner import run_tests
D_ = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/income/"
for k in ("new", "old", "noguard", "alt"):
    use(k); print("YAML under formula:", k, flush=True)
    rc = run_tests(tbs, [os.path.join(ROOT, D_ + NAME + ".yaml")], {"verbose": False})
    print("rc", int(rc), flush=True)
use("new")
