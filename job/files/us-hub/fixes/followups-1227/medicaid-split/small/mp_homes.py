"""Made-up homes for the Medicaid parents count. Each home is a true family; the entries (parent ids, child counts) are made from it later.

A home: state, year, kind, people {name: age, wages, interest, undocumented, parents (true, at home), spouse}, returns [{filers, dependents}].
"""
import random

SEED = 202612280500


def person(age, wages=0, interest=0, parents=(), spouse=None, undocumented=False):
    return dict(age=age, wages=wages, interest=interest, parents=list(parents), spouse=spouse, undocumented=undocumented)


def home(kind, state, year, people, returns, **more):
    return dict(kind=kind, state=state, year=year, people=people, returns=[dict(filers=f, dependents=d) for f, d in returns], **more)


FPL2 = {2016: 18_430, 2025: 21_150, 2026: 21_640}


def spouses(r, sub):
    """Two spouses, A and B. P is A's parent; Q (and R) are B's."""
    state, year = r.choice(["OH", "CA", "TX", "NY", "PA", "GA", "MT"]), r.choice([2025, 2025, 2026])
    wage = lambda top: r.choice([0, r.randrange(1_000, top)])
    pay = lambda: r.choice([0, r.randrange(5_000, 25_000), r.randrange(12_000, 60_000), r.randrange(12_000, 60_000)])
    age = lambda: r.choice([18, 18, 18, 18, 17, 20, 22])
    p = {"P": person(r.randint(38, 56), pay())}
    p["A"] = person(age(), wage(20_000), parents=["P"], spouse="B")
    p["B"] = person(age(), wage(20_000), r.choice([0, 0, 300, 1_500]), spouse="A")
    p["Q"] = person(r.randint(38, 56), pay())
    p["B"]["parents"] = ["Q"]
    ret_p, ret_q, more = [["P"], ["A"]], [["Q"], ["B"]], []
    if r.random() < 0.35:
        p["C"] = person(r.randint(2, 16), parents=["P"])
        ret_p[1].append("C")
    if r.random() < 0.15:
        p["D"] = person(r.randint(2, 16), parents=["Q"])
        ret_q[1].append("D")
    if r.random() < 0.2:
        p["K"] = person(r.randint(0, 2), parents=["A", "B"])
        (ret_p if r.random() < 0.5 else ret_q)[1].append("K")
    if sub == "joint parents on one side":
        p["R"] = person(r.randint(38, 56), pay(), spouse="Q")
        p["Q"]["spouse"] = "R"
        ret_q[0].append("R")
    if sub == "unmarried parents on one side":
        p["R"] = person(r.randint(38, 56), pay())
        more.append([["R"], []])
    if sub in ("joint parents on one side", "unmarried parents on one side"):
        p["B"]["parents"] = ["Q", "R"]
        if "D" in p:
            p["D"]["parents"] = ["Q", "R"]
    if sub == "the other claimant is the first spouse's second parent":
        # P and Q are A's unmarried parents. Q claims the daughter-in-law.
        p["A"]["parents"], p["B"]["parents"] = ["P", "Q"], []
        p["B"]["interest"] = 1_500
        for c in ("C", "D"):
            if c in p:
                p[c]["parents"] = ["P", "Q"]
    if sub == "both spouses on one return":
        p.pop("Q"), p.pop("D", None)
        p["B"]["parents"] = []
        p["B"]["interest"] = 1_500
        if "K" in p and "K" not in ret_p[1]:
            ret_p[1].append("K")
        ret_p[1].insert(1, "B")
        return home("spouses: " + sub, state, year, p, [ret_p])
    return home("spouses: " + sub, state, year, p, [ret_p, ret_q, *more])


def partners(r, sub):
    """Montana, and Hawaii in 2016. X claims J, Y claims N."""
    state, year = r.choice([("MT", 2025), ("MT", 2026), ("HI", 2016)])
    top = (0.29 if state == "MT" else 1.10) * FPL2[year]
    pay = lambda: r.choice([0, r.randrange(500, int(top * 0.95)), r.randrange(500, int(top * 0.95))])
    kid = lambda parents, chance: person(r.randint(1, 16), parents=parents, undocumented=r.random() < chance)
    p = {"X": person(r.randint(25, 48), pay())}
    p["J"] = kid(["X"], 0.7)
    p["Y"] = person(r.randint(25, 48), pay())
    returns = [[["X"], ["J"]], [["Y"], ["N"]]]
    if sub == "unmarried parents":
        p["N"] = kid(["Y", "X"], 0.2)
        if r.random() < 0.3:
            p["J"]["parents"] = ["X", "Y"]
    else:
        p["N"] = kid(["Y"], 0.2)
    if sub == "a couple and a sister" or (sub == "unmarried parents" and False):
        p["Z"] = person(r.randint(25, 48), pay(), spouse="X")
        p["X"]["spouse"] = "Z"
        p["J"]["parents"] = ["Z", "X"]
        returns[0][0].append("Z")
    if sub == "sisters, one with a grown child":
        p["W"] = person(r.randint(19, 24), r.randrange(8_000, 30_000), parents=["X"])
        returns.append([["W"], []])
    if sub == "unmarried parents" and r.random() < 0.25:
        p["M"] = kid(["X"], 0.7)
        returns[0][1].append("M")
    return home("partners: " + sub, state, year, p, returns)


def ordinary(r, sub):
    state, year = r.choice(["OH", "CA", "TX", "NY", "MT", "GA"]), r.choice([2025, 2026])
    pay = lambda: r.choice([0, r.randrange(3_000, 25_000), r.randrange(12_000, 60_000)])
    kids = lambda parents: {f"c{i}": person(r.choice([1, 4, 8, 12, 16, 18]), parents=parents) for i in range(r.randint(1, 3))}
    p = {"P": person(r.randint(28, 50), pay())}
    if sub == "single parent":
        p |= kids(["P"])
        return home("ordinary: " + sub, state, year, p, [[["P"], [c for c in p if c != "P"]]])
    if sub == "married parents":
        p["Q"] = person(r.randint(28, 50), pay(), spouse="P")
        p["P"]["spouse"] = "Q"
        p |= kids(["P", "Q"])
        return home("ordinary: " + sub, state, year, p, [[["P", "Q"], [c for c in p if c not in "PQ"]]])
    if sub == "unmarried parents":
        p["Q"] = person(r.randint(28, 50), pay())
        p |= kids(["P", "Q"])
        return home("ordinary: " + sub, state, year, p, [[["P"], [c for c in p if c not in "PQ"]], [["Q"], []]])
    if sub == "three generations":
        p["P"]["age"] = r.randint(38, 56)
        p["M"] = person(r.choice([17, 18]), r.choice([0, 4_000]), parents=["P"])
        p["K"] = person(1, parents=["M"])
        return home("ordinary: " + sub, state, year, p, [[["P"], ["M", "K"]]])
    if sub == "a dependent whose spouse files alone":
        p["P"]["age"] = r.randint(38, 56)
        p["A"] = person(r.choice([18, 20]), parents=["P"], spouse="B")
        p["B"] = person(r.randint(19, 26), r.randrange(8_000, 30_000), spouse="A")
        return home("ordinary: " + sub, state, year, p, [[["P"], ["A"]], [["B"], []]])
    raise ValueError(sub)


KINDS = [
    (spouses, "one parent on each side", 150),
    (spouses, "joint parents on one side", 40),
    (spouses, "unmarried parents on one side", 25),
    (spouses, "the other claimant is the first spouse's second parent", 15),
    (spouses, "both spouses on one return", 20),
    (partners, "unmarried parents", 100),
    (partners, "sisters", 60),
    (partners, "a couple and a sister", 25),
    (partners, "sisters, one with a grown child", 15),
    (ordinary, "single parent", 40),
    (ordinary, "married parents", 40),
    (ordinary, "unmarried parents", 40),
    (ordinary, "three generations", 15),
    (ordinary, "a dependent whose spouse files alone", 15),
]


def chosen():
    A = lambda **k: person(18, 15_727, spouse="B", **k)
    B = lambda **k: person(18, 11_113, 451, spouse="A", **k)
    found = lambda q=36_000: dict(P=person(46, 28_000), A=A(parents=["P"]), B=B(parents=["Q"]), Q=person(48, q))
    two = [[["P"], ["A"]], [["Q"], ["B"]]]
    J = lambda **k: person(13, parents=["X"], undocumented=True, **k)
    out = [
        home("chosen: the found home", "OH", 2025, found(), two, twin="spouses"),
        home("chosen: P and Q are A's parents, Q claims B", "OH", 2025, dict(P=person(46, 28_000), A=A(parents=["P", "Q"]), B=B(), Q=person(48, 36_000)), two, twin="spouses"),
        home("chosen: the found home, second parent $20,000", "OH", 2025, found(20_000), two),
        home("chosen: the found home in 2026", "OH", 2026, found(), two),
        home("chosen: Montana, X is N's second parent", "MT", 2026, dict(X=person(40, 5_985), J=J(), Y=person(38, 2_170), N=person(10, parents=["Y", "X"])), [[["X"], ["J"]], [["Y"], ["N"]]]),
        home("chosen: Montana, two sisters", "MT", 2026, dict(X=person(40, 5_985), J=J(), Y=person(38, 2_170), N=person(10, parents=["Y"])), [[["X"], ["J"]], [["Y"], ["N"]]]),
        home("chosen: Montana, X is N's second parent, grown niece W", "MT", 2026, dict(X=person(40, 5_985), J=J(), Y=person(38, 2_170), N=person(10, parents=["Y", "X"]), W=person(20, 9_000)), [[["X"], ["J"]], [["Y"], ["N"]], [["W"], []]], twin="grown"),
        home("chosen: Montana, two sisters, X's grown child W names nobody", "MT", 2026, dict(X=person(40, 5_985), J=J(), Y=person(38, 2_170), N=person(10, parents=["Y"]), W=person(20, 9_000, parents=["X"])), [[["X"], ["J"]], [["Y"], ["N"]], [["W"], []]], twin="grown", silent=["W"]),
        home("chosen: Hawaii 2016, X is N's second parent", "HI", 2016, dict(X=person(40, 11_937), J=person(9, parents=["X"], undocumented=True), Y=person(38, 4_230), N=person(1, parents=["Y", "X"])), [[["X"], ["J"]], [["Y"], ["N"]]]),
        home("chosen: Hawaii 2016, two sisters", "HI", 2016, dict(X=person(40, 11_937), J=person(9, parents=["X"], undocumented=True), Y=person(38, 4_230), N=person(1, parents=["Y"])), [[["X"], ["J"]], [["Y"], ["N"]]]),
    ]
    return out


def claimed_by_other(r, sub):
    """P claims A, their child. B, A's spouse, is claimed by Q, who isn't B's parent. B's parents live elsewhere, and nobody enters their ids."""
    state, year = r.choice(["OH", "CA", "TX", "NY", "PA", "GA"]), r.choice([2025, 2025, 2026])
    pay = lambda: r.choice([0, r.randrange(5_000, 25_000), r.randrange(12_000, 60_000), r.randrange(12_000, 60_000)])
    p = {"P": person(r.randint(40, 56), pay())}
    p["A"] = person(r.choice([18, 19, 20, 22]), r.choice([0, r.randrange(1_000, 15_000)]), parents=["P"], spouse="B")
    p["B"] = person(r.choice([19, 20, 21, 22, 23]), r.choice([0, r.randrange(1_000, 20_000)]), r.choice([0, 0, 1_500]), spouse="A")
    p["Q"] = person(r.randint(40, 60) if sub == "an aunt" else p["B"]["age"] + r.randint(2, 11), pay())
    return home("others: " + sub, state, year, p, [[["P"], ["A"]], [["Q"], ["B"]]])


def chosen_too():
    """More chosen homes, behind the random ones, so that these keep their numbers."""
    two = [[["P"], ["A"]], [["Q"], ["B"]]]
    def found(interest, age=18):
        return dict(P=person(46, 28_000), A=person(age, 15_727, parents=["P"], spouse="B"), B=person(age, 11_113, interest, parents=["Q"], spouse="A"), Q=person(48, 36_000))
    def other(age, **more):
        return dict(P=person(46, 28_000), A=person(20, parents=["P"], spouse="B"), B=person(20, 4_000, spouse="A") | more, Q=person(age, 40_000))
    return [
        home("chosen: the found home, $450 of interest", "OH", 2025, found(450), two),
        home("chosen: the found home, spouses of 19", "OH", 2025, found(451, 19), two),
        home("chosen: P and Q are A's parents, Q claims B, all 22", "OH", 2025, dict(P=person(51, 21_131), A=person(22, parents=["P", "Q"], spouse="B"), B=person(22, 0, 1_500, spouse="A"), Q=person(46, 14_447)), two),
        home("chosen: an aunt of 45 claims B", "OH", 2025, other(45), two),
        home("chosen: an aunt of 45 claims B, who names a parent elsewhere", "OH", 2025, other(45, elsewhere=True), two),
        *(home(f"chosen: a claimant {years} years older than B, no parent", "OH", 2025, other(20 + years), two) for years in (11, 12, 13)),
    ]


def all_homes(seed=SEED):
    r = random.Random(seed)
    homes = chosen()
    for make, sub, n in KINDS:
        homes += [make(r, sub) for _ in range(n)]
    homes += chosen_too()
    r = random.Random(seed + 1)
    for sub in ("an aunt", "a sister or cousin less than 12 years older"):
        homes += [claimed_by_other(r, sub) for _ in range(30)]
    for i, h in enumerate(homes):
        h["id"] = i
        for c in h["people"].values():
            c["parents"] = [q for q in c["parents"] if q in h["people"]]
        first = [x for t in h["returns"] for x in t["filers"] + t["dependents"]]
        assert sorted(first) == sorted(h["people"]), (h["kind"], first)
    return homes


STYLES = ("ids", "one id", "counts", "none")


def entries(h, style):
    """What the family enters about parents. 'one id': a child names only the parent who claims them, or the first, and parents enter counts."""
    number = {n: i + 1 for i, n in enumerate(h["people"])}
    claims = {d: t["filers"] for t in h["returns"] for d in t["dependents"]}
    out = {}
    for n, c in h["people"].items():
        e = {}
        if style in ("ids", "one id"):
            e["person_id"] = number[n]
            named = c["parents"][:2]
            if style == "one id" and named:
                named = [q for q in named if q in claims.get(n, [])][:1] or named[:1]
            if n in h.get("silent", ()) and style == "one id":
                named = []
            for slot, q in enumerate(named, 1):
                e[f"parent_{slot}_id"] = number[q]
            if c.get("elsewhere"):
                e["parent_1_id"] = 99
        if style in ("one id", "counts"):
            count = sum(n in d["parents"] for d in h["people"].values())
            if count:
                e["own_children_in_household"] = count
        out[n] = e
    return out
