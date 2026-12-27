"""Counts for main, the public commit ("before") and the final commit ("now"). calc.py holds the amounts by the manuals' tables. Prints counts and at most 200 homes."""
import collections, json, re, sys
import calc as k, homes as g
C = collections.Counter; W = sys.argv[1]; CS = {c["name"]: c for c in json.load(open(W + "/cases.json"))}; M, O, N = (json.load(open(f"{W}/{t}.json")) for t in ("main", "old", "new")); lines = 0
def show(*a):
    global lines
    lines += 1
    if lines <= 200: print("  ", *a)
def facts(p): return " ".join([str(p["age"])] + [f"{a}={'part of the year' if isinstance(v, dict) else v}" for a, v in p.items() if a != "age" and v not in (0, False, "CITIZEN")])
def line(h): return " || ".join(" + ".join(facts(p) for p in u["people"]) + f" [{u['fuel']} {u['heat']} {u['elec']} {u['dw']}{' rent' if u['eir'] else ''}]" for u in h["units"])
AD = lambda p: p["age"] >= 18; ful = lambda p, f, y: all(k.months(p.get(f, False), y)); som = lambda p, f, y: any(k.months(p.get(f, False), y))
def away(p, y): return any(ful(p, f, y) for f in (k.AW5 if AD(p) else g.ANY_AGE + ["is_in_foster_care"]))
def table(L): return dict(C({(1, 1): "right in both", (0, 1): "right only now", (1, 0): "right only on main", (0, 0): "right in neither"}[int(m == l), int(w == l)] for m, w, l in L))
def wrong(L): return f"{sum(m != l for m, w, l in L)} by at most {max([abs(m - l) for m, w, l in L] or [0])}"
print("##### NEW HOMES, 2021 to 2025"); one, two, none, H25 = [], [], C(), C(); per = C()
for n in [n for n in CS if n.startswith("new ") and not CS[n].get("twin")]:
    y, H = k.parse(CS[n]); ia = 0
    for i, h in enumerate(H):
        ix = [u["ix"] for u in h["units"]]; m, o, w = ([X[n][j] for j in ix] for X in (M, O, N)); nu = len(ix); lost = any(away(p, y) for u in h["units"] for p in u["people"])
        A = M[n + " A"][ia:ia + nu]; ia += nu; B = M[n + " B"][i]; key = (y, "one SPM unit" if nu == 1 else "two SPM units", "somebody left out" if lost else "nobody left out")
        per[key + ("homes",)] += 1; per[key + ("before = main",)] += o == m; per[key + ("now = main",)] += w == m
        if nu == 2 and w != m: show("TWO UNITS, NOT AS ON MAIN", y, m, w, line(h))
        if nu == 1 and not lost and w != m: show("NOBODY LEFT OUT, NOT AS ON MAIN", y, m, w, line(h))
        (one if nu == 1 else two).append((sum(m), sum(w), sum(A), B, sum(o), lost, y, any(p.get("qualified_medicaid_waiver_payments") for u in h["units"] for p in u["people"])))
        if nu == 1 and w != A: show("ONE UNIT, NOT RIGHT NOW", y, m, w, A, line(h))
        if y == 2025:
            hm = k.main_award(y, h); H25["main = my hand amount", None if None in hm else hm == m] += 1
            law = [k.award(y, [p for p in u["people"] if not away(p, y)], [u]) for u in h["units"]]; H25["main's award for the twin = my hand amount", None if None in law else law == A] += 1
            if None not in law and law != A: show("TWIN DIFFERS FROM THE HAND AMOUNT", y, A, law, line(h))
            pool = k.award(y, [p for u in h["units"] for p in u["people"] if not away(p, y)], h["units"]); H25["main's award for the pooled twin = my hand amount", None if pool is None else pool == B] += 1
            if pool not in (None, B): show("POOLED TWIN DIFFERS FROM THE HAND AMOUNT", y, B, pool, line(h))
for a, b in sorted(per.items(), key=str): print("  ", *a, b)
print("one SPM unit, the law = main's award for the home without the people left out:", len(one), table([(x[0], x[1], x[2]) for x in one]), "| moves", sum(x[0] != x[1] for x in one), "up at most", max(x[1] - x[0] for x in one), "down at most", max(x[0] - x[1] for x in one))
for t, L in (("all", two), ("somebody left out", [x for x in two if x[5]]), ("nobody left out", [x for x in two if not x[5]])):
    print("two SPM units,", t, len(L), "| if boarders (apart): now wrong", wrong([(x[1], 0, x[2]) for x in L]), "before wrong", wrong([(x[4], 0, x[2]) for x in L]), "| if roommates (one household): now wrong", wrong([(x[1], 0, x[3]) for x in L]), "before wrong", wrong([(x[4], 0, x[3]) for x in L]), "| both the same", sum(x[2] == x[3] for x in L), "and now differs", wrong([(x[1], 0, x[2]) for x in L if x[2] == x[3]]))
print("2025 by hand:", dict(H25))
print("\n##### RECORDED HOMES"); T = C(); mv = collections.defaultdict(list); R25, waiver = [], []; X26 = C()
def kind(y, h):
    """2026 and 2027: which entries don't settle the home (the public commit's rules)"""
    U = h["units"]; E = [(p, i) for i, u in enumerate(U) for p in u["people"]]; ex = [k.student_unit(u) for u in U]; gone = {id(p): away(p, y) or ex[i] for p, i in E}
    if any(any(isinstance(p.get(f), dict) and som(p, f, y) and not ful(p, f, y) for f in k.AWAY + ["is_in_foster_care"]) for p, i in E): return "part of the year"
    fine = lambda p: not k.d(p.get("qualified_medicaid_waiver_payments")) > 0 and not gone[id(p)]
    earn = [i for p, i in E if fine(p) and AD(p) and (k.d(p.get("employment_income")) > 0 or k.d(p.get("self_employment_income")) > 0)]
    care = [i for p, i in E if fine(p) and (p["age"] >= 60 or p.get("is_disabled") or k.d(p.get("social_security_disability")) > 0 or k.ssi_year(p) > 0 or p.get("receives_ssi"))]
    fos = lambda p: som(p, "is_in_foster_care", y); youth = any(AD(p) and fos(p) and not any(AD(q) and not fos(q) for q in U[i]["people"]) for p, i in E)
    return "kept" if any(i != j for i in earn for j in care) or (youth and any(AD(p) and not fos(p) for p, i in E)) or any(ex[i] and any(AD(p) for p in u["people"]) for i, u in enumerate(U)) else ""
for n, c in CS.items():
    if c.get("twin") or not re.match(r"(count|sweep|mine|more|kinds|open|carer|last|old) ", n): continue
    y, H = k.parse(c); it = 0; tw = M.get(n + " A")
    for h in H:
        ix = [u["ix"] for u in h["units"]]; m, o, w = ([X[n][j] for j in ix] for X in (M, O, N)); nu = len(ix); a, z, b = sum(m), sum(o), sum(w); P = [p for u in h["units"] for p in u["people"]]; lost = any(away(p, y) for p in P)
        A = None
        if tw is not None:
            left = [u for u in h["units"] if any(not away(p, y) for p in u["people"])]; A = tw[it:it + len(left)]; it += len(left)
        if y >= 2026:
            X26["before = now", o == w] += 1
            if o != w: show("2026 OR 2027 DIFFERS FROM THE PUBLIC COMMIT", n, m, o, w, line(h))
            if not n.startswith("sweep") and any(p.get("qualified_medicaid_waiver_payments") for p in P) and not kind(y, h):
                U = h["units"]; ex = [k.student_unit(u) for u in U]; mem = [p for i, u in enumerate(U) for p in u["people"] if not ex[i] and not away(p, y)]; un = [u for i, u in enumerate(U) if not ex[i]]
                if any(AD(p) for p in mem): waiver.append((a, b, k.award(y, mem, un, True), k.award(y, mem, un, False), len(U)))
            continue
        set_ = "2016 to 2024" if n.startswith("old ") else "2025, at the limits" if n.startswith("sweep") else "2025"; t = (set_, "before 2021" if y < 2021 else "from 2021", "one SPM unit" if nu == 1 else "two or more")
        T[t + ("homes",)] += 1; T[t + ("somebody left out",)] += lost; T[t + ("before moved from main",)] += o != m; T[t + ("now moves from main",)] += w != m
        if w != m: mv[t].append(b - a)
        if nu > 1 and w != m: show("TWO OR MORE UNITS, NOT AS ON MAIN", n, m, w, line(h))
        host = any(AD(p) and not away(p, y) for p in P)
        if set_ == "2016 to 2024" and w != m: T[t + ("moves to main's award without the people left out", A == w if A is not None else None)] += 1
        if set_ == "2025":
            law = [k.award(y, [p for p in u["people"] if not away(p, y)] if any(AD(p) and not away(p, y) for p in u["people"]) else u["people"], [u]) if any(AD(p) for p in u["people"]) else 0 for u in h["units"]]
            mem = [p for p in P if not away(p, y)] if host else P; R25.append((a, b, z, None if None in law else sum(law), k.award(y, mem, h["units"]), nu, lost, line(h), any(p.get("qualified_medicaid_waiver_payments") for p in P)))
for a, b in sorted(T.items(), key=str): print("  ", *a, b)
print("largest moves (down, up)", {" ".join(t): (min(v), max(v)) for t, v in mv.items()}); print("2026 and 2027", dict(X26))
F = [x for x in R25 if x[3] is not None and x[5] == 1]; print("2025, one SPM unit:", len(F), table([(x[0], x[1], x[3]) for x in F]), "| not worked out", sum(x[3] is None for x in R25))
for x in F:
    if x[1] != x[3]: show("2025, ONE UNIT, NOT RIGHT NOW", x[0], x[1], x[3], x[7])
for t, L in (("all", [x for x in R25 if x[5] > 1]), ("without waiver pay", [x for x in R25 if x[5] > 1 and not x[8]]), ("somebody left out", [x for x in R25 if x[5] > 1 and x[6]])):
    L = [x for x in L if None not in (x[3], x[4])]; print("2025, two or more SPM units,", t, len(L), "| if boarders (apart): now wrong", wrong([(x[1], 0, x[3]) for x in L]), "before wrong", wrong([(x[2], 0, x[3]) for x in L]), "| if roommates: now wrong", wrong([(x[1], 0, x[4]) for x in L]), "before wrong", wrong([(x[2], 0, x[4]) for x in L]), "| the two readings differ", sum(x[3] != x[4] for x in L), "by at most", max(abs(x[3] - x[4]) for x in L))
V = [x for x in waiver if None not in x]; print("\n##### WAIVER PAY, settled homes of 2026 and 2027:", len(V), "| if the pay doesn't count", table([(x[0], x[1], x[2]) for x in V]), "| if it counts as wages", table([(x[0], x[1], x[3]) for x in V]), "now wrong", wrong([(x[1], 0, x[3]) for x in V]), "main wrong", wrong([(x[0], 0, x[3]) for x in V]), "further than main", sum(abs(x[1] - x[3]) > abs(x[0] - x[3]) for x in V), "| main wrong if it doesn't count", wrong([(x[0], 0, x[2]) for x in V]))
print("\n##### EXAMPLES AND TEST CASES (main | before | now)")
for n in CS:
    if n.startswith(("example ", "CASE ")): print("  ", n, "|", M[n], O[n], N[n])
print("listed homes in all", lines)
