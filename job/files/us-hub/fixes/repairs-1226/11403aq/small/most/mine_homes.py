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
    sets = {
        "K2 one child with her id: he alone earns 716; she has a pension of 560 too": [home([p(1, 30, pension=x), p(2, 32, wages=716), p(3, 8, (1, 0), dep=True)]) for x in (0, 560)],
        "K2 two children with her id: he alone earns 716; she has a pension of 773 too": [home([p(1, 30, pension=x), p(2, 32, wages=716), p(3, 8, (1, 0), dep=True), p(4, 6, (1, 0), dep=True)]) for x in (0, 773)],
        "K10 no ids, one other child, one of both left out, he has a pension of 953": [home([p(1, 30, **{LO: False}), p(2, 32, pension=953, **{LO: False}), p(3, 8, dep=True, **{LO: False}), p(4, 2, dep=True, **{LO: True})])],
        "K10 no ids, two other children, one of both left out, he has a pension of 1166": [home([p(1, 30, **{LO: False}), p(2, 32, pension=1166, **{LO: False}), p(3, 8, dep=True, **{LO: False}), p(4, 6, dep=True, **{LO: False}), p(5, 2, dep=True, **{LO: True})])],
        "K10 no ids, one other child, two of both left out, he has a pension of 953": [home([p(1, 30, **{LO: False}), p(2, 32, pension=953, **{LO: False}), p(3, 8, dep=True, **{LO: False}), p(4, 2, dep=True, **{LO: True}), p(5, 1, dep=True, **{LO: True})])],
        "K10 the same, and he is entered as the stepparent": [home([p(1, 30, **{LO: False, ST: False}), p(2, 32, pension=953, **{LO: False, ST: True}), p(3, 8, dep=True, **{LO: False, ST: False}), p(4, 2, dep=True, **{LO: True, ST: False}), p(5, 1, dep=True, **{LO: True, ST: False})])],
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
