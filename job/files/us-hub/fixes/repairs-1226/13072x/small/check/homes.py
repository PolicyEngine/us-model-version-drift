"""Second, separate set of made-up homes for the SNAP student rule: households, the lawful amount by hand rules, and two orders of the claims.
Nothing here reads the model or the other count's files."""
import itertools, random
HH = "AR GA IL KY MO".split()                                   # one claim per household in January 2027
CH = "CA IA KS MT NC ND NV OK SD TX UT VT WA WI WY".split()      # one claim per child under six
FREE = ["PA", "OH"]                                             # no limit
T = {  # 48 states: maximum allotment, standard deduction, gross and net limit, minimum
    2025: dict(m=[0, 292, 536, 768, 975, 1158, 1390, 1536, 1756], d=[0, 204, 204, 204, 217, 254, 291, 291, 291], g=[0, 1632, 2215, 2798, 3380, 3963, 4546, 5129, 5712], n=[0, 1255, 1704, 2152, 2600, 3049, 3497, 3945, 4394], x=23),
    2026: dict(m=[0, 298, 546, 785, 994, 1183, 1421, 1571, 1789], d=[0, 209, 209, 209, 223, 261, 299, 299, 299], g=[0, 1696, 2292, 2888, 3483, 4079, 4675, 5271, 5867], n=[0, 1305, 1763, 2221, 2680, 3138, 3596, 4055, 4513], x=24),
    2027: dict(m=[0, 306, 562, 808, 1023, 1217, 1463, 1616, 1841], d=[0, 217, 217, 217, 229, 268, 308, 308, 308], g=[0, 1729, 2345, 2960, 3575, 4191, 4806, 5421, 6037], n=[0, 1330, 1804, 2277, 2750, 3224, 3697, 4170, 4644], x=25)}


def snap(fy, size, pay):
    t = T[fy]
    if pay > t["g"][size]: return 0
    net = max(0, pay * 4 // 5 - t["d"][size])
    if net > t["n"][size]: return 0
    b = max(0, t["m"][size] - -(-net * 3 // 10))
    return max(b, t["x"]) if size <= 2 else b


def adult(r, study=None, hours=None):
    s = study or r.choices(["FT", "PT", "-"], [55, 28, 17])[0]
    h = r.randint(25, 40) if s == "-" else hours if hours is not None else r.choices([0, r.randint(5, 19), r.randint(20, 28)], [45, 46, 9])[0]
    return dict(s=s, h=h, pay=5 * round(h * r.uniform(8, 20) * 52 / 60), age=r.randint(20, 45))


def home(r, st):
    """Groups of adults who live together: S = a full-time only parent, O = another only parent, R = no child, X = child of 12 or 13, C = a couple, U = S and a partner who share a child."""
    kind = r.choices(["S+O+R", "S+C+R", "S+C", "S+O", "S+R", "S+R+R", "U", "U+R", "S+O+O", "S+X+O", "O+R", "C", "S+N+R"], [16, 10, 10, 10, 10, 5, 8, 6, 6, 5, 5, 4, 5])[0]
    A, C = [], []
    def put(a, tu=None, mu=None):
        A.append(a); a["tu"] = len(A) - 1 if tu is None else tu; a["mu"] = len(A) - 1 if mu is None else mu; return len(A) - 1
    kid = lambda lo, hi, par, tu: C.append(dict(age=r.randint(lo, hi), par=par, tu=tu))
    small = lambda: (0, 5) if r.random() < .75 else (6, 11)
    for g in kind.split("+"):
        if g in "SU":
            a = put(adult(r, "FT", r.choices([0, r.randint(5, 19)], [50, 50])[0]))
            for _ in range(1 + (r.random() < .25)): kid(*small(), [a], a)
            if g == "U":
                b = put(adult(r)); kid(0, 5, [a, b], r.choice([a, b]))
        elif g == "O": a = put(adult(r)); kid(*small(), [a], a)
        elif g == "N": a = put(adult(r, "-")); kid(*small(), [a], a)
        elif g == "X": a = put(adult(r, r.choice(["FT", "PT"]))); kid(12, 13, [a], a)
        elif g == "R": put(adult(r, r.choice(["FT", "FT", "PT"])))
        elif g == "C":
            a = put(adult(r)); w = r.random(); b = put(adult(r), a if w < .5 else None, a if w < .75 else None); kid(*small(), [a, b], a)
    o = list(range(len(A))); r.shuffle(o); pos = {a: k for k, a in enumerate(o)}
    for a in A: a["tu"], a["mu"] = pos[a["tu"]], pos[a["mu"]]
    for q in C: q["par"] = sorted(pos[i] for i in q["par"]); q["tu"] = pos[q["tu"]]; q["one"] = len(q["par"]) == 1 and r.random() < .05
    return dict(st=st, kind=kind, A=[A[i] for i in o], C=C, mo="2027-01", fy=2027)


def homes(n, seed=271226):
    r = random.Random(seed); return [home(r, st) for st in HH + CH + FREE for _ in range(n)]


needs = lambda a: a["s"] != "-" and a["h"] < 20
def ids(h, k):
    q = h["C"][k]; p = q["par"]; return [p[0] + 1, p[1] + 1 if len(p) == 2 else 0 if q.get("one") else 81 + k]
def alone(h, i): return all(j == i or (b["tu"] != h["A"][i]["tu"] and b["mu"] != h["A"][i]["mu"]) for j, b in enumerate(h["A"]))
def singles(h, seen=False):
    """Full-time students who need an exemption and are the only parent at home of a child under 12. seen: only if both ids show it."""
    return {q["par"][0] for q in h["C"] if q["age"] < 12 and len(q["par"]) == 1 and not (seen and q.get("one")) and alone(h, q["par"][0]) and needs(h["A"][q["par"][0]]) and h["A"][q["par"][0]]["s"] == "FT"}
def amount(h, ex):
    inn = [i for i, a in enumerate(h["A"]) if not needs(a) or i in ex]
    return snap(h["fy"], len(inn) + len(h["C"]), sum(h["A"][i]["pay"] for i in inn))
def law(h, wide=False):
    """(weight, exempt set) for each way to share the care of the children under six between their parents at home, or, wide, between all adults."""
    S, Y, out = singles(h), [q for q in h["C"] if q["age"] < 6], []
    for care in itertools.product(*[range(len(h["A"])) if wide else q["par"] for q in Y]):
        c = {i for i in care if needs(h["A"][i])} - S
        out += [(1 / len(c), S | {i}) for i in sorted(c)] if h["st"] in HH and c else [(1, S | c)]
    t = sum(w for w, _ in out); return [(w / t, x) for w, x in out]
def claims(h):
    """Main: students who need a claim, in list order."""
    y = sum(q["age"] < 6 for q in h["C"]); line = [i for i, a in enumerate(h["A"]) if needs(a)]
    return line if h["st"] in FREE and y else line[:min(y, 1) if h["st"] in HH else y]
def order(h, own_first=False, leave_queue=False):
    """The commit's rule in my words; own_first puts a student who has main's claim and an own open child before one without such a child,
    and leave_queue lets a student whom the unknown-id clause exempts use up no claim."""
    S, M, Y = singles(h, True), claims(h), [k for k, q in enumerate(h["C"]) if q["age"] < 6]
    if h["st"] in FREE: return S | set(M)
    left = [k for k in Y if not (len(h["C"][k]["par"]) == 1 and not h["C"][k].get("one") and h["C"][k]["par"][0] in S)]
    own = {i for k in left for i in h["C"][k]["par"]}
    maybe = {q["par"][0] for q in h["C"] if q["age"] < 12 and q.get("one") and alone(h, q["par"][0]) and needs(h["A"][q["par"][0]]) and h["A"][q["par"][0]]["s"] == "FT"} if S and Y else set()
    line = [i for i, a in enumerate(h["A"]) if needs(a) and i not in S and (i in M or i in own) and not (leave_queue and i in maybe)]
    if own_first: line.sort(key=lambda i: 0 if i in M and i in own else 1 if i in M else 2)
    return S | maybe | set(line[:min(len(left), 1) if h["st"] in HH else len(left)])


def situation(hs):
    """One dict for core's SimulationBuilder. Categorical eligibility off, no utility allowance: the federal rules alone."""
    P, M, F, X, S, H = {}, {}, {}, {}, {}, {}
    for k, h in enumerate(hs):
        n = len(h["A"]); A = [f"h{k}a{i}" for i in range(n)]; C = [f"h{k}c{j}" for j in range(len(h["C"]))]
        for i, a in enumerate(h["A"]):
            p = P[A[i]] = dict(person_id=i + 1, age=a["age"])
            if a["s"] != "-": p["is_full_time_college_student" if a["s"] == "FT" else "is_part_time_college_student"] = True
            if a["h"]: p.update(weekly_hours_worked_before_lsr=a["h"], employment_income_before_lsr=a.get("year", a["pay"] * 12))
        for j, q in enumerate(h["C"]):
            P[C[j]] = dict(person_id=n + j + 1, age=q["age"], **({} if h.get("noids") else dict(zip(("parent_1_id", "parent_2_id"), ids(h, j)))))
        for u in sorted({a["mu"] for a in h["A"]}): M[f"m{k}_{u}"] = dict(members=[A[i] for i, a in enumerate(h["A"]) if a["mu"] == u])
        for c in C: M["m" + c] = dict(members=[c])
        for u in sorted({a["tu"] for a in h["A"]}): X[f"t{k}_{u}"] = dict(members=[A[i] for i, a in enumerate(h["A"]) if a["tu"] == u] + [C[j] for j, q in enumerate(h["C"]) if q["tu"] == u])
        F[f"f{k}"] = dict(members=A + C); H[f"h{k}"] = dict(members=A + C, state_code=h["st"])
        S[f"s{k}"] = dict(members=A + C, tanf=0, meets_snap_categorical_eligibility={h["mo"]: False}, snap_utility_allowance={h["mo"]: 0})
    return dict(people=P, marital_units=M, families=F, tax_units=X, spm_units=S, households=H)
