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
    APR = {"2026-04": True}; LOF, OUTF, F = {LO: False}, {OUT: False}, {}
    def partner(hers, common, entry=None, both=None, he=None, monthly=None):  # her return with the children, his own; entry: how the common child is entered
        f = {LO: False} if entry else {}; g = {OUT: False} if he else {}
        return home([p(1, 30, **f, **g), p(2, 32, wages=2000, **f, **({OUT: he} if he else {})), p(3, 8, hers, dep=True, **f, **g), p(4, 2, common, dep=True, **({LO: entry} if entry else {}), **g)], returns=[[0, 2, 3], [1]], wed=())
    sets = {
        "partner earns 2000, both children with her id, the common one entered as left out: every month": [partner((1, 0), (1, 0), True)],
        "the same, entered for April alone": [partner((1, 0), (1, 0), APR)],
        "the same without the entry": [partner((1, 0), (1, 0))],
        "the partner entered as outside and the common child with both ids as left out, every month": [partner((1, 0), (1, 2), True, he=True)],
        "no ids, the common child entered as left out, every month": [partner((0, 0), (0, 0), True)],
        "stepfather earns 1194, her child of 8 with two ids, a child of 6 on SSI: her id, no id": [home([p(1, 30), p(2, 32, wages=1194), p(3, 8, (1, AWAY), dep=True), p(4, 6, x, dep=True, ssi=500)]) for x in ((1, 0), (0, 0))],
        "partner earns 1194, the same": [home([p(1, 30), p(2, 32, wages=1194), p(3, 8, (1, AWAY), dep=True), p(4, 6, x, dep=True, ssi=500)], returns=[[0, 2, 3], [1]], wed=()) for x in ((1, 0), (0, 0))],
        "entered stepfather on TANF, she earns 800 and pays 218, hers with her id, the common child with both": [home([p(1, 30, wages=800, pays=218, **{ST: False}), p(2, 32, **{ST: True}), p(3, 8, (1, 0), dep=True, **{ST: False}), p(4, 2, (1, 2), dep=True, **{ST: False})], tanf=MONTHS)],
        "a child each, hers with her id and one away, his with only the id of the mother away: he earns 0, 2000": [home([p(1, 32), p(2, 34, wages=w), p(3, 8, (1, AWAY), dep=True), p(4, 4, (AWAY2, 0), dep=True)]) for w in (0, 2000)],
        "the same, his with his id too": [home([p(1, 32), p(2, 34, wages=w), p(3, 8, (1, AWAY), dep=True), p(4, 4, (AWAY2, 2), dep=True)]) for w in (0, 2000)],
        "entered stepfather with 6025, 6025.01, 15500, 15500.01 in the bank": [step((1, 0), dict(bank=x)) for x in (6025, 6025.01, 15500, 15500.01)],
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


def groups(size=1000, seed=27127):
    r = random.Random(seed); out = {"Q1": [], "Q2": []}
    wage = lambda q, mid: 0 if r.random() > q else int(min(max(mid * 2.718281828 ** (.7 * (r.random() + r.random() + r.random() - 1.5) * 2), 60), 5000))
    for kind in out:
        for i in range(size):
            h = dict(a=wage(.5, 900), b=wage(.8, 1600), n=1 + (r.random() < .35), k=1 + (r.random() < .25)) if kind == "Q1" else dict(a=wage(.4, 900), b=wage(.7, 1600), n=1 + (r.random() < .4), k=1)
            if kind == "Q1": kids = [p(3 + j, r.randint(6, 12), dep=True) for j in range(h["n"])] + [p(10 + j, r.randint(0, 5), (1, 2), dep=True) for j in range(h["k"])]
            else: kids = [p(3 + j, r.randint(1, 9), (AWAY, AWAY2), dep=True) for j in range(h["n"])] + [p(10, r.randint(10, 17), (1, 0), dep=True)]
            ages = (r.randint(28, 45), r.randint(28, 48)) if kind == "Q1" else (r.randint(48, 60), r.randint(48, 62))
            out[kind].append((h, home([p(1, ages[0], wages=h["a"]), p(2, ages[1], wages=h["b"]), *kids])))
    return out
