"""compare.py <out folder> <this folder>: main, the earlier commit and the new commit against the hand rule."""
import json, pathlib, sys
from collections import Counter
OUT = pathlib.Path(sys.argv[1]); sys.path.insert(0, sys.argv[2])
import homes as H  # noqa: E402
V = ("main", "earlier", "new"); R = {k: json.load(open(OUT / f"count-{k}.json")) for k in V}
P = ("tanf", "snap", "wic", "place", "meals", "energy"); LINKED = P[1:]; bad = 0
value = lambda y, what, age: R["main"]["values"][f"{y} {2 if age < 3 else 4}"][what]
print("values of a place and of a WIC package:", {k: (v["place"], v["wic"]) for k, v in R["main"]["values"].items()})
assert all(R[k]["values"] == R["main"]["values"] for k in V), "the values differ"
off = lambda x, due: sum(abs(x[p] - due[p]) for p in P)
short = lambda h: {k: v for k, v in h.items() if v not in (None, 0, True) and k != "year"}
total = {}; shown = Counter()
for name, rows in H.sets().items():
    if "other states" in name:
        for a in ("main", "earlier"):
            moved = [i for i in range(len(rows)) if R[a][name][i] != R["new"][name][i]]
            print(f"{name}: {len(rows)} homes ({dict(Counter(h['state'] for h in rows))}); {a} to new: {len(moved)} move", [(rows[i]["state"], R[a][name][i], R["new"][name][i]) for i in moved[:3]]); bad += bool(moved)
        nh = [i for i, h in enumerate(rows) if h["state"] == "NH" and h["kind"].startswith("New")]
        print(f"   New Hampshire's own small grants: {len(nh)} homes, {sum(R['new'][name][i]['tanf'] == 0 for i in nh)} without cash")
    else:
        due = [H.law(h, value) for h in rows]
        print(f"{name}: {len(rows)} homes, within $30 of the hand rule in every program: " + ", ".join(f"{k} {sum(all(abs(R[k][name][i][p] - due[i][p]) <= 30 for p in P) for i in range(len(rows)))}" for k in V) + f" | withheld by law: {sum(H.grant(h) == (0, True) for h in rows)}")
        for a, b in (("main", "new"), ("earlier", "new"), ("main", "earlier")):
            near, far = [], []
            for i, h in enumerate(rows):
                x, z = R[a][name][i], R[b][name][i]
                if all(abs(x[p] - z[p]) < .5 for p in P): continue
                gain = off(x, due[i]) - off(z, due[i])
                (near if gain > .5 else far if gain < -.5 else []).append(abs(gain))
                worse = [p for p in P if abs(z[p] - due[i][p]) > abs(x[p] - due[i][p]) + 1]
                if b == "new" and worse and shown[a, name] < 40:
                    shown[a, name] += 1; print(f"   {'FURTHER' if gain < -.5 else 'one program further, nearer in sum'} {a} to new, #{i}: " + "; ".join(f"{p} {x[p]} -> {z[p]} law {due[i][p]}" for p in P if x[p] != z[p] or p in worse) + f" {short(h)}")
            t = total.setdefault((a, b), [[], []]); t[0] += near; t[1] += far
            print(f"   {a} to {b}: {len(near)} nearer (largest {max(near, default=0):,.2f}, sum {sum(near):,.0f}), {len(far)} further (largest {max(far, default=0):,.2f}, sum {sum(far):,.0f})")
        wrong = Counter(p for i in range(len(rows)) for p in P if abs(R["new"][name][i][p] - due[i][p]) > 30); print("   new commit more than $30 off the hand rule, by program:", dict(wrong))
        seen = Counter()
        for i, h in enumerate(rows):
            for p in P:
                if abs(R["new"][name][i][p] - due[i][p]) > 30 and seen[p] < 2: seen[p] += 1; print(f"      {p} #{i}: main {R['main'][name][i][p]} new {R['new'][name][i][p]} hand {due[i][p]} cash {R['new'][name][i]['tanf']} {h['kind']} {short(h)}")
    for k in V:
        for other in (" | behind", " | defaults"):
            if name + other not in R[k]: continue
            moved = [i for i in range(len(rows)) if any(abs(R[k][name][i][p] - R[k][name + other][i][p]) > .01 for p in P)]
            if moved: print(f"   {k}: {len(moved)} homes change{other}, e.g. #{moved[0]} {R[k][name][moved[0]]} {R[k][name + other][moved[0]]}"); bad += k == "new"
print()
for (a, b), (n, f) in total.items(): print(f"TOTAL Arizona, {a} to {b}: {len(n)} nearer (largest {max(n, default=0):,.2f}, sum {sum(n):,.0f}), {len(f)} further (largest {max(f, default=0):,.2f}, sum {sum(f):,.0f})")
print(); print("NAMED homes, 2026: main, earlier, new, by law")
for i, (what, h, which, main, before) in enumerate(H.named()):
    names = P if which == "all" else LINKED if which == "linked" else (which,); due = H.law(h, value)
    got = [round(sum(R[k]["named"][i][p] for p in names), 2) for k in V]; lawful = round(sum(due[p] for p in names), 2)
    same = all(abs(R["new"][n][i][p] - R["new"]["named"][i][p]) < .01 for n in ("named | behind", "named | alone") for p in P)
    print(f"{what}: {got} {lawful}" + ("" if main is None or (abs(got[0] - main) < .5 and abs(got[1] - before) < .5) else f"  EXPECTED main {main}, earlier {before}") + ("" if abs(got[2] - lawful) < 1 else "  NEW IS NOT THE LAW ") + ("" if same else "  OTHER RESULT ALONE OR BEHIND A HOUSEHOLD") + f"  | new {({p: R['new']['named'][i][p] for p in P if R['new']['named'][i][p]})}")
    bad += not same
print("problems", bad); sys.exit(1 if bad else 0)
