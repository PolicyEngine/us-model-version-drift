"""Main, the earlier commit, the new commit and the law for each home; prints the counts, everybody who ends further, and the homes with a name."""
import collections

NEAR = 0.5
text = lambda v: v if isinstance(v, str) else f"{v[0] if isinstance(v, list) else v:,.2f}".removesuffix(".00")  # noqa: E731
size = lambda v: "" if isinstance(v, str) or len(v) < 3 else f" (size {v[1]}" + (")" if v[1] == v[2] else f", {v[2]} in December)")  # noqa: E731


def words(h):
    return "; ".join(" ".join([name, str(p["age"]), *[f"{k}={v}" for k, v in p.items() if k != "age"]]) for name, p in h["people"].items())


def table(title, homes, a, b):
    """How the step from a to b moves the homes, against the law."""
    c, big, rows = collections.Counter(), {"nearer": 0, "further": 0}, []
    for h in homes:
        x, y, right = a[str(h["id"])], b[str(h["id"])], h["law"]
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before" if isinstance(x, str) else "stops now"] += 1
            continue
        x, y = x[0], y[0]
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
            rows.append((gain, h, x, y, right))
    print(f"{title}: " + ", ".join(f"{k} {v:,.0f}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong = []
    main, old, new = (runs[f"{t} plain"] for t in ("main", "old", "new"))
    drawn = [h for h in homes if h["kind"] == "random"]
    print("##### homes with a name: main | earlier | new | by law", flush=True)
    for h in homes:
        if h["kind"] != "random":
            i = str(h["id"])
            print(f"{h['note']} | {text(main[i])} | {text(old[i])}{size(old[i])} | {text(new[i])}{size(new[i])} | {h['law']:,}")
    print("##### random homes against the earlier commit", flush=True)
    for title, group in (("without an entry of the flag", [h for h in drawn if not h["flags"]]), ("with an entry of the flag", [h for h in drawn if h["flags"]])):
        amount = [h for h in group if old[str(h["id"])][0] != new[str(h["id"])][0]]
        sizes = [h for h in group if old[str(h["id"])][1:] != new[str(h["id"])][1:]]
        print(f"{title}: {len(group)} homes, {len(amount)} with another grant, {len(sizes)} with another size")
        if "without" in title and (amount or sizes):
            wrong.append("a home without an entry of the flag moved")
        for note, n in collections.Counter(h["note"] for h in amount).most_common():
            print("   ", n, note)
    lists = {}
    for title, a, b in (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new)):
        print(f"##### random homes, {title}", flush=True)
        lists[title] = table("all", drawn, a, b)
        for year in (2025, 2026):
            table(str(year), [h for h in drawn if h["year"] == year], a, b)
        for note in sorted({h["note"] for h in drawn}):
            table("  " + note, [h for h in drawn if h["note"] == note], a, b)
    for title, rows in lists.items():
        print(f"##### random homes that end further or as far, {title}: {len(rows)}", flush=True)
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:60]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {right:,} | {h['year']} | {h['note']} | {words(h)}")
    print("##### does another household, a filled default or a run alone change a result?", flush=True)
    for name in sorted(runs):
        tree, mode = name.split()
        if mode == "plain":
            continue
        a, b = runs[f"{tree} plain"], runs[name]
        both = [h for h in homes if str(h["id"]) in b]
        grant = [h for h in both if a[str(h["id"])][0] != b[str(h["id"])][0]]
        sizes = [h for h in both if a[str(h["id"])][1:] != b[str(h["id"])][1:]]
        print(f"{name}: {len(both)} homes, {len(grant)} with another grant, {len(sizes)} with another size")
        for note, n in collections.Counter(h["note"] for h in grant).most_common(12):
            h = next(h for h in grant if h["note"] == note)
            print("   grant", n, note, "| for example", text(a[str(h["id"])]), "->", text(b[str(h["id"])]))
        for note, n in collections.Counter(h["note"] for h in sizes).most_common(12):
            print("   size", n, note)
        if tree == "new" and mode in ("pairs", "single") and (grant or sizes) or tree == "new" and mode == "flag" and sizes:
            wrong.append(name)
    a, b = runs["main flag"], runs["new flag"]
    stopped = [h["note"] for h in homes if isinstance(a[str(h["id"])], str) or isinstance(b[str(h["id"])], str)]
    if stopped:
        return [*wrong, f"stops: {stopped[:10]}"]
    less = [h for h in homes if b[str(h["id"])][0] < a[str(h["id"])][0] - NEAR and b[str(h["id"])][0] < h["law"] - NEAR]
    print(f"beside a household that enters the flag: {len(less)} homes get less than on main and less than the law gives")
    for h in less[:20]:
        print("   ", text(a[str(h["id"])]), text(b[str(h["id"])]), h["law"], h["note"])
    return wrong
