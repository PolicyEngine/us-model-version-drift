"""Counts: main, the commit before and the new commit, against the awards by the manuals (calc.py). Prints counts and at most 200 homes."""
import collections, json, re, sys
import calc as k
C = collections.Counter; W = sys.argv[1]; CS = {c["name"]: c for c in json.load(open(W + "/cases.json"))}
M, O, N = (json.load(open(f"{W}/{t}.json")) for t in ("base", "old", "new")); lines = 0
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
    ex = [k.secondary_unit(u) or (rule == "new" and k.college_unit(u)) for u in U]; col = [rule == "new" and k.college_unit(u) for u in U]
    away = lambda p: (AD(p) and any(ful(p, f) for f in k.AW5)) or (not AD(p) and ful(p, "is_in_foster_care")); out = {id(p): away(p) or ex[i] for p, i in E}
    if any(any(isinstance(p.get(f), dict) and som(p, f) and not ful(p, f) for f in k.AWAY + ["is_in_foster_care"]) for p, i in E): return "part of the year"
    fine = lambda p: not k.d(p.get("qualified_medicaid_waiver_payments")) > 0 and not out[id(p)]
    earn = [i for p, i in E if fine(p) and AD(p) and (k.d(p.get("employment_income")) > 0 or k.d(p.get("self_employment_income")) > 0)]
    care = [i for p, i in E if fine(p) and (p["age"] >= 60 or p.get("is_disabled") or k.d(p.get("social_security_disability")) > 0 or k.ssi_year(p) > 0 or p.get("receives_ssi"))]
    if any(i != j for i in earn for j in care): return "possible caregiver"
    fos = lambda p: som(p, "is_in_foster_care")
    youth = any(AD(p) and all(fos(q) for q in U[i]["people"]) for p, i in E) if rule == "old" else any(AD(p) and fos(p) and not any(AD(q) and not fos(q) for q in U[i]["people"]) for p, i in E)
    if youth and any(AD(p) and not fos(p) for p, i in E): return "foster youth"
    others = len({i for p, i in E if not out[id(p)]})
    if any(ex[i] and not col[i] and any(AD(p) for p in u["people"]) for i, u in enumerate(U)) and others >= 2: return "adult student, two other units"
    if any(col): return "college student"
    return ""
def lawful(y, h, rule):
    """a settled home: everyone counts except foster children, adults away all year and exchange students of the rule; a waiver caregiver's pay doesn't count"""
    U = h["units"]; ful = lambda p, f: all(k.months(p.get(f, False), y)); ex = [k.secondary_unit(u) or (rule == "new" and k.college_unit(u)) for u in U]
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
        if O[n] != N[n] and not n.startswith(("draw", "row")): show("OTHER CASE MOVES", n, O[n], N[n])
        continue
    y, H = k.parse(c)
    for h in H:
        ix = [u["ix"] for u in h["units"]]; m, o, w = ([X[n][i] for i in ix] for X in (M, O, N))
        if n.startswith("old "):
            T["2016 to 2024: commit before = new commit", o == w] += 1; continue
        rows.append(dict(n=n, y=y, h=h, m=m, o=o, w=w, sweep=n.startswith("sweep")))
        hm = k.main_award(y, h); T["main = my hand amount", None if None in hm else hm == m] += 1
for a, b in sorted(T.items(), key=str): print(a, b)
yy = lambda y: "2025" if y == 2025 else "2026-27"
for rule, key in (("old", "o"), ("new", "w")):
    print(f"\n##### RECORDED HOMES, the {'commit before' if rule == 'old' else 'new commit'}"); A, U, D, mx, own, wai, exc, sw = C(), C(), C(), {}, C(), C(), C(), C(); k.COLLEGE = rule == "new"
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
        if y >= 2026 and any(k.secondary_unit(u) for u in h["units"]): exc[res] += 1
        if a != b and (y == 2025 or len(h["units"]) == 1): own[g + (tuple(t for t, f in (("foster child", any(not AD(p) and p.get("is_in_foster_care") for p in P)), ("facility", any(AD(p) and any(p.get(q) for q in k.AW5) for p in P)), ("waiver pay", any(p.get("qualified_medicaid_waiver_payments") for p in P))) if f),)] += 1
    for t, q in (("settled", A), ("kept", U), ("moves", D), ("movers in one unit or in 2025", own), ("with waiver pay", wai), ("can host a student in secondary school", exc), ("homes at the limits", sw)):
        print(t, sum(v for a, v in q.items()) if t not in ("kept",) else sum(v for a, v in q.items() if a[1] == "as on main")); [print("   ", a, b) for a, b in sorted(q.items(), key=str)]
    print("largest up, down", mx)
print("\n##### HOMES THAT DIFFER BETWEEN THE COMMIT BEFORE AND THE NEW COMMIT"); Q = C()
for r in rows:
    if r["o"] != r["w"]:
        a, b = kind(r["y"], r["h"], "old"), kind(r["y"], r["h"], "new"); Q[r["sweep"], a or "settled", b or "settled", "as on main now" if r["w"] == r["m"] else "not main now"] += 1
        if r["w"] != r["m"]: show("DIFFERS", r["n"], r["m"], r["o"], r["w"], line(r["h"]))
for a, b in sorted(Q.items(), key=str): print("  ", a, b)
print("\n##### ROWS OF THE LIST (main | commit before | new commit)"); k.COLLEGE = True
for n, c in CS.items():
    if n.startswith("row "): print("  ", n[4:], M[n], O[n], N[n], "main by hand", k.main_award(*(lambda t: (t[0], t[1][0]))(k.parse(c))))
print("\n##### NEW HOMES, 2,000 of each kind"); G = collections.defaultdict(list)
for n, c in CS.items():
    if n.startswith("draw "):
        y, H = k.parse(c)
        for h in H: G[n[5:].split(" | ")[0]].append((y, h, *([X[n][u["ix"]] for u in h["units"]] for X in (M, O, N))))
def without(h, test, drop):
    mem = [p for i, u in enumerate(h["units"]) for p in u["people"] if not test(p, i)]; return mem, [u for i, u in enumerate(h["units"]) if i not in drop]
def reads(nm, y, h):
    every = [p for u in h["units"] for p in u["people"]]; U = h["units"]; last = len(U) - 1; both = k.award(y, every, U, True)
    if nm.startswith("college"): return {"roommate": both, "on exchange": k.award(y, *without(h, lambda p, i: i == last, {last}), True)}
    if nm.startswith("neigh"): return {"settled": both}
    if nm.startswith("foster"): return {"foster child, own child out too": k.award(y, *without(h, lambda p, i: i == last, {last}), True), "foster child, own child counts": k.award(y, *without(h, lambda p, i: p.get("is_in_foster_care"), set()), True), "roommate": both}
    if nm.startswith("guest"): return {"roommate": both, "guest": k.award(y, *without(h, lambda p, i: i == last, {last}), True)}
    P = U[-1]["people"][-1]; return {"wages": both, "costs paid back": k.award(y, [dict(p, employment_income=0) if p is P else p for p in every], U, True)}
for nm, L in G.items():
    print(nm, len(L), "| main = my hand amount", sum(k.main_award(y, h) == m for y, h, m, o, w in L), "| new = main", sum(m == w for y, h, m, o, w in L), "| before = main", sum(m == o for y, h, m, o, w in L), "| before = new", sum(o == w for y, h, m, o, w in L)); X = [(sum(m), sum(o), sum(w), reads(nm, y, h), y, h) for y, h, m, o, w in L]
    for t in X[0][3]:
        z = C(({(1, 1): "right in both", (0, 1): "right only now", (1, 0): "right only on main", (0, 0): "right in neither"}[int(m == r[t]), int(w == r[t])]) for m, o, w, r, *_ in X)
        print(f"   if {t}:", dict(z), "| main wrong", sum(m != r[t] for m, o, w, r, *_ in X), "by at most", max(abs(m - r[t]) for m, o, w, r, *_ in X), "| now wrong", sum(w != r[t] for m, o, w, r, *_ in X), "by at most", max(abs(w - r[t]) for m, o, w, r, *_ in X), "(too little", max(r[t] - w for m, o, w, r, *_ in X), "too much", max(w - r[t] for m, o, w, r, *_ in X), ") | commit before wrong", sum(o != r[t] for m, o, w, r, *_ in X), "by at most", max(abs(o - r[t]) for m, o, w, r, *_ in X), "| further than main now", sum(abs(w - r[t]) > abs(m - r[t]) for m, o, w, r, *_ in X))
    print("   all readings one other award than now:", sum(len(set(r.values())) == 1 and w not in r.values() for m, o, w, r, *_ in X), "| readings agree:", sum(len(set(r.values())) == 1 for m, o, w, r, *_ in X), "| moves from main: up", sum(w > m for m, o, w, *_ in X), max(w - m for m, o, w, *_ in X), "down", sum(w < m for m, o, w, *_ in X), max(m - w for m, o, w, *_ in X))
    if nm.startswith("neigh"):
        for m, o, w, r, y, h in X:
            if w not in r.values(): show("NEIGHBOUR NOT RIGHT NOW", y, m, w, r, line(h))
    if nm.startswith("college") and "bill" not in nm or nm.startswith("foster"):
        for m, o, w, r, y, h in X:
            if w != m: show("KEPT KIND MOVES", nm, y, m, w, r, line(h))
print("\nlisted homes in all", lines)
