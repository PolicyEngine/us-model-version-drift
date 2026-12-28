"""Main, the earlier commit, the new commit and the law for each home; prints the counts, everybody who ends further, and the homes with a name."""
import collections

NEAR = 0.5


def text(v):
    return v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def words(h):
    show = []
    for name, p in h["people"].items():
        rest = " ".join(f"{k}={v}" for k, v in p.items() if k != "age")
        show.append(f"{name} {p['age']} {rest}".strip())
    return "; ".join(show) + (f" | equity {h['equity']:,} {h['property_kind']}" if h["equity"] else "") + (f" | {h['spm']}" if h["spm"] else "")


def table(title, homes, a, b, law="law"):
    """How the step from a to b moves the homes, against the law."""
    c = collections.Counter()
    big = {"nearer": 0, "further": 0}
    rows = []
    for h in homes:
        i = str(h["id"])
        x, y, right = a[i], b[i], h[law]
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
            rows.append((gain, h, x, y, right))
    print(f"{title}: " + ", ".join(f"{k} {v:,.0f}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong = False
    main, old, new = runs["main plain"], runs["old plain"], runs["new plain"]
    drawn = [h for h in homes if h["kind"] == "random"]
    steps = (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new))
    print("##### homes with a name: main / earlier / new / by law / by the manual's sixth month", flush=True)
    for h in homes:
        if h["kind"] != "random":
            i = str(h["id"])
            print(f"{h['id']} | {h['kind']} | {text(main[i])} | {text(old[i])} | {text(new[i])} | {text(h['law'])} | {text(h['manual'])}" + (" | the entries can't tell" if h["unsure"] else ""))
    lists = {}
    for title, a, b in steps:
        print(f"##### random homes, {title}", flush=True)
        lists[title] = table("all", drawn, a, b)
        table("all, by the manual's sixth month", drawn, a, b, "manual")
        table("without the homes whose entries can't tell", [h for h in drawn if not h["unsure"]], a, b)
        for year in (2025, 2026):
            table(str(year), [h for h in drawn if h["year"] == year], a, b)
        for note in sorted({h["note"] for h in drawn}):
            table("  " + note, [h for h in drawn if h["note"] == note], a, b)
    for title, rows in lists.items():
        print(f"##### random homes that end further or as far, {title}: {len(rows)}", flush=True)
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:60]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['note']} | {words(h)}")
    print("##### does another household change a result?", flush=True)
    for tree in ("main", "old", "new"):
        a, b = runs[f"{tree} plain"], runs[f"{tree} pairs"]
        moved = [h for h in homes if a[str(h["id"])] != b[str(h["id"])]]
        print(f"{tree}, a second household before each: {len(homes)} homes, {len(moved)} differ")
        for h in moved[:25]:
            print("   ", text(a[str(h["id"])]), text(b[str(h["id"])]), h["kind"], h["note"])
        wrong |= tree == "new" and any(h["kind"] == "random" for h in moved)
    for name in ("defaults", "single"):
        other = runs[f"new {name}"]
        moved = [h for h in homes if str(h["id"]) in other and other[str(h["id"])] != new[str(h["id"])]]
        print(f"new, {name}: {len(other)} homes, {len(moved)} differ from the common run")
        for h in moved[:25]:
            print("   ", text(new[str(h["id"])]), text(other[str(h["id"])]), h["kind"], h["note"])
        wrong |= any(h["kind"] == "random" for h in moved)
    single, duo, pairs = runs["new single"], runs["new duo"], collections.Counter()
    for h in homes:
        for other, value in duo.get(str(h["id"]), {}).items():
            pairs[other] += 1
            if value != single[str(h["id"])]:
                pairs[other + ": differ"] += 1
                print("    alone", text(single[str(h["id"])]), "| after", other, text(value), "|", h["kind"], h["note"])
    print("new, alone and after one other household:", dict(pairs))
    return wrong
