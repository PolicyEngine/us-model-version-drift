"""Counts from main to the new commit and from the earlier commit to the new one, against the hand rule."""
import collections
import cc_law as L


def total(v):
    return v if isinstance(v, str) else round(sum(v), 2)


def one(homes, a, b, law, name, rows=24):
    near, far, same, top = collections.Counter(), collections.Counter(), collections.Counter(), collections.defaultdict(float)
    show = []
    for h in homes:
        i = str(h["id"]); x, y, z = total(a[i]), total(b[i]), law[h["id"]]
        if isinstance(x, str) or isinstance(y, str):
            print("STOP", name, h["kind"], x, y); continue
        if abs(x - y) < 0.01:
            same[h["kind"]] += 1; continue
        d = abs(x - z) - abs(y - z)
        c = near if d > 0.01 else far if d < -0.01 else same
        c[h["kind"]] += 1; top[(c is near, h["kind"])] = max(top[(c is near, h["kind"])], abs(d)); show.append((d, h, x, y, z))
    print(f"##### {name}: nearer {sum(near.values())}, at most ${max([v for (n, _), v in top.items() if n], default=0):,.2f}; further {sum(far.values())}, at most ${max([v for (n, _), v in top.items() if not n], default=0):,.2f}; not moved {sum(same.values())}")
    for k in dict.fromkeys(h["kind"] for h in homes):
        if near[k] or far[k]:
            print(f"   {k}: nearer {near[k]} (${top[(True, k)]:,.2f}), further {far[k]} (${top[(False, k)]:,.2f}), not moved {same[k]}")
    for d, h, x, y, z in sorted(show, key=lambda r: r[0])[:rows]:
        if d < -0.01:
            print("   FURTHER", h["id"], h["kind"], h["year"], "enrolled" if h["enrolled"] else "new", len(h["people"]), "people", [{k: v for k, v in p.items() if k not in ("role", "charge", "hours")} for p in h["people"] if p["role"] == "adult"], h["unit"], "before", x, "now", y, "law", z)


def show(homes, runs):
    bad = 0
    fed = {h["id"]: L.year_amount(h, True) for h in homes}; listed = {h["id"]: L.year_amount(h, False) for h in homes}
    main, old, new = runs["main plain"], runs["old plain"], runs["new plain"]
    for law, words in ((fed, "law with the exact federal ceiling for enrolled families"), (listed, "law with Illinois's list for enrolled families")):
        one(homes, main, new, law, "main to the new commit, " + words)
        one(homes, old, new, law, "6f8d5da267 to the new commit, " + words, 8)
        for n, r in (("main", main), ("6f8d5da267", old), ("new", new)):
            off = [h for h in homes if isinstance(total(r[str(h["id"])]), str) or abs(total(r[str(h["id"])]) - law[h["id"]]) > 0.01]
            print("   not at the law on", n + ":", len(off), dict(collections.Counter(h["kind"] for h in off)))
    off = [h for h in homes if abs(total(new[str(h["id"])]) - listed[h["id"]]) > 0.01]
    small = [h for h in off if abs(total(new[str(h["id"])]) - listed[h["id"]]) < 0.05]; print("   within four cents of the list:", len(small), dict(collections.Counter(h["kind"] for h in small)))
    off = [h for h in off if h not in small]
    for h in off[:45]:
        i = str(h["id"]); m = [k + 1 for k in range(12) if abs(new[i][k] - float(L.month(h, h["year"], k + 1, False))) > 0.01]
        print("   NOT AT THE LIST", h["id"], h["kind"], h["year"], "enrolled" if h["enrolled"] else "new", len(h["people"]), "people", [{k: v for k, v in p.items() if k not in ("role", "charge", "hours")} for p in h["people"] if p["role"] == "adult"], h["unit"], "main", total(main[i]), "now", total(new[i]), "law", listed[h["id"]], "months", m)
    for t in ("main", "old", "new"):
        p, q = runs[f"{t} plain"], runs[f"{t} pairs"]
        d = [i for i in p if p[i] != q[i]]; print("another household before each home,", t + ":", len(d), "of", len(p), "differ", d[:10]); bad += len(d) if t == "new" else 0
    for mode in ("blanks", "single"):
        q = runs[f"new {mode}"]; d = [i for i in q if q[i] != new[i]]; print(mode + ", new:", len(d), "of", len(q), "differ", d[:10]); bad += len(d)
    for i in runs["new mixed"]:
        for k in runs["new mixed"][i]:
            a, b = runs["main mixed"][i][k], runs["new mixed"][i][k]
            print("mixed", i, k, "| main", total(a), "now", total(b), "alone now", total(new[i]), "alone main", total(main[i]), "law", listed[int(i)])
    return bad
