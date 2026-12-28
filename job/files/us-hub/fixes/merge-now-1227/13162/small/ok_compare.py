"""Main, the earlier commit, the new commit and the law for each home: the counts, everybody who ends further, and the homes with a name."""
import collections

NEAR = 1.0  # a year: less is rounding
text = lambda v: v if isinstance(v, str) else " + ".join(f"{x:,.2f}".removesuffix(".00") for x in v)  # noqa: E731
off = lambda v, right: abs(v[0] - right[0]) + abs(v[1] - right[1])  # noqa: E731


def words(h):
    show = []
    for name, p in h["people"].items():
        rest = " ".join(f"{k}={v}" for k, v in p.items() if k not in ("age", "person_id", "parent_1_id", "parent_2_id", "meets_ssi_disability_criteria"))
        show.append(f"{name} {p['age']} {rest}".strip())
    return ("; ".join(show) + (f"; tanf {h['tanf']}" if h["tanf"] is not None else ""))[:330]


def table(title, homes, a, b):
    """How the step from a to b moves the homes, against the law."""
    c, big, rows = collections.Counter(), {"nearer": 0, "further": 0}, []
    for h in homes:
        i = str(h["id"])
        x, y, right = a[i], b[i], h["law"]
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before" if isinstance(x, str) else "stops now"] += 1
            continue
        c["right before"] += off(x, right) < NEAR
        c["right after"] += off(y, right) < NEAR
        if off(x, y) < NEAR:
            c["move by cents"] += x != y
            continue
        gain = off(x, right) - off(y, right)
        side = "nearer" if gain >= NEAR else "further" if gain <= -NEAR else "as far"
        c["move"] += 1
        c[side] += 1
        if side in big:
            c[side + " dollars"] += abs(gain)
            big[side] = max(big[side], abs(gain))
        if side != "nearer":
            rows.append((gain, h, x, y, right))
    print(f"{title}: " + ", ".join(f"{k} {v:,.2f}".removesuffix(".00") for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong = False
    main, old, new = runs["main plain"], runs["old plain"], runs["new plain"]
    drawn, entered = [h for h in homes if h["kind"] == "random"], [h for h in homes if h["kind"] == "rare"]
    print("##### homes with a name, SSI + supplement a year: main | earlier | new | by law", flush=True)
    for h in homes:
        if h["kind"] not in ("random", "rare"):
            i = str(h["id"])
            print(f"{h['kind']} | {text(main[i])} | {text(old[i])} | {text(new[i])} | {text(h['law'])}" + (" | the entries can't tell" if h["unsure"] else ""))
    for name, group in (("random homes", drawn), ("homes with a rare entry", entered)):
        lists = {}
        for title, a, b in (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new)):
            print(f"##### {name}, {title}", flush=True)
            lists[title] = table("all", group, a, b)
            for year in sorted({h["year"] for h in group}):
                table(str(year), [h for h in group if h["year"] == year], a, b)
            for note in sorted({h["note"] for h in group}):
                table("  " + note, [h for h in group if h["note"] == note], a, b)
        for title, rows in lists.items():
            print(f"##### {name} that end further or as far, {title}: {len(rows)}", flush=True)
            for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:40]:
                print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['note']} | {words(h)}")
        left = [h for h in group if not isinstance(new[str(h["id"])], str) and off(new[str(h["id"])], h["law"]) >= NEAR]
        print(f"##### {name} that the new commit doesn't pay by law: {len(left)}", flush=True)
        for h in left[:40]:
            i = str(h["id"])
            print(f"{text(main[i])} | {text(old[i])} | {text(new[i])} | {text(h['law'])} | {h['year']} | {h['note']} | {words(h)}")
    print("##### does another household change a result?", flush=True)
    for tree in ("main", "old", "new"):
        a, b = runs[f"{tree} plain"], runs[f"{tree} pairs"]
        moved = [h for h in homes if a[str(h["id"])] != b[str(h["id"])]]
        print(f"{tree}, a second household before each: {len(homes)} homes, {len(moved)} differ")
        for h in moved[:25]:
            print("   ", text(a[str(h["id"])]), "|", text(b[str(h["id"])]), "|", h["kind"], h["note"])
        wrong |= tree == "new" and bool(moved)
    for name in ("defaults", "single"):
        other = runs[f"new {name}"]
        moved = [h for h in homes if str(h["id"]) in other and other[str(h["id"])] != new[str(h["id"])]]
        print(f"new, {name}: {len(other)} homes, {len(moved)} differ from the common run")
        for h in moved[:25]:
            print("   ", text(new[str(h["id"])]), "|", text(other[str(h["id"])]), "|", h["kind"], h["note"])
        wrong |= bool(moved)
    return wrong
