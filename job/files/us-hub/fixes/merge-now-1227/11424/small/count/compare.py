"""compare.py <out folder> <this folder>: main, the earlier commit and the new commit against the hand rule."""
import json, pathlib, sys
from collections import Counter, defaultdict
OUT = pathlib.Path(sys.argv[1]); sys.path.insert(0, sys.argv[2])
import homes as H  # noqa: E402
V = ("main", "earlier", "new"); R = {k: json.load(open(OUT / f"count-{k}.json")) for k in V}; bad = 0
def short(h):
    return f"{h['kind']}: " + ", ".join(f"{p['role']} {p['age']}" + "".join(f" {k} {p[k]}" for k in ("wages", "pension", "support", "full_time", "answer", "due") if p[k]) + (" outside the case" if not p["member"] else "") + (f" receipt {p['receipt']}" if p["receipt"] else "") for p in h["people"]) + (f", cash {h['cash']}" if h["cash"] else "") + (f", land {h['land']}" if h["land"] else "")
total = defaultdict(lambda: [[], []]); lines = 0
for name, rows in H.sets().items():
    due = [H.law(h) for h in rows]; get = lambda k, i, n=name: R[k][n][i][0]
    print(f"{name}: {len(rows)} homes; within 50 cents of the hand rule: " + ", ".join(f"{k} {sum(abs(get(k, i) - due[i]) < .5 for i in range(len(rows)))}" for k in V))
    for a, b in (("main", "new"), ("earlier", "new"), ("main", "earlier")):
        near, far, kinds = [], [], defaultdict(Counter)
        for i, h in enumerate(rows):
            x, z = get(a, i), get(b, i)
            if abs(x - z) < .5: continue
            gain = abs(x - due[i]) - abs(z - due[i]); word = "nearer" if gain > .5 else "further" if gain < -.5 else "as far"
            kinds[h["kind"]][word] += 1
            if gain > .5: near.append(gain)
            if gain < -.5:
                far.append(-gain)
                if b == "new" and lines < 200: lines += 1; print(f"   FURTHER {a} to {b}, #{i}: {x} -> {z}, law {due[i]} | {short(h)}")
        total[a, b][0] += near; total[a, b][1] += far
        print(f"   {a} to {b}: {len(near)} nearer (largest {max(near, default=0):,.2f}, sum {sum(near):,.0f}), {len(far)} further (largest {max(far, default=0):,.2f}, sum {sum(far):,.0f}); by kind {({k: dict(v) for k, v in kinds.items()})}")
    off = Counter(h["kind"] for i, h in enumerate(rows) if abs(get("new", i) - due[i]) >= .5); print("   new commit off the hand rule, by kind:", dict(off)); seen = Counter()
    for i, h in enumerate(rows):
        if abs(get("new", i) - due[i]) >= .5 and seen[h["kind"]] < 2 and lines < 200: seen[h["kind"]] += 1; lines += 1; print(f"      #{i}: main {get('main', i)} earlier {get('earlier', i)} new {get('new', i)} law {due[i]} | {short(h)}")
for (a, b), (n, f) in total.items(): print(f"TOTAL, {a} to {b}: {len(n)} nearer (largest {max(n, default=0):,.2f}, sum {sum(n):,.0f}), {len(f)} further (largest {max(f, default=0):,.2f}, sum {sum(f):,.0f})")
print("\nThe same home behind a second household, with default entries, and alone")
for k in V:
    for name in [n for n in R[k] if "|" not in n]:
        for other in (" | behind", " | defaults", " | alone"):
            if name + other not in R[k]: continue
            moved = [i for i in range(len(R[k][name])) if any(abs(x - z) > .01 for x, z in zip(R[k][name][i], R[k][name + other][i]))]
            print(f"   {k}, {name}{other}: {len(moved)} of {len(R[k][name])} change", [(i, R[k][name][i], R[k][name + other][i]) for i in moved[:3]]); bad += bool(moved) and k == "new"
    moved = [i for i, x in enumerate(R[k]["first 60 | alone"]) if any(abs(p - q) > .01 for p, q in zip(x, R[k]["ordinary 2026"][i]))]
    print(f"   {k}, first 60 of 2026 alone: {len(moved)} change"); bad += bool(moved) and k == "new"
print("\nNAMED homes, 2026: main, 0c2c85fb39, new, by law")
for i, (what, h, main, before) in enumerate(H.named()):
    got = [R[k]["named"][i][0] for k in V]; law = H.law(h)
    print(f"{what}: {got} {law}" + ("" if main is None or (abs(got[0] - main) < .5 and abs(got[1] - before) < .5) else f"  EXPECTED main {main}, earlier {before}") + ("" if abs(got[2] - law) < .5 else "  NEW IS NOT THE LAW"))
print("\nThe same entries, other facts: main, 0c2c85fb39, new | by the first facts | by the others")
for i, (what, h, other) in enumerate(H.pairs()): print(f"{what}: {[R[k]['pairs'][i][0] for k in V]} | {H.law(h)} | {other}")
print("problems", bad); sys.exit(1 if bad else 0)
