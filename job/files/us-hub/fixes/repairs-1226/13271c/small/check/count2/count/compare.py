"""Counts only: before and after against the lawful amounts."""
import json, sys
from collections import Counter
sys.path.insert(0, sys.argv[1])
import draw, named  # noqa: E402

L = ("published", "main", "before", "now", "newer main", "newer now"); A = {k: json.load(open(f"/w/mine-{k.replace(' ', '-')}.json")) for k in L}
print("##### NAMED: name | " + " | ".join(L) + " | law if owed | main by hand | now by hand")
for i, row in enumerate([*named.COOLING, ("fuel",)]):
    name, law, m, n = (row[0], *row[4:7]) if len(row) == 7 else (named.FUEL_ROW[0], *named.FUEL_ROW[3:6])
    v = [A[k]["named"][i] for k in L]; v = [x[0] if isinstance(x, list) else x for x in v]
    ok = all(isinstance(x, float) for x in v) and abs(v[1] - m) < 0.01 and abs(v[3] - n) < 0.01
    print(" | ".join(str(x) for x in (name, *v, law, m, n, "as by hand" if ok else "DIFFERENT")))
homes, _ = draw.groups(); near = lambda a, b: abs(a - b) < 0.01; odd = []; KIND, ONE = Counter(), []
for year, made in homes.items():
    V = {k: A[k]["homes"][str(year)] for k in L}
    if any(isinstance(x, str) for v in V.values() for x in v): print(year, "STOPS", {k: next((x for x in V[k] if isinstance(x, str)), "") for k in V}); continue
    c, w, f = Counter(), Counter(), Counter()
    for i, (home, bill) in enumerate(made):
        p, m, b, n = (V[k][i] for k in L[:4]); law = draw.owed(home, year, bill); pay = float(min(bill, draw.MAX[year]))
        months = [x for x in (6, 7, 8) if draw.month_passes(home, year, x)]; by_year = [x for x in (6, 7) if draw.year_passes(home, year, x)]
        rule = pay if m or (months and by_year) else 0.0; what = (year, i, p, m, b, n, law, months, by_year, bill, [(q.age, q.wages / 100, [s / 100 for s in q.ssi], q.disabled) for q in home])
        c["right in both" if near(m, law) and near(n, law) else "only now" if near(n, law) else "only on main" if near(m, law) else "in neither"] += 1
        w["paid now, not on main"] += n > m; w["paid on main, not now"] += n < m; w["paid before this repair, not now"] += n < b; w["the same, by law $0"] += n < b and law == 0; w["paid now, not before this repair"] += n > b
        w["new payment, no month passes"] += n > m and not months; w["new payment, only August's month passes"] += n > m and months == [8]
        w["not the described rule"] += not near(n, rule); w["one month passes, still $0"] += n == 0 and bool(months); w["paid although no month passes"] += n > 0 and not months
        f["further than published"] += abs(n - law) > abs(p - law) + 0.01; f["further than main"] += abs(n - law) > abs(m - law) + 0.01
        paid = abs(n) > abs(m) + 0.01; f["account paid: further than main"] += paid
        if f["further than published"] and abs(n - law) > abs(p - law) + 0.01: f["further than published, SSI months 6-8: " + str(sorted({x for q in home for x in (6, 7, 8) if q.ssi[x - 1]})) + (", as on main" if near(n, m) else ", moved")] += 1
        if abs(n - law) > abs(p - law) + 0.01:
            q = [x for x in home if any(x.ssi)]; also = any(x.age >= 60 or x.age < 6 or x.disabled for x in home)
            both = any(sum(x.ssi[t - 1] > 0 for x in q) == len(q) for t in (6, 7)); kind = f"{len(q)} with SSI, " + ("all of them in June or in July, " if both else "never all of them in June or in July, ") + ("another vulnerable member" if also else "no other vulnerable member") + (", SSI in August only" if not any(x.ssi[t - 1] for x in q for t in (6, 7)) and any(x.ssi[7] for x in q) else "")
            KIND[kind] += 1
            if len(q) == 1 and "August only" not in kind: ONE.append(what)
        if not near(n, rule) or (near(m, law) and not near(n, law)) or (near(b, law) and not near(n, law)): odd.append(what)
    print("#####", year, len(made), "homes that owe the bill:", dict(c)); print("  ", dict(w)); print("  ", dict(f)); print("   newer main differs from main:", sum(not near(x, y) for x, y in zip(V["main"], V["newer main"])), "| newer now differs from now:", sum(not near(x, y) for x, y in zip(V["now"], V["newer now"])))
for g in ("model's SSI", "fuel"):
    V = {k: A[k]["homes"][g] for k in L}
    if any(isinstance(v, str) for v in V.values()): print(g, "STOPS", {k: v if isinstance(v, str) else "" for k, v in V.items()}); continue
    d = lambda x, y: sum(not near(s, t) for s, t in zip(V[x], V[y])); print("#####", g, len(V["now"]), "homes | now differs from main", d("main", "now"), "| from before this repair", d("before", "now"), "| above main", sum(n > m + 0.01 for m, n in zip(V["main"], V["now"])), "| newer main from main", d("main", "newer main"), "| newer now from now", d("now", "newer now"))
    if g == "fuel": print("   largest up", round(max(n - m for m, n in zip(V["main"], V["now"])), 2), "largest down", round(max(m - n for m, n in zip(V["main"], V["now"])), 2))
print("##### FURTHER THAN PUBLISHED BY KIND"); [print("  ", v, k) for k, v in sorted(KIND.items())]
print("##### ONE RECIPIENT, NOT AUGUST ONLY", len(ONE))
for row in ONE[:12]: print(json.dumps(row)[:600])
print("##### ODD", len(odd), "(at most 60 shown)")
for row in odd[:60]: print(json.dumps(row)[:700])
