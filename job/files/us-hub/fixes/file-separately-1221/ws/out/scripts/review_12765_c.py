import copy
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

def compare(y, n, roles, status, seed, fam=True):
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
    if fam:
        s["families"] = {f"f{i}": {"members": m} for i, m in enumerate(HH)}
        s["spm_units"] = {f"s{i}": {"members": m} for i, m in enumerate(HH)}
    print("families given:", fam)
    R = {k: run(copy.deepcopy(s), y, k.rstrip("2")) for k in ("old", "old2", "new", "alt")}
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
    hh_of = {m: k for k, h in enumerate(HH) for m in h}
    dh = {hh_of[q] for q in diffs}
    inside, outside = collections.Counter(), collections.Counter(); shown = 0
    for lab, A, B in (("old run vs new run", R["old"], R["new"]), ("old run vs second old run", R["old"], R["old2"])):
        for v in OUT[1:]:
            a, b = A[v], B[v]; ent = tn if len(a) == len(tn) else names
            assert len(a) == len(ent)
            for i in np.where(~np.isclose(a, b, equal_nan=True))[0]:
                h = hh_of[T[ent[i]]["members"][0]] if ent is tn else hh_of[ent[i]]
                (inside if h in dh else outside)[(lab, v)] += 1
                if h not in dh and shown < 12:
                    shown += 1; print("       outside:", lab, v, ent[i], a[i], b[i])
    print("     moved inside changed households:", dict(inside)); print("     moved outside:", dict(outside))
    other = sum(outside.values())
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

for y in (2024, 2025, 2026, 2027):
    compare(y, 400, "mix", True, 12765 + y)
for y in (2025, 2026):
    compare(y, 400, "all", True, 99 + y); compare(y, 400, "none", True, 199 + y)
EL = ["is_medicaid_eligible", "medicaid_income_level", "medicaid_household_income", NAME]
H, D = {"tax_unit_role_input": "HEAD"}, {"tax_unit_role_input": "DEPENDENT"}
for y in (2025, 2026):
    for w in (28000, 28500, 29000, 29500, 30000):
        ppl = {"pp": {"age": 45, "employment_income": w, **H}, "pat": {"age": 18, "employment_income": 1000, **D}, "sp": {"age": 45, "employment_income": 60000, **H}, "sam": {"age": 18, **D}}
        def one(names): return {"members": names}
        s = {"people": {n: {k: {str(y): v} for k, v in d.items()} for n, d in ppl.items()},
             "tax_units": {"a": {"members": ["pp", "pat"], "filing_status": {str(y): "HEAD_OF_HOUSEHOLD"}}, "b": {"members": ["sp", "sam"], "filing_status": {str(y): "SEPARATE"}}},
             "marital_units": {"1": one(["pp"]), "2": one(["pat", "sam"]), "3": one(["sp"])},
             "families": {"f1": one(["pp", "pat"]), "f2": one(["sp", "sam"])}, "spm_units": {"f1": one(["pp", "pat"]), "f2": one(["sp", "sam"])},
             "households": {"h1": {"members": ["pp", "pat", "sp", "sam"], "state_code": {str(y): "NV"}}}}
        for k in ("old", "new"):
            r = run(copy.deepcopy(s), y, k, EL)
            print("ELIG", y, "NV parent wages", w, k, {v: [round(float(x), 4) for x in r[v]] for v in EL}, flush=True)
use("new")
