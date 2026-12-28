"""Main, 090f132e1b and the new commit against the hand rule: compare.py <folder with main.json, earlier.json, new.json> <this folder>."""
import json, sys

sys.path.insert(0, sys.argv[2])
import homes as H  # noqa: E402

got = {k: json.load(open(f"{sys.argv[1]}/{k}.json")) for k in ("main", "earlier", "new")}
problems = []
year = lambda row: sum(row[1])
def hand(h, mode): return [[float(x) for x in col] for col in zip(*(H.month(h, m, mode) for m in range(1, 13)))]
MODE = {"main": "main", "earlier": "earlier", "new": "law"}
money = lambda x: f"${x:,.2f}"
def about(h):
    a = "; ".join(f"{p['role']} {float(p['wages']):,.0f}" + (f" business {float(p['business']):,.0f}" if p["business"] else "") + (f" child support paid {float(p['child_support']):,.2f}/month" if p["child_support"] else "")
                  + (f" alimony paid {float(p['alimony']):,.2f}/month" if p["alimony"] else "") for p in h["adults"])
    return f"{h['year']} [{a}] in care {h['kids']} older {h['older']}" + (f" total {float(h['total']):,.2f} ({h['note']})" if h["total"] is not None else "") + (" enrolled" if h["enrolled"] else "") + (" homeless" if h["homeless"] else "") + (" TAFDC" if h["tafdc"] else "")
def count(rows, a, b, law):
    near = [(abs(x - l) - abs(y - l), i) for i, (x, y, l) in enumerate(zip(a, b, law)) if abs(x - l) - abs(y - l) > 0.05]
    far = [(abs(y - l) - abs(x - l), i) for i, (x, y, l) in enumerate(zip(a, b, law)) if abs(y - l) - abs(x - l) > 0.05]
    text = f"{len(near)} nearer" + (f" ({money(sum(x for x, _ in near))}, largest {money(max(near)[0])})" if near else "") + f", {len(far)} further" + (f" ({money(sum(x for x, _ in far))}, largest {money(max(far)[0])})" if far else "")
    return text, near, far
total = {}
for key, rows in H.sets().items():
    print(f"\n##### {key}: {len(rows)} homes, {sum(H.paid(h) > 0 for h in rows)} pay support")
    law = [sum(hand(h, "law")[1]) for h in rows]
    for label in got:
        off = 0
        for i, h in enumerate(rows):
            mine = hand(h, MODE[label]); model = got[label][key][i]
            aid = max(abs(a - b) for a, b in zip(mine[1], model[1])); fee = max((abs(a - b) for a, b, x in zip(mine[0], model[0], mine[1]) if x), default=0)
            if max(aid, fee) > 0.02:
                off += 1
                if off <= 6: print("   hand and model differ", label, about(h), "| hand", money(sum(mine[1])), "model", money(year(model)), "month", round(aid, 3), round(fee, 3))
        if off and not key.startswith("total"): problems.append(f"{key} {label}: {off} differ from the hand rule")
        other = [i for i in range(len(rows)) if max(abs(a - b) for x, y in zip(got[label][key][i], got[label][key + " | second household first"][i]) for a, b in zip(x, y)) > 0.005]
        if other: problems.append(f"{key} {label}: {len(other)} change with a second household"); print("   changes with a second household", label, about(rows[other[0]]))
        print(f"   {label}: equals the hand rule in {len(rows) - off} of {len(rows)}; a second household first changes {len(other)}")
    a, b, c = ([year(x) for x in got[k][key]] for k in ("main", "earlier", "new"))
    for name, x, y in (("main to the new commit", a, c), ("main to 090f132e1b", a, b), ("090f132e1b to the new commit", b, c)):
        text, near, far = count(rows, x, y, law); print("  ", name + ":", text)
        for d, i in sorted(far, reverse=True)[:5]: print("      further", money(d), about(rows[i]), "|", money(a[i]), money(b[i]), money(c[i]), "by law", money(law[i]))
        total.setdefault(name, []).append((key, len(near), len(far), max([0] + [d for d, _ in near]), max([0] + [d for d, _ in far]), len(rows)))
    moved = [i for i in range(len(rows)) if abs(b[i] - c[i]) > 0.05]
    print(f"   moved against 090f132e1b: {len(moved)}, of them without support paid: {sum(H.paid(rows[i]) == 0 for i in moved)}; below main: {sum(c[i] < a[i] - 0.05 for i in range(len(rows)))}")
    if not key.startswith("total") and any(H.paid(rows[i]) == 0 for i in moved): problems.append(f"{key}: a home without support moves")
    if any(c[i] < a[i] - 0.05 for i in range(len(rows))): problems.append(f"{key}: aid below main")
    if key.startswith("named"):
        for (name, *_), x, y, z, l in zip(H.named(), a, b, c, law): print(f"   {name}: main {money(x)}, 090f132e1b {money(y)}, new {money(z)}, by law {money(l)}")
    if key.startswith("limits"):
        for i, (name, h) in enumerate(H.limits()): print(f"   {name}: January fee", *(f"{k} {got[k][key][i][0][0]:.2f}" for k in got), "| aid", *(f"{k} {got[k][key][i][1][0]:.2f}" for k in got), "| by law", f"{float(H.month(h, 1, 'law')[1]):.2f}")
    if key.startswith("total"):
        for h, x, y, z, l in zip(rows, a, b, c, law): print("  ", about(h), "|", money(x), money(y), money(z), "by law", money(l))
    if key.startswith("steps"):
        for s in (200, 500, 1000):
            w = [(int(h["adults"][0]["wages"]), abs(y - l) - abs(x - l), abs(z - l) - abs(x - l)) for h, x, y, z, l in zip(rows, a, b, c, law) if h["kind"] == f"steps {s}"]
            bad = [q for q in w if q[1] > 0.05]; now = [q for q in w if q[2] > 0.05]
            print(f"   child support of ${s}: further than main at 090f132e1b in {len(bad)} of {len(w)} steps, {bad[0][0] if bad else '-'} to {bad[-1][0] if bad else '-'}, by up to {money(max([0] + [q[1] for q in bad]))}; now in {len(now)}")
one = [h for h in H.sets()["payers 2026"] + H.sets()["ordinary 2026"]][::40]
together = {k: (got[k]["payers 2026"] + got[k]["ordinary 2026"])[::40] for k in got}
for k in got:
    d = sum(max(abs(a - b) for x, y in zip(p, q) for a, b in zip(x, y)) > 0.005 for p, q in zip(got[k]["alone"], together[k]))
    e = sum(max(abs(a - b) for x, y in zip(p, q) for a, b in zip(x, y)) > 0.005 for p, q in zip(*got[k]["defaults"]))
    print(f"{k}: alone in the calculation, {d} of {len(one)} differ; every default entered, {e} of {len(got[k]['defaults'][0])} differ")
    if d or e: problems.append(f"{k}: alone {d}, defaults {e}")
print("\n##### together, without the homes that enter the family total")
for name, rows in total.items():
    r = [x for x in rows if not x[0].startswith("total")]; o = [x for x in r if x[0].startswith("ordinary")]
    print(f"{name}: {sum(x[5] for x in r)} homes, {sum(x[1] for x in r)} nearer, {sum(x[2] for x in r)} further, largest {money(max(x[3] for x in r))} and {money(max(x[4] for x in r))}; ordinary {sum(x[5] for x in o)}: {sum(x[1] for x in o)} nearer, {sum(x[2] for x in o)} further")
print("PROBLEMS:", len(problems), *problems, sep="\n  ")
sys.exit(1 if problems else 0)
