"""Main, the earlier commit and the new commit against the hand rule: compare.py <folder with main.json, earlier.json, new.json> <this folder>."""
import json, sys

sys.path.insert(0, sys.argv[2])
import homes as H  # noqa: E402

got = {k: json.load(open(f"{sys.argv[1]}/{k}.json")) for k in ("main", "earlier", "new")}
MODE = {"main": "main", "earlier": "new", "new": "new"}
problems, money = [], lambda x: f"${x:,.2f}"
def about(h):
    p = "; ".join(f"{q['age']}: " + "+".join(f"{float(a):.2f}" for a in q["accounts"]) + (f" SS {float(q['ss']):.0f}/month" if q["ss"] else "") + (f" wages {float(q['wages']):.0f}" if q["wages"] else "") for q in h["people"])
    if h["place"] == "CO": return f"{h['year']} CO {h['kind']} [{p}]" + (f" decree{'' if h['entered'] else ' not entered'}" if h["decree"] else "") + (" apart" if h["home"] == "apart" else "")
    return f"{h['year']} OC [{p}] cars " + (", ".join(f"{float(v):.2f}" + (f" loan {float(l):.2f}" if l else "") for v, l in h["cars"]) or "none") + ("" if h["debt_entered"] or not any(l for _, l in h["cars"]) else " loan not entered") + (f" equity {float(h['equity']):.2f}" if h["equity"] is not None else "") + (f" exempt {float(h['exempt']):.2f}" if h["exempt"] is not None else "") + (" for 2025 only" if h["early"] else "")
def count(a, b, law):
    near = sorted(((abs(x - l) - abs(y - l), i) for i, (x, y, l) in enumerate(zip(a, b, law)) if abs(x - l) - abs(y - l) > .05), reverse=True)
    far = sorted(((abs(y - l) - abs(x - l), i) for i, (x, y, l) in enumerate(zip(a, b, law)) if abs(y - l) - abs(x - l) > .05), reverse=True)
    t = lambda q: f" ({money(sum(d for d, _ in q))} a year, largest {money(q[0][0])})" if q else ""
    return f"{len(near)} nearer{t(near)}, {len(far)} further{t(far)}", near, far
PAIRS = (("main to the new commit", "main", "new"), ("main to c1d4a20c8f", "main", "earlier"), ("c1d4a20c8f to the new commit", "earlier", "new"))
total = {}
for key, rows in H.sets().items():
    law = [H.hand(h, "law") for h in rows]; print(f"\n##### {key}: {len(rows)} homes, {sum(l > 0 for l in law)} paid by law")
    for label in got:
        off = [i for i, h in enumerate(rows) if abs(H.hand(h, MODE[label]) - got[label][key][i]) > .05]
        for i in off[:5]: print("   hand and model differ", label, about(rows[i]), "| hand", money(H.hand(rows[i], MODE[label])), "model", money(got[label][key][i]))
        other = [i for i in range(len(rows)) if abs(got[label][key][i] - got[label][key + " | second household first"][i]) > .005]
        if other: print("   changes with a second household", label, about(rows[other[0]]), got[label][key][other[0]], got[label][key + " | second household first"][other[0]])
        print(f"   {label}: equals its hand rule in {len(rows) - len(off)} of {len(rows)}; a second household first changes {len(other)}")
        if off and not (label == "earlier" and "2025 only" in key or key == "named" and label == "earlier"): problems.append(f"{key} {label}: {len(off)} differ from the hand rule")
        if other: problems.append(f"{key} {label}: {len(other)} change with a second household")
    for name, x, y in PAIRS:
        text, near, far = count(got[x][key], got[y][key], law); print("  ", name + ":", text)
        for d, i in far[:6]: print("      further", money(d), about(rows[i]), "|", *(money(got[k][key][i]) for k in got), "by law", money(law[i]))
        if name.startswith("c1d4"):
            for d, i in near[:6]: print("      nearer", money(d), about(rows[i]), "|", *(money(got[k][key][i]) for k in got), "by law", money(law[i]))
        total.setdefault(name, {})[key] = (len(rows), near, far)
    print(f"   still off at the new commit: {sum(abs(a - l) > .05 for a, l in zip(got['new'][key], law))}")
    if key in ("named", "limits"):
        for (name, h), l, *v in zip(H.named() if key == "named" else H.limits(), law, *(got[k][key] for k in got)): print("  ", name + ":", *(f"{x:,.2f}" for x in v), "by law", f"{l:,.2f}")
print("\n##### sums of two balances at a limit, 60 splits each: wrong at main, c1d4a20c8f, new")
rows = H.splits()
for state, year, limit, name in H.SPLITS:
    for d in (-1, 0, 1):
        w = [i for i, r in enumerate(rows) if r[0] == state and r[2] == name and r[3] == d]; wrong = [sum(got[k]["splits"][i] != [d <= 0] * 2 for i in w) for k in got]
        print("  ", name, state, year, f"${limit:,}", {-1: "a cent below", 0: "at the limit", 1: "a cent above"}[d], *wrong)
        if wrong[2]: problems.append(f"{name} {d}: {wrong[2]} wrong")
e = {k: got[k]["elsewhere"] for k in got}; rows = H.elsewhere()
for a, b in (("main", "new"), ("earlier", "new")):
    moved = [i for i in range(len(rows)) if abs(e[a][i] - e[b][i]) > .05]; print(f"\nnet income of {len(rows)} homes in 16 states, {a} to new: {len(moved)} move", *(f"\n   {rows[i]} {e[a][i]} {e[b][i]}" for i in moved[:8]))
    if moved: problems.append(f"elsewhere {a}: {len(moved)} move")
for k in got:
    n = [i for i in range(len(rows)) if abs(e[k][i] - got[k]["elsewhere | second household first"][i]) > .05]; print(f"{k}: a second household first changes {len(n)} of {len(rows)}", *(f"\n   {rows[i]} {e[k][i]} {got[k]['elsewhere | second household first'][i]}" for i in n[:4]))
S = H.sets(); some = [f"{key}|{i}" for key in ("ordinary Colorado 2026", "ordinary Orange County 2026", "rare") for i in range(len(S[key]))][::18]
for k in got:
    d = [q for q, x in zip(some, got[k]["alone"]) if abs(x - got[k][q.split("|")[0]][int(q.split("|")[1])]) > .005]; f = sum(abs(x - y) > .005 for x, y in zip(*got[k]["defaults"]))
    print(f"{k}: alone in the calculation, {len(d)} of {len(some)} differ; every default entered, {f} of {len(got[k]['defaults'][0])} differ")
    if d or f: problems.append(f"{k}: alone {len(d)}, defaults {f}")
print("\n##### together: the ordinary, rare and early homes that were drawn")
for name, r in total.items():
    for label, keys in (("ordinary", [k for k in r if k.startswith("ordinary")]), ("ordinary Colorado", [k for k in r if k.startswith("ordinary Colorado")]), ("ordinary Orange County", [k for k in r if k.startswith("ordinary Orange")]), ("all drawn", [k for k in r if k not in ("limits", "named")])):
        near, far = [d for k in keys for d, _ in r[k][1]], [d for k in keys for d, _ in r[k][2]]
        print(f"{name}, {label}: {sum(r[k][0] for k in keys)} homes, {len(near)} nearer ({money(sum(near))}, largest {money(max(near, default=0))}), {len(far)} further ({money(sum(far))}, largest {money(max(far, default=0))})")
print("PROBLEMS:", len(problems), *problems, sep="\n  ")
sys.exit(1 if problems else 0)
