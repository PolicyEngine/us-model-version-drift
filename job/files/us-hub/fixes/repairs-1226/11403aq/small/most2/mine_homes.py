"""My own homes, by hand, and two random groups, for North Dakota's TANF in 2026. Each set is one simulation."""
import random
Y = "2026"; MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]; AWAY, AWAY2 = 700_000_001, 700_000_002
S = ((0, 366, 536, 697, 866, 1028), (523, 739, 962, 1175, 1393, 1612), (739, 962, 1175, 1393, 1612, 1830))  # Manual 400-19-110-05, caretakers x children


def p(i, age, par=(0, 0), wages=0, dep=False, pays=0, pension=0, ssi=0, bank=0, gets=0, grand=False, away=0, **monthly):
    r = {"age": age, "person_id": i, "parent_1_id": par[0], "parent_2_id": par[1], "is_tax_unit_dependent": dep, "employment_income_before_lsr": 12 * wages, "child_support_expense": 12 * pays,
         "pension_income": round(12 * pension, 2), "bank_account_assets": bank, "child_support_received": 12 * gets, "is_grandparent_raising_grandchild": grand}
    r = {k: {Y: v} for k, v in r.items()}; r["ssi"] = {m: ssi for m in MONTHS}
    for k, v in monthly.items(): r[k] = {m: v for m in MONTHS} if not isinstance(v, dict) else v
    return r


def home(people, returns=None, wed=((0, 1),), tanf=()):
    n = range(len(people)); paired = {i for w in wed for i in w}
    return dict(people=people, tax_unit=returns or [list(n)], marital_unit=[list(w) for w in wed] + [[i] for i in n if i not in paired],
                spm_unit={"is_tanf_enrolled": {m: m in tanf for m in MONTHS}})


def hand():
    """name -> homes that share a simulation"""
    ST = "nd_tanf_is_stepparent"; LO = "nd_tanf_is_left_out_child"; OUT = "nd_tanf_is_outside_household"
    def step(kid_ids, he, extra=(), she=None, **k):  # he is entered as the stepparent, everybody else as not
        return home([p(1, 30, **{ST: False}, **(she or {})), p(2, 32, **{ST: True}, **he), p(3, 8, kid_ids, dep=True, **{ST: False}), *extra], **k)
    def daughter(second=0, pension=0, more=0):  # a couple, one child with only her id, their daughter of 16 with both ids, and her baby. He alone earns 1,012
        return home([p(1, 38, pension=pension), p(2, 40, wages=1012), p(3, 8, (1, second), dep=True), p(4, 16, (1, 2), dep=True), p(5, 0, (4, AWAY), dep=True), *([p(6, 6, (1, 0), dep=True)] * more)])
    sets = {
        "K2 with a daughter of 16 and her baby: he alone earns 1,012": [daughter()],
        "K2 the same, and the mother has a pension of 829": [daughter(pension=829)],
        "K2 the same without the pension, and the second id names him": [daughter(second=2)],
        "K2 the same without the pension, and a second child with only her id": [daughter(more=1)],
    }
    return sets


def left(w): return max(w - max(.27 * w, 180), 0)
def share(m): return .5 if m <= 6 else .65 if m <= 9 else .75
def pay(need, income):
    if income >= need: return 0
    a = int(need - max(income, 0) + 1e-6); return a if a >= 10 else 0


def law(kind, truth, h, m):
    """h: a (she) and b (he) as wages; n children of the first sort, k of the second. Worked out by hand-written rules, apart from the model and from the builder's copy."""
    a, b, n, k = h["a"], h["b"], h["n"], h["k"]
    if kind == "Q1":  # n children without ids, k children of both, who are left out (two able parents)
        if truth == "theirs": return 0
        parent, other = (a, b) if truth == "hers" else (b, a)
        return pay(S[1][n], left(parent) * share(m) + max(left(other) - S[1][k], 0))
    if truth == "theirs": return S[0][n]  # Q2: n grandchildren alone: sections 37(4) and 63(1)
    return pay(S[1][n + 1], left(a) * share(m) + max(left(b) - 523, 0))  # the own child is hers with somebody else: she is a caretaker, he a stepparent


def groups(size=0, seed=0):
    return {"Q1": [], "Q2": []}
