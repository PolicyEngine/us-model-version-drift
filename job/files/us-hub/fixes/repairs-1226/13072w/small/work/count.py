"""Made-up homes with student parents: main's result, the new result and the lawful amount.

The lawful amount is worked out here from the rules and the federal tables, not from the model:
- 7 U.S.C. 2015(e)(8): a full-time student who is the only (natural, adoptive or step) parent at home of a child under 12.
- 7 U.S.C. 2015(e)(5)(A): the parent who gives the care of a child under six, within the state's limit
  (one claim per household, or one for each child under six).
Child care for ages 6 to 11 is available. The entries never say who gives the care, so it is drawn here.
"""
import itertools, json, math, random, sys

HH = "AR GA IL IN KY MO".split()
CH = "CA IA KS MT NC ND NJ NV OK SD TX UT VT WA WI WY".split()
# Federal tables, 48 states: fiscal year 2027 (January 2027) and 2026 (August 2026, Indiana's last month with a limit).
T = {
    2027: dict(max=[0, 306, 562, 808, 1023, 1217, 1463, 1616, 1841], std=[217, 217, 217, 217, 229, 268, 308, 308, 308],
               gross=[0, 1729, 2345, 2960, 3575, 4191, 4806, 5421, 6037], net=[0, 1330, 1804, 2277, 2750, 3224, 3697, 4170, 4644], min=25),
    2026: dict(max=[0, 298, 546, 785, 994, 1183, 1421, 1571, 1789], std=[209, 209, 209, 209, 223, 261, 299, 299, 299],
               gross=[0, 1696, 2292, 2888, 3483, 4079, 4675, 5271, 5867], net=[0, 1305, 1763, 2221, 2680, 3138, 3596, 4055, 4513], min=24),
}
year = lambda st: 2026 if st == "IN" else 2027


def snap(st, size, earned):
    """Monthly SNAP, earned income only, no shelter costs. All amounts are whole dollars until 30 percent."""
    t = T[year(st)]
    if size == 0 or earned > t["gross"][size]:
        return 0
    assert earned % 5 == 0
    net = max(0, earned * 4 // 5 - t["std"][size])
    if net > t["net"][size]:
        return 0
    b = t["max"][size] - -(-net * 3 // 10)
    b = max(b, t["min"]) if size <= 2 else max(b, 0)
    return max(b, 95) if st == "NJ" and b >= 1 else b


def home(r, st):
    """Adults: study FT/PT/None, hours, monthly pay, tax unit, marital unit. Children: age, parents at home, tax unit, carer."""
    while True:
        kind = r.choices("two_single relative unmarried joint separate couple_single three_single half step".split(),
                         [26, 18, 18, 10, 6, 10, 5, 4, 3])[0]
        n = {"two_single": 2, "relative": r.choice([2, 2, 3]), "unmarried": 2, "joint": 2, "separate": 2,
             "couple_single": 3, "three_single": 3, "half": 2, "step": 2}[kind]
        A = []
        for i in range(n):
            study = r.choices(["FT", "PT", None], [66, 20, 14])[0]
            if study is None:
                h, w = r.randint(30, 40), r.uniform(8, 16)
            else:
                h = r.choices([0, r.randint(5, 19), r.randint(20, 28)], [42, 48, 10])[0]; w = r.uniform(8, 22)
            A.append(dict(study=study, hours=h, pay=5 * round(h * w * 52 / 12 / 5), age=r.randint(22, 45), tu=i, mu=i))
        age = lambda: r.choices([r.randint(0, 5), r.randint(6, 11), r.randint(12, 13)], [66, 28, 6])[0]
        C = []
        kid = lambda parents, tu: C.append(dict(age=age(), parents=parents, tu=tu))
        if kind in ("two_single", "three_single"):
            for i in range(n):
                for _ in range(1 if n == 3 else r.choice([1, 1, 1, 2])):
                    kid([i], i)
        elif kind == "relative":
            for _ in range(r.choice([1, 1, 2])):
                kid([0], 0)
        elif kind == "unmarried":
            if r.random() < .5:
                kid([0, 1], 0); kid([0, 1], 1)
            else:
                for _ in range(r.choice([1, 1, 2])):
                    kid([0, 1], 0)
        elif kind == "joint":
            A[1]["tu"] = 0; A[1]["mu"] = 0
            for _ in range(r.choice([1, 2])):
                kid([0, 1], 0)
        elif kind == "separate":
            A[1]["mu"] = 0
            for _ in range(r.choice([1, 2])):
                kid([0, 1], r.choice([0, 1]))
        elif kind == "couple_single":
            if r.random() < .6:
                A[1]["tu"] = 0; A[1]["mu"] = 0
            kid([0, 1], 0); kid([2], 2)
        elif kind == "half":
            kid([0, 1], 0); kid([0], 0)
        elif kind == "step":  # married, separate returns, each with a child from before: a stepparent is a parent
            A[1]["mu"] = 0
            kid([0, 1], 0); kid([0, 1], 1); C[0]["own"], C[1]["own"] = [0], [1]
        if any(a["study"] == "FT" for a in A) and any(c["age"] < 12 for c in C):
            break
    order = list(range(n)); r.shuffle(order)  # the order in which the adults are listed
    pos = {a: k for k, a in enumerate(order)}
    A = [A[i] for i in order]
    for c in C:
        c["parents"] = sorted(pos[i] for i in c["parents"])
        if "own" in c:
            c["own"] = [pos[i] for i in c["own"]]
        c["one_id"] = len(c.get("own", c["parents"])) == 1 and r.random() < .12  # the other parent's id left unknown
    return dict(st=st, kind=kind, A=A, C=C)


needs = lambda a: a["study"] is not None and a["hours"] < 20
young = lambda c: c["age"] < 6


def amount(h, exempt):
    """SNAP if the students who need an exemption are in the unit only when they are in `exempt`."""
    inn = [i for i, a in enumerate(h["A"]) if not needs(a) or i in exempt]
    return snap(h["st"], len(inn) + len(h["C"]), sum(h["A"][i]["pay"] for i in inn))


def lawful_sets(h):
    """Every lawful set of exempt students, one for each way the care can be shared between the parents at home."""
    A, C = h["A"], h["C"]
    single = {c["parents"][0] for c in C if c["age"] < 12 and len(c["parents"]) == 1
              and needs(A[c["parents"][0]]) and A[c["parents"][0]]["study"] == "FT"}
    for care in itertools.product(*[c["parents"] for c in C if young(c)]):
        claims = {i for i in care if needs(A[i])} - single
        if h["st"] in CH or not claims:
            yield single | claims
        else:  # one claim per household, for one of the parents who give care
            for i in sorted(claims):
                yield single | {i}


def ids(h, c):
    """The two parent ids of a child, as entered: 1, 2, ... for adults in the home, 91 and up for a parent elsewhere, 0 for unknown."""
    p = c.get("own", c["parents"])
    if len(p) == 2:
        return [p[0] + 1, p[1] + 1]
    return [p[0] + 1, 0 if c["one_id"] else 91 + h["C"].index(c)]


def by_main(h):
    """Main: students who need a claim take the claims in list order."""
    limit = sum(map(young, h["C"]))
    limit = min(limit, 1) if h["st"] in HH else limit
    got = [i for i, a in enumerate(h["A"]) if needs(a)][:limit]
    return set(got)


def by_new(h, with_ids):
    """The new rule: main's result, unless both ids of a child show, for every student who needs a claim, an only parent at home."""
    A, C, old = h["A"], h["C"], by_main(h)
    if not with_ids or not any(map(young, C)):
        return old
    alone = lambda i: sum(x["mu"] == A[i]["mu"] for x in A) == 1 and sum(x["tu"] == A[i]["tu"] for x in A) == 1
    keep = set()
    for c in C:
        a, b = ids(h, c)
        if b >= 91 and alone(a - 1) and needs(A[a - 1]) and (c["age"] < 12 if A[a - 1]["study"] == "FT" else young(c)):
            keep.add(a - 1)
    if {i for i, a in enumerate(A) if needs(a)} - keep:
        return old
    if h["st"] in HH and sum(A[i]["study"] == "PT" for i in keep) > 1:
        return old
    return keep


def homes(per_state=110, seed=13072):
    r = random.Random(seed)
    out = []
    for st in HH + CH:
        for _ in range(per_state):
            h = home(r, st)
            sets = list(lawful_sets(h))
            h["law"] = sorted(r.choice(sets))
            h["sets"] = [sorted(s) for s in sets]
            out.append(h)
    return out


if __name__ == "__main__":
    H = homes()
    GROUP = {"two_single": "Two or three single parents", "three_single": "Two or three single parents", "relative": "Single parent and one or two other students or workers without a child",
             "unmarried": "Unmarried parents who file apart", "half": "Unmarried parents who file apart", "joint": "Married parents", "separate": "Married parents", "step": "Married parents",
             "couple_single": "A couple and a single parent"}
    for with_ids in (True, False):
        table, moved, further_any, worst = {}, 0, 0, 0
        for h in H:
            law, main, new = amount(h, set(h["law"])), amount(h, by_main(h)), amount(h, by_new(h, with_ids))
            cell = {(1, 1): "both", (0, 1): "now", (1, 0): "main", (0, 0): "neither"}[(main == law, new == law)]
            row = table.setdefault(GROUP[h["kind"]], dict(n=0, both=0, now=0, main=0, neither=0, moved=0, further=0))
            row["n"] += 1; row[cell] += 1; row["moved"] += main != new
            row["further"] += abs(new - law) > abs(main - law)
            for s in h["sets"]:  # every other way to share the care
                l = amount(h, set(s)); further_any += abs(new - l) > abs(main - l)
        print("with ids" if with_ids else "without ids", "homes", len(H), "| further in any lawful set:", further_any)
        for g, row in table.items():
            print("  ", g, row)
        print("   all", {k: sum(r[k] for r in table.values()) for k in row})
