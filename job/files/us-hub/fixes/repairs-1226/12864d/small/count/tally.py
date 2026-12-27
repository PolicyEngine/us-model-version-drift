"""Counts: main, the public commit 992ef47b16 ("commit before") and the new commit (and the new commit without its edit in in_eap_separate_household, "alt"), against the awards by the manuals (calc.py). Prints counts and at most 200 homes."""
import collections, json, re, sys
import calc as k
C = collections.Counter; W = sys.argv[1]; CS = {c["name"]: c for c in json.load(open(W + "/cases.json"))}
M, O, N, A_ = (json.load(open(f"{W}/{t}.json")) for t in ("base", "old", "new", "alt")); lines = 0
def show(*a):
    global lines
    lines += 1
    if lines <= 200: print("  ", *a)
def facts(p): return " ".join([str(p["age"])] + [f"{a}={v}" for a, v in p.items() if a != "age" and v not in (0, False, "CITIZEN")])
def line(h): return " || ".join(" + ".join(facts(p) for p in u["people"]) + f" [{u['fuel']} {u['heat']} {u['elec']} {u['dw']}{' rent' if u['eir'] else ''}]" for u in h["units"])
AD = lambda p: p["age"] >= 18
def kind(y, h, rule):
    """which entries don't settle the home, by the rule of the commit before ('old') or of the new commit"""
    U = h["units"]; E = [(p, i) for i, u in enumerate(U) for p in u["people"]]; ful = lambda p, f: all(k.months(p.get(f, False), y)); som = lambda p, f: any(k.months(p.get(f, False), y))
    k.NEW = rule == "new"; ex = [k.student_unit(u) for u in U]; col = [rule == "old" and k.college_unit(u) for u in U]
    away = lambda p: (AD(p) and any(ful(p, f) for f in k.AW5)) or (not AD(p) and ful(p, "is_in_foster_care")); out = {id(p): away(p) or ex[i] for p, i in E}
    if any(any(isinstance(p.get(f), dict) and som(p, f) and not ful(p, f) for f in k.AWAY + ["is_in_foster_care"]) for p, i in E): return "part of the year"
    fine = lambda p: not k.d(p.get("qualified_medicaid_waiver_payments")) > 0 and not out[id(p)]
    earn = [i for p, i in E if fine(p) and AD(p) and (k.d(p.get("employment_income")) > 0 or k.d(p.get("self_employment_income")) > 0)]
    care = [i for p, i in E if fine(p) and (p["age"] >= 60 or p.get("is_disabled") or k.d(p.get("social_security_disability")) > 0 or k.ssi_year(p) > 0 or p.get("receives_ssi"))]
    if any(i != j for i in earn for j in care): return "possible caregiver"
    fos = lambda p: som(p, "is_in_foster_care")
    youth = any(AD(p) and fos(p) and not any(AD(q) and not fos(q) for q in U[i]["people"]) for p, i in E)
    if youth and any(AD(p) and not fos(p) for p, i in E): return "foster youth"
    if rule == "new": return "student who can be on exchange" if any(ex[i] and any(AD(p) for p in u["people"]) for i, u in enumerate(U)) else ""
    others = len({i for p, i in E if not out[id(p)]})
    if any(ex[i] and not col[i] and any(AD(p) for p in u["people"]) for i, u in enumerate(U)) and others >= 2: return "adult student, two other units"
    if any(col): return "college student"
    return ""
def lawful(y, h, rule):
    """a settled home: everyone counts except foster children, adults away all year and exchange students of the rule; a waiver caregiver's pay doesn't count"""
    U = h["units"]; ful = lambda p, f: all(k.months(p.get(f, False), y)); k.NEW = rule == "new"; ex = [k.student_unit(u) for u in U]
    out = lambda p, i: ex[i] or (AD(p) and any(ful(p, f) for f in k.AW5)) or (not AD(p) and ful(p, "is_in_foster_care"))
    mem = [p for i, u in enumerate(U) for p in u["people"] if not out(p, i)]
    if not any(AD(p) for p in mem): return None
    return k.award(y, mem, [u for i, u in enumerate(U) if not ex[i]], True)
def law25(h, y=2025):
    s = 0
    for u in h["units"]:
        away = lambda p: (AD(p) and any(all(k.months(p.get(f, False), y)) for f in k.AW5)) or (not AD(p) and all(k.months(p.get("is_in_foster_care", False), y)))
        mem = [p for p in u["people"] if not away(p)]
        if not any(AD(p) for p in mem): mem = u["people"]
        s += k.award(y, mem, [u]) if any(AD(p) for p in mem) else 0
    return s
rows = []; T = C()
for n, c in CS.items():
    T["cases", "commit before = new commit", O[n] == N[n]] += 1
    if not re.match(r"(count|sweep|mine|more|kinds|open|carer|last|old) ", n):
        if O[n] != N[n] and not n.startswith(("draw", "row", "pair")): show("OTHER CASE MOVES", n, O[n], N[n])
        continue
    y, H = k.parse(c)
    for h in H:
        ix = [u["ix"] for u in h["units"]]; m, o, w, x4 = ([X[n][i] for i in ix] for X in (M, O, N, A_))
        if n.startswith("old "):
            T["2016 to 2024: commit before = new commit", o == w] += 1; T["2016 to 2024: as on main", "before 2021" if y < 2021 else "from 2021", m == w] += 1; continue
        rows.append(dict(n=n, y=y, h=h, m=m, o=o, w=w, x=x4, sweep=n.startswith("sweep")))
        hm = k.main_award(y, h); T["main = my hand amount", None if None in hm else hm == m] += 1
for a, b in sorted(T.items(), key=str): print(a, b)
yy = lambda y: "2025" if y == 2025 else "2026-27"
for rule, key in (("old", "o"), ("new", "w")):
    print(f"\n##### RECORDED HOMES, the {'commit before' if rule == 'old' else 'new commit'}"); A, U, D, mx, own, wai, exc, sw = C(), C(), C(), {}, C(), C(), C(), C(); k.NEW = rule == "new"
    for r in rows:
        y, h, a, b = r["y"], r["h"], sum(r["m"]), sum(r[key]); kd = kind(y, h, rule) if y >= 2026 else ""
        law = law25(h) if y == 2025 else None if kd else lawful(y, h, rule)
        if r["sweep"]: sw[yy(y), kd or "settled", "kept as on main" if kd and r["m"] == r[key] else "right now" if b == law else "WRONG NOW"] += 1; continue
        if kd:
            U[kd, "as on main", r["m"] == r[key]] += 1; R = k.readings(y, h); v = {x[1] for x in R.values()} if R else {None}
            if len(v) == 1 and None not in v and b not in v: U[kd, "every reading gives one other award"] += 1
            if r["m"] != r[key]: show("KEPT KIND MOVES", kd, r["n"], r["m"], r[key], "readings", sorted(v, key=str), line(h))
            continue
        res = {(True, True): "right in both", (False, True): "right only now", (True, False): "right only on main", (False, False): "right in neither"}[a == law, b == law]; A[yy(y), res] += 1
        if b != law: show("NOT RIGHT NOW", rule, r["n"], a, b, law, line(h))
        g = (yy(y), "one unit" if len(h["units"]) == 1 else "two or more"); D[g + ("up" if b > a else "down" if b < a else "same",)] += 1; s = mx.setdefault(g, [0, 0]); s[0] = max(s[0], b - a); s[1] = max(s[1], a - b)
        P = [p for u in h["units"] for p in u["people"]]
        if y >= 2026 and any(p.get("qualified_medicaid_waiver_payments") for p in P): wai[res] += 1
        if y >= 2026 and any(k.student_unit(u) for u in h["units"]): exc[res] += 1
        if a != b and (y == 2025 or len(h["units"]) == 1): own[g + (tuple(t for t, f in (("foster child", any(not AD(p) and p.get("is_in_foster_care") for p in P)), ("facility", any(AD(p) and any(p.get(q) for q in k.AW5) for p in P)), ("waiver pay", any(p.get("qualified_medicaid_waiver_payments") for p in P))) if f),)] += 1
    for t, q in (("settled", A), ("kept", U), ("moves", D), ("movers in one unit or in 2025", own), ("with waiver pay", wai), ("settled homes with a unit of such students (new: under 18 only)", exc), ("homes at the limits", sw)):
        print(t, sum(v for a, v in q.items()) if t not in ("kept",) else sum(v for a, v in q.items() if a[1] == "as on main")); [print("   ", a, b) for a, b in sorted(q.items(), key=str)]
    print("largest up, down", mx)
print("\n##### HOMES THAT DIFFER BETWEEN THE COMMIT BEFORE AND THE NEW COMMIT"); Q = C()
for r in rows:
    if r["w"] != r["x"]:
        k.NEW = True; R = k.readings(r["y"], r["h"]); v = sorted({x[1] for x in R.values()}, key=str) if R else None; Q["ALT", "right in some reading", "with the edit", sum(r["w"]) in (v or []), "without", sum(r["x"]) in (v or [])] += 1
    if r["o"] != r["w"]:
        a, b = kind(r["y"], r["h"], "old"), kind(r["y"], r["h"], "new"); Q[r["sweep"], a or "settled", b or "settled", "as on main now" if r["w"] == r["m"] else "not main now"] += 1
        if r["w"] != r["m"]: show("DIFFERS", r["n"], r["m"], r["o"], r["w"], line(r["h"]))
for a, b in sorted(Q.items(), key=str): print("  ", a, b)
print("\n##### ROWS (main | commit before | new commit | without the edit in separate_household)"); k.NEW = True
for n, c in CS.items():
    if n.startswith("row "):
        y, H = k.parse(c); print("  ", y, n[4:], M[n], O[n], N[n], A_[n], "main by hand", k.main_award(y, H[0]) if y in k.T else "-", "readings", sorted({x[1] for x in k.readings(y, H[0]).values()}, key=str) if y in k.T else "-")
print("\n##### NEW HOMES, 2,000 of each kind"); G = collections.defaultdict(list)
for n, c in CS.items():
    if n.startswith(("draw ", "pair ")):
        y, H = k.parse(c)
        for h in H: G[n[:5] + n[5:].split(" | ")[0]].append((y, h, *([X[n][u["ix"]] for u in h["units"]] for X in (M, O, N, A_))))
def gone(p, y): return (AD(p) and any(all(k.months(p.get(f, False), y)) for f in k.AW5)) or (not AD(p) and bool(p.get("is_in_foster_care")))
def without(h, test, drop):
    mem = [p for i, u in enumerate(h["units"]) for p in u["people"] if not test(p, i)]; return mem, [u for i, u in enumerate(h["units"]) if i not in drop]
def reads(nm, y, h):
    every = [p for u in h["units"] for p in u["people"]]; U = h["units"]; last = len(U) - 1; both = k.award(y, [p for p in every if not (nm.startswith("student and") and gone(p, y))], U, True)
    if nm.startswith(("college", "student", "two students")): return {"roommate": both, "on exchange": k.award(y, *without(h, lambda p, i: i == last or (nm.startswith("student and") and gone(p, y)), {last}), True)}
    if nm.startswith("neigh"): return {"settled": both}
    if nm.startswith("foster"): return {"foster child, own child out too": k.award(y, *without(h, lambda p, i: i == last, {last}), True), "foster child, own child counts": k.award(y, *without(h, lambda p, i: p.get("is_in_foster_care"), set()), True), "roommate": both}
    if nm.startswith("guest"): return {"roommate": both, "guest": k.award(y, *without(h, lambda p, i: i == last, {last}), True)}
    P = U[-1]["people"][-1]; return {"wages": both, "costs paid back": k.award(y, [dict(p, employment_income=0) if p is P else p for p in every], U, True)}
def table(X, key, r): return dict(C({(1, 1): "right in both", (0, 1): "right only now", (1, 0): "right only on main", (0, 0): "right in neither"}[int(x["m"] == x["r"][r]), int(x[key] == x["r"][r])] for x in X))
for nm, L in G.items():
    if nm.startswith("pair "): continue
    nm = nm[5:]; print(nm, len(L), "| main = my hand amount", sum(k.main_award(y, h) == m for y, h, m, *_ in L), "| new = main", sum(m == w for y, h, m, o, w, x in L), "| commit before = main", sum(m == o for y, h, m, o, w, x in L), "| without the edit = main", sum(m == x for y, h, m, o, w, x in L))
    X = [dict(m=sum(m), o=sum(o), w=sum(w), x=sum(x), r=reads(nm, y, h), y=y, h=h) for y, h, m, o, w, x in L]
    for t in X[0]["r"]:
        far = lambda q: max(abs(x[q] - x["r"][t]) for x in X)
        print(f"   if {t}: now", table(X, "w", t), "| main wrong", sum(x["m"] != x["r"][t] for x in X), "by at most", far("m"), "| now wrong", sum(x["w"] != x["r"][t] for x in X), "by at most", far("w"), "| commit before wrong", sum(x["o"] != x["r"][t] for x in X), "by at most", far("o"), "| further than main: now", sum(abs(x["w"] - x["r"][t]) > abs(x["m"] - x["r"][t]) for x in X), "commit before", sum(abs(x["o"] - x["r"][t]) > abs(x["m"] - x["r"][t]) for x in X), "without the edit", sum(abs(x["x"] - x["r"][t]) > abs(x["m"] - x["r"][t]) for x in X), "| without the edit", table(X, "x", t))
    same = [x for x in X if len(set(x["r"].values())) == 1]
    print("   readings agree", len(same), "and now differs from it", sum(x["w"] not in x["r"].values() for x in same), "by at most", max([abs(x["w"] - next(iter(x["r"].values()))) for x in same] or [0]), "| moves from main: up", sum(x["w"] > x["m"] for x in X), max(x["w"] - x["m"] for x in X), "down", sum(x["w"] < x["m"] for x in X), max(x["m"] - x["w"] for x in X))
    for x in X:
        if nm.startswith("neigh") and x["w"] not in x["r"].values(): show("NEIGHBOUR NOT RIGHT NOW", x["y"], x["m"], x["w"], x["r"], line(x["h"]))
        if nm.startswith(("college", "student", "two students", "foster")) and x["w"] != x["m"]: show("KEPT KIND MOVES", nm, x["y"], x["m"], x["w"], x["r"], line(x["h"]))
print("\n##### ENTERED ALL THE SAME: the home without and with the guest or the money, awards of the home together, new commit")
for nm, L in G.items():
    if not nm.startswith("pair "): continue
    Z = collections.defaultdict(list)
    for (y, h0, m0, o0, w0, x0), (_, h1, m1, o1, w1, x1) in zip(L[::2], L[1::2]):
        a, b = kind(y, h0, "new"), kind(y, h1, "new"); g = "stands alone only with the entry" if b and not a else "one household with and without it" if not a and not b else "stands alone with and without it" if a and b else "stands alone only without the entry"
        Z[g].append((abs(sum(w1) - sum(w0)), sum(w0), sum(w1), sum(m0), sum(m1), max(abs(p - q) for p, q in zip(w0 + [0] * (len(w1) - len(w0)), w1)), y, h0, h1))
    print(nm[5:], len(L) // 2, "pairs")
    for g, z in Z.items():
        z.sort(key=lambda t: -t[0]); print("   ", g, len(z), "| changes", sum(t[0] > 0 for t in z), "| home's awards together by at most", z[0][0], "up", max(t[2] - t[1] for t in z), "down", max(t[1] - t[2] for t in z), "| one unit's award by at most", max(t[5] for t in z), "| by number of units", {n: max(t[0] for t in z if len(t[8]["units"]) == n) for n in sorted({len(t[8]["units"]) for t in z})})
        for t in z[:2]: print("       ", t[6], "without", t[1], "with", t[2], "main", t[3], t[4], line(t[8]))
print("\nlisted homes in all", lines)
