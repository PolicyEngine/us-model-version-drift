"""Main, the earlier commit, the new commit and the law for each home; prints the counts, the homes that end further (at most 200 rows) and the homes with a name."""

import collections

NEAR = 0.5


def text(v):
    return v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def words(h):
    show = []
    for name, p in h["people"].items():
        rest = [f"${p['wage']:,}"] * bool(p["wage"]) + ["study"] * p["study"] + [f"{p['days']} days"] * bool(p["days"]) + [f"ids {p['ids']}"] * bool(p["ids"]) + [f"count {p['count']}"] * (p["count"] is not None) + [f"of {'+'.join(p['parents'])}"] * bool(p["parents"])
        show.append(f"{name} {p['age']} {p['role'][0]}{p['unit']} {' '.join(rest)}")
    return "; ".join(show)


def table(title, homes, a, b):
    """How the step from a to b moves the homes, against the law."""
    c, big, rows = collections.Counter(), {"nearer": 0, "further": 0}, []
    for h in homes:
        x, y, right = a[str(h["id"])], b[str(h["id"])], h["law"]
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before" if isinstance(x, str) else "stops now"] += 1
            continue
        c["right before"] += abs(x - right) <= NEAR
        c["right after"] += abs(y - right) <= NEAR
        if abs(x - y) <= NEAR:
            continue
        gain = abs(x - right) - abs(y - right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c["move"] += 1
        c[side] += 1
        if side in big:
            c[side + " dollars"] += abs(gain)
            big[side] = max(big[side], abs(gain))
        if side != "nearer":
            rows.append((gain, h, x, y))
    print(f"{title}: " + ", ".join(f"{k} {v:,.0f}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong = False
    main, old, new = runs["main plain"], runs["old plain"], runs["new plain"]
    sets = {"random homes": [h for h in homes if ":" not in h["kind"]], "repaired kinds and neighbors": [h for h in homes if h["kind"].startswith("repaired")]}
    print("##### homes with a name: main / earlier / new / by law", flush=True)
    for h in homes:
        if h["kind"].startswith("named"):
            i = str(h["id"])
            print(f"{h['id']} {h['year']} | {h['kind'][7:]} | {text(main[i])} | {text(old[i])} | {text(new[i])} | {text(h['law'])}" + (" | the entries can't tell" if h["unsure"] else ""))
    left = 200
    for called, drawn in sets.items():
        for title, a, b in (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new)):
            print(f"##### {called}, {title}", flush=True)
            rows = table("all kinds", drawn, a, b)
            for year in (2025, 2026):
                table(f"  {year}", [h for h in drawn if h["year"] == year], a, b)
            for kind in dict.fromkeys(h["kind"] for h in drawn):
                table("  " + kind, [h for h in drawn if h["kind"] == kind], a, b)
            for gain, h, x, y in sorted(rows, key=lambda r: r[0])[: min(left, 33)] if title != "main to earlier" else []:
                left -= 1
                print(f"  ROW {h['id']} {h['year']} {h['kind']} | {gain:,.2f} | {text(x)} | {text(y)} | {text(h['law'])} | {words(h)}")
        print(f"##### {called} that stay wrong at the new commit, by kind", flush=True)
        stay = collections.Counter((h["kind"], text(new[str(h["id"])]) == "0", any(p["ids"] for p in h["people"].values())) for h in drawn if isinstance(new[str(h["id"])], str) or abs(new[str(h["id"])] - h["law"]) > NEAR)
        for (kind, zero, ids), n in stay.most_common():
            print(f"  {n} {kind}, {'gets nothing' if zero else 'gets another amount'}, {'with' if ids else 'without'} parent IDs")
    print("##### does another household, a filled default or a run alone change a result?", flush=True)
    for name, base in (("main pairs", main), ("old pairs", old), ("new pairs", new), ("new defaults", new), ("new single", new)):
        differ = [i for i, v in runs[name].items() if (v != base[i] if isinstance(v, str) or isinstance(base[i], str) else abs(v - base[i]) > NEAR)]
        print(f"{name}: {len(runs[name])} homes, {len(differ)} differ", *[f"{i}: {base[i]} to {runs[name][i]}" for i in differ[:12]], flush=True)
        wrong |= bool(differ) and name.startswith("new")
    stops = sum(isinstance(v, str) for r in runs.values() for v in r.values())
    print("stops:", stops, *{v for r in runs.values() for v in r.values() if isinstance(v, str)})
    return wrong or stops > 0
