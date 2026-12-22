"""Random made-up households: the filing test on main, on the pull request and now, against the rule written out by hand."""
import collections
import copy
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BASE, MAIN, NAME, NEW, PR, tbs, text_formula, use

import numpy as np
from policyengine_us import Simulation

F = {k: text_formula(t, k) for k, t in (("main", MAIN), ("pr", PR), ("new", NEW), ("base", BASE))}
OUT = [NAME, "medicaid_magi", "aca_magi", "medicaid_household_income", "medicaid_income_level", "medicaid_magi_person"]
AUX = ["is_tax_unit_head_or_spouse", "is_tax_unit_dependent", "is_aca_filer", "medicaid_irs_gross_income"]


def run(situation, year, which, outs=OUT):
    use(F[which])
    sim = Simulation(tax_benefit_system=tbs, situation=copy.deepcopy(situation))
    result = {v: np.array(sim.calculate(v, year)) for v in outs}
    result["sim"] = sim
    return result


def groups(names):
    return {f"g{i}": {"members": m} for i, m in enumerate(names)}


# 1. The example, by year, and the first year the model can calculate.
H, D = {"tax_unit_role_input": "HEAD"}, {"tax_unit_role_input": "DEPENDENT"}


def example(year, status):
    people = {
        "pats_parent": {"age": 45, "employment_income": 25_000, **H},
        "pat": {"age": 18, "employment_income": 1_000, **D},
        "sams_parent": {"age": 45, "employment_income": 25_000, **H},
        "sam": {"age": 18, **D},
    }
    pats, sams = ["pats_parent", "pat"], ["sams_parent", "sam"]
    return {
        "people": {n: {k: {str(year): v} for k, v in d.items()} for n, d in people.items()},
        "tax_units": {
            "a": {"members": pats, "filing_status": {str(year): "HEAD_OF_HOUSEHOLD"}},
            "b": {"members": sams, "filing_status": {str(year): status}},
        },
        "marital_units": groups([["pats_parent"], ["pat", "sam"], ["sams_parent"]]),
        "families": groups([pats, sams]),
        "spm_units": groups([pats, sams]),
        "households": groups([pats, sams]),
    }


for year in (2013, 2014, 2015, 2016, 2017, 2018, 2025, 2026, 2027):
    for status in ("SEPARATE", "HEAD_OF_HOUSEHOLD"):
        for which in ("main", "pr", "new"):
            try:
                r = run(example(year, status), year, which, OUT[:3])
                line = {v: [round(float(x), 2) for x in r[v]] for v in OUT[:3]}
            except Exception as error:
                line = f"{type(error).__name__}: {str(error)[:150]}"
            print("EXAMPLE", year, status, which, line, flush=True)

# 2. Random households.
STATUS = ["SINGLE", "HEAD_OF_HOUSEHOLD", "SEPARATE", "SEPARATE", "SEPARATE"]
KINDS = [
    "both_claimed", "both_claimed_teens", "spouse_own_unit", "minor_spouse_own_unit", "one_parent_claims_both",
    "two_separate_filers", "joint_couple", "single", "parent_child_same_unit", "parent_child_two_units", "single_parent",
]


def income(rng):
    d = {}
    if rng.random() < 0.7:
        d["employment_income"] = rng.choice([1, 4, 5, 600, 1000, 1350, 3000, 12000, 15750, 16100, 25000, 60000])
    if rng.random() < 0.25:
        d["taxable_interest_income"] = rng.choice([1, 200, 1000, 1351, 3000])
    if rng.random() < 0.10:
        d["self_employment_income"] = rng.choice([-2000, 500, 5000])
    if rng.random() < 0.05:
        d["social_security_survivors"] = rng.choice([4000, 9000])
    return d


def household(rng, i, roles):
    kind = KINDS[i % len(KINDS)]
    pre = f"{i:04d}_{kind}_"
    P, T, M = {}, {}, []

    def add(name, age, role, claimed=0.0):
        P[pre + name] = {"age": age, **income(rng), "tax_unit_role_input": role}
        if rng.random() < claimed:
            P[pre + name]["claimed_as_dependent_on_another_return"] = True
        return pre + name

    def unit(name, members, status=None):
        T[pre + name] = {"members": members, "filing_status": status or rng.choice(STATUS)}

    a = rng.randint
    if kind in ("both_claimed", "both_claimed_teens"):
        low, high = (18, 23) if kind == "both_claimed" else (15, 18)
        p1, p2 = add("par1", a(40, 60), "HEAD"), add("par2", a(40, 60), "HEAD")
        d1, d2 = add("d1", a(low, high), "DEPENDENT", 0.1), add("d2", a(low, high), "DEPENDENT", 0.1)
        sib = [add("sib", a(1, 15), "DEPENDENT")] if rng.random() < 0.3 else []
        unit("a", [p1, d1]), unit("b", [p2, d2] + sib)
        M += [[p1], [d1, d2], [p2]] + [[x] for x in sib]
    elif kind in ("spouse_own_unit", "minor_spouse_own_unit"):
        p1, d1 = add("par1", a(40, 60), "HEAD"), add("d1", a(16, 21), "DEPENDENT")
        s = add("s", a(18, 25) if kind == "spouse_own_unit" else a(15, 17), "HEAD", 0.35)
        baby = [add("baby", 0, "DEPENDENT")] if rng.random() < 0.3 else []
        unit("a", [p1, d1]), unit("b", [s] + baby)
        M += [[p1], [d1, s]] + [[x] for x in baby]
    elif kind == "one_parent_claims_both":
        p, d1, d2 = add("par", a(40, 60), "HEAD", 0.1), add("d1", a(16, 23), "DEPENDENT"), add("d2", a(16, 23), "DEPENDENT")
        unit("a", [p, d1, d2])
        M += [[p], [d1, d2]]
    elif kind == "two_separate_filers":
        x, z = add("x", a(20, 80), "HEAD", 0.2), add("z", a(20, 80), "HEAD", 0.2)
        c = [add("c", a(1, 18), "DEPENDENT")] if rng.random() < 0.6 else []
        unit("a", [x] + c, "SEPARATE"), unit("b", [z], "SEPARATE")
        M += [[x, z]] + [[q] for q in c]
    elif kind == "joint_couple":
        x, z = add("x", a(20, 80), "HEAD", 0.1), add("z", a(20, 80), "SPOUSE", 0.1)
        c = [add("c", a(1, 18), "DEPENDENT")] if rng.random() < 0.7 else []
        unit("a", [x, z] + c, "JOINT")
        M += [[x, z]] + [[q] for q in c]
    elif kind == "single":
        x = add("x", a(18, 85), "HEAD", 0.2)
        unit("a", [x], "SINGLE")
        M += [[x]]
    elif kind == "parent_child_same_unit":
        x, c = add("x", a(35, 60), "HEAD", 0.3), add("c", a(10, 18), "DEPENDENT")
        unit("a", [x, c])
        M += [[x, c]]
    elif kind == "parent_child_two_units":
        x, c, g = add("x", a(35, 60), "HEAD"), add("c", a(10, 18), "DEPENDENT"), add("g", a(61, 85), "HEAD")
        unit("a", [x]), unit("b", [g, c])
        M += [[x, c], [g]]
    else:
        x, c, c2 = add("x", a(35, 60), "HEAD"), add("c", a(5, 18), "DEPENDENT"), add("c2", a(5, 18), "DEPENDENT")
        unit("a", [x, c, c2])
        M += [[x], [c], [c2]]
    entered = {"entered": True, "missing": False, "mixed": rng.random() < 0.5}[roles]
    if not entered:
        for d in P.values():
            del d["tax_unit_role_input"]
    return P, T, M


def compare(year, n, roles, seed):
    rng = random.Random(seed)
    P, T, M, HH = {}, {}, [], []
    for i in range(n):
        p, t, m = household(rng, i, roles)
        P.update(p), T.update(t)
        M += m
        HH.append(list(p))
    dated = lambda d: {k: v if k == "members" else {str(year): v} for k, v in d.items()}
    situation = {
        "people": {q: dated(d) for q, d in P.items()},
        "tax_units": {q: dated(d) for q, d in T.items()},
        "marital_units": groups(M),
        "families": groups(HH),
        "spm_units": groups(HH),
        "households": groups(HH),
    }
    R = {k: run(situation, year, k) for k in F}
    names, units = list(P), list(T)
    at = {q: i for i, q in enumerate(names)}
    unit_of = {m: q for q, d in T.items() for m in d["members"]}
    partner = {m[k]: m[1 - k] for m in M if len(m) == 2 for k in (0, 1)}
    aux = {v: np.array(R["new"]["sim"].calculate(v, year)) for v in AUX}
    filer, named, dep = (aux[v].astype(bool) for v in ("is_aca_filer", "is_tax_unit_head_or_spouse", "is_tax_unit_dependent"))
    uneven = {t: any(filer[at[m]] != named[at[m]] or filer[at[m]] == dep[at[m]] for m in d["members"]) for t, d in T.items()}
    was, pr, now, base = (R[k][NAME].astype(bool) for k in ("main", "pr", "new", "base"))
    f_rule = 2018 <= year <= 2025

    def by_hand(q):
        """What section 6012 says for person q, and why the spouse matters."""
        i, j = at[q], partner.get(q)
        if not dep[i] or uneven[unit_of[q]]:
            return bool(base[i]), "not a dependent in this test"
        if j is None or (unit_of[j] == unit_of[q] and filer[at[j]]):
            return bool(base[i]), "no spouse"
        files = bool(filer[at[j]]) and T[unit_of[j]]["filing_status"] == "SEPARATE"
        if not filer[at[j]]:
            claimed = "same taxpayer claims both" if unit_of[j] == unit_of[q] else "spouse is a dependent on another return"
        else:
            claimed = "claim entered for a spouse with own unit" if P[j].get("claimed_as_dependent_on_another_return") else ""
        if files:
            return (bool(aux["medicaid_irs_gross_income"][i] > 0) if f_rule else True), "spouse files separately"
        if claimed and not f_rule:
            return True, claimed
        return bool(base[i]), claimed or "spouse neither files separately nor is claimed"

    wrong = {k: collections.Counter() for k in ("main", "pr", "new")}
    why, example_of, spouses = collections.Counter(), {}, 0
    for q in names:
        i = at[q]
        right, reason = by_hand(q)
        spouses += reason not in ("no spouse", "not a dependent in this test")
        for k, values in (("main", was), ("pr", pr), ("new", now)):
            if bool(values[i]) != right:
                wrong[k][reason] += 1
                if k == "new":
                    print("   NEW DIFFERS FROM THE RULE", q, reason, bool(values[i]), right)
        if was[i] != now[i]:
            c = (f"{'must file' if was[i] else 'need not'} -> {'must file' if now[i] else 'need not'}", reason, q.split("_", 1)[1].rsplit("_", 1)[0], "rule agrees" if right == now[i] else "RULE DISAGREES")
            why[c] += 1
            example_of.setdefault(c, q)
    home = {m: k for k, h in enumerate(HH) for m in h}
    changed = {home[q] for q in names if was[at[q]] != now[at[q]]}
    moved = {"in changed households": collections.Counter(), "elsewhere": collections.Counter()}
    for v in OUT[1:]:
        a, b = R["main"][v], R["new"][v]
        ids = units if len(a) == len(units) else names
        assert len(a) == len(ids) and len(units) != len(names)
        for i in np.where(~np.isclose(a, b, equal_nan=True))[0]:
            h = home[T[ids[i]]["members"][0]] if ids is units else home[ids[i]]
            moved["in changed households" if h in changed else "elsewhere"][v] += 1
    print(f"RANDOM {year} roles {roles}: {n} households, {len(names)} people, {spouses} dependents with a spouse; "
          f"{sum(why.values())} people differ from main; against the rule: main wrong {sum(wrong['main'].values())}, pull request wrong {sum(wrong['pr'].values())}, now wrong {sum(wrong['new'].values())}")
    for c, k in sorted(why.items()):
        print("    ", k, "|", " | ".join(c), "| e.g.", example_of[c])
    print("     main wrong by reason:", dict(wrong["main"]))
    print("     pull request wrong by reason:", dict(wrong["pr"]))
    print("     moved:", {k: dict(v) for k, v in moved.items()}, flush=True)


for year in (2024, 2025, 2026, 2027):
    for k, roles in enumerate(("entered", "missing", "mixed")):
        compare(year, 440, roles, 10 * year + k)
print("DONE")
