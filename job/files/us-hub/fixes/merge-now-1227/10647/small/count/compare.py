"""Count the homes nearer to the law and further from it. Prints counts, every home further and every change by another household."""
import collections, json


def show(H, runs, money):
    bad = 0
    tol = 0.06  # amounts are float32
    get = lambda t, mode, i: runs[t][mode].get(str(i), {})

    def verdict(i, a, b, mode_a, mode_b):
        """nearer/further/same from answers a to b against the law; dollars of credit or refund first, then the income"""
        h, cash, incomes = H[i], [0.0, 0.0], [0.0, 0.0]
        for v, right in h["law"].items():
            x, y = get(a, mode_a, i).get(v), get(b, mode_b, i).get(v)
            if x is None or y is None:
                continue
            # incomes: the row of the IRS table counts as an amount of its own
            target = cash if v in money else incomes
            for n, z in enumerate((x, y)):
                d = abs(z - right)
                target[n] += d if d > tol else 0
        for before, after in (cash, incomes):
            if abs(before - after) > tol:
                return ("nearer" if after < before else "further"), cash[0] - cash[1], incomes[0] - incomes[1]
        return "same", 0.0, 0.0

    ordinary = lambda h: not h["entries"] and h["kind"] not in ("bond interest from other states", "a child with benefits and interest")
    modes = [m for m in runs["new"] if m not in ("limits", "defaults", "years")]
    print(len(H), "homes,", sum(map(ordinary, H)), "of them ordinary")
    for a, b in (("main", "new"), ("old", "new"), ("main", "old")):
        for mode in modes:
            c, most, lines, pays = collections.Counter(), collections.Counter(), [], collections.Counter()
            for i, h in enumerate(H):
                what, cash, income = verdict(i, a, b, mode, mode)
                c[what] += 1
                c[("ordinary " if ordinary(h) else "entry ") + what] += 1
                if abs(cash) > tol:
                    pays[what] += 1
                    most[what] = max(most[what], round(abs(cash), 2))
                if what == "further":
                    lines.append((h["kind"], i, h["state"], h["year"], {v: [get(t, mode, i).get(v) for t in ("main", "old", "new")] + [round(r, 2)] for v, r in h["law"].items()}))
            print(f"COUNT {a} to {b}, {mode}: nearer {c['nearer']} ({pays['nearer']} in dollars, at most ${most['nearer']:,.2f}), further {c['further']} ({pays['further']} in dollars, at most ${most['further']:,.2f}), same {c['same']} | ordinary: nearer {c['ordinary nearer']}, further {c['ordinary further']}")
            if lines and b == "new":
                print("   further, by kind:", dict(collections.Counter(x[0] for x in lines)))
                for x in lines[:40]:
                    print("   ", *x)
    for t in runs:
        for mode in modes:
            hits = collections.Counter()
            for i, h in enumerate(H):
                if all(abs(get(t, mode, i).get(v, 1e9) - right) <= tol for v, right in h["law"].items() if v in get(t, mode, i)):
                    hits["met"] += 1
                else:
                    hits[h["state"], h["kind"]] += 1
            print(f"LAW met on {t}, {mode}: {hits.pop('met')} of {len(H)}; not met:", dict(hits) if t == "new" else sum(hits.values()))
    for t in runs:
        moved = collections.Counter()
        for mode in modes[1:] + (["defaults"] if t == "new" else []):
            for i, h in enumerate(H):
                alone, beside = get(t, "alone", i), get(t, mode, i)
                if any(abs(alone[v] - beside[v]) > tol for v in alone if v in beside):
                    moved[mode, h["state"], h["kind"]] += 1
                    if t == "new" and h["state"] != "WA":
                        bad += 1
        print(f"ANOTHER HOUSEHOLD changes on {t}: {sum(moved.values())} results", {" / ".join(k): n for k, n in moved.items()} if t != "main" else {" / ".join(k[:2]): 0 for k in moved})
    print("LIMITS (alone, beside a household that enters a filer amount)")
    for label in runs["new"]["limits"]:
        print("  ", label, "| main", runs["main"]["limits"][label][0], "| old", runs["old"]["limits"][label], "| new", runs["new"]["limits"][label])
    print("YEARS, Colorado's refund income [alone, after a home that enters a filer amount, after one that enters a total]; a home that main finishes and the new commit doesn't is marked")
    for label in runs["new"]["years"]:
        m, o, n = (runs[k]["years"][label] for k in ("main", "old", "new"))
        lost = any(isinstance(z, str) and not isinstance(x, str) for x, z in zip(m, n))
        print("  ", label, "| main", m, "| old", o, "| new", n, "<<< LOST" if lost else "", "<<< DIFFERS ALONE" if len(set(n)) > 1 else "")
        bad += lost or (len(set(n)) > 1 and not isinstance(n[0], str))
    print("results of the new commit outside Washington that another household or an entered default changes:", bad)
    return bad
