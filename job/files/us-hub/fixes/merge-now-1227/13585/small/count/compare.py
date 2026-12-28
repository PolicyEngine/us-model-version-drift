"""compare.py <out folder> <this folder>: main, the earlier commit and the new commit against the hand rule."""
import json, pathlib, sys
OUT = pathlib.Path(sys.argv[1]); sys.path.insert(0, sys.argv[2])
import homes as H  # noqa: E402
R = {k: json.load(open(OUT / f"count-{k}.json")) for k in ("main", "earlier", "new")}
bad = 0


def judge(name, a, b, rows, show):
    """From version a to version b, against the law."""
    near, far, open_ = [], [], []
    for i, h in enumerate(rows):
        x, z = R[a][name][i], R[b][name][i]
        if abs(x - z) < .5: continue
        due = H.law(h)
        if due is None: open_.append(z - x); continue
        gain = abs(x - due) - abs(z - due)
        (near if gain > .5 else far if gain < -.5 else open_).append(abs(gain))
        if gain < -.5 and show: print(f"   FURTHER {name} #{i} main {R['main'][name][i]} earlier {R['earlier'][name][i]} new {z} law {due} {({k: v for k, v in h.items() if k != 'months'})} {sorted((h.get('months') or {}).items())[:14]}")
    return near, far, open_


total = {}
for name, rows in H.sets().items():
    right = {k: sum(H.law(h) is not None and abs(R[k][name][i] - H.law(h)) < 1 for i, h in enumerate(rows)) for k in R}
    line = [f"{name}: {len(rows)} homes, {sum(H.law(h) is not None for h in rows)} with a lawful amount, exactly right main {right['main']}, earlier {right['earlier']}, new {right['new']}"]
    for a, b in (("main", "new"), ("earlier", "new"), ("main", "earlier")):
        n, f, o = judge(name, a, b, rows, b == "new" and a == "main")
        line.append(f"{a} to {b}: {len(n)} nearer (largest {max(n, default=0):,.0f}, sum {sum(n):,.0f}), {len(f)} further (largest {max(f, default=0):,.0f}), {len(o)} open")
        t = total.setdefault((a, b), [0, 0, 0, 0, 0, 0]); t[0] += len(n); t[1] += len(f); t[2] += len(o); t[3] = max(t[3], max(n, default=0)); t[4] = max(t[4], max(f, default=0)); t[5] += sum(n) - sum(f)
    print(" | ".join(line))
    for k in R:
        moved = [i for i in range(len(rows)) if abs(R[k][name][i] - R[k][name + " | behind"][i]) > .01]
        if moved: print(f"   {k}: {len(moved)} homes change behind a second household, e.g. #{moved[0]} {R[k][name][moved[0]]} {R[k][name + ' | behind'][moved[0]]}"); bad += k == "new"
        if name + " | defaults" in R[k]:
            moved = [i for i in range(len(rows)) if abs(R[k][name][i] - R[k][name + " | defaults"][i]) > .01]
            if moved: print(f"   {k}: {len(moved)} homes change with the defaults entered, e.g. #{moved[0]}"); bad += k == "new"
    none = [i for i, h in enumerate(rows) if h["date"] is None and abs(R["main"][name][i] - R["new"][name][i]) > .01]
    if none: print("   WITHOUT A DATE BUT MOVED", len(none)); bad += 1
    wrong = [i for i, h in enumerate(rows) if H.law(h) is not None and abs(R["new"][name][i] - H.law(h)) >= 1]
    for i in wrong[:4]: print(f"   not right yet #{i}: main {R['main'][name][i]} new {R['new'][name][i]} law {H.law(rows[i])} {({k: v for k, v in rows[i].items() if k != 'months'})} {[(f'{t // 12}-{t % 12 + 1}', v) for t, v in sorted((rows[i].get('months') or {}).items())][:14]}")
print()
for (a, b), t in total.items(): print(f"TOTAL {a} to {b}: {t[0]} nearer (largest {t[3]:,.0f}), {t[1]} further (largest {t[4]:,.0f}), {t[2]} open, net {t[5]:,.0f}")
print(); print("NAMED homes: main, earlier, new, by law")
for i, (what, h, main, before, due) in enumerate(H.named()):
    got = [R[k]["named"][i] for k in ("main", "earlier", "new")]
    same = all(abs(R["new"][n][i] - got[2]) < .01 for n in ("named | behind", "named | alone"))
    print(f"{what}: {got} {due}" + ("" if abs(got[0] - main) < .5 and abs(got[1] - before) < .5 else f"  expected main {main}, earlier {before}") + ("" if abs(H.law(h) - due) < .5 else f"  THE HAND RULE SAYS {H.law(h)}") + ("" if same else "  OTHER RESULT ALONE OR BEHIND A HOUSEHOLD"))
    bad += not same
print("problems", bad); sys.exit(1 if bad else 0)
