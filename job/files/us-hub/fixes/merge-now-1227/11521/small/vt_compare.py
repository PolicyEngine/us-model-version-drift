"""Main, the earlier commit, the new commit and the law for each home; prints the counts, everybody who ends further, and the homes with a name."""
import collections

NEAR, SAME = 0.5, 0.02


def text(v):
    return v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def differs(a, b):
    return a != b if isinstance(a, str) or isinstance(b, str) else abs(a - b) > SAME


def words(h):
    show = []
    for p in h["people"].values():
        rest = " ".join(f"{k}={(sorted(v)[0], next(iter(v.values()))) if isinstance(v, dict) else v}" for k, v in p.items() if k not in ("age", "pre_subsidy_childcare_expenses", "childcare_hours_per_day"))
        show.append(f"{p['age']} {rest}".strip())
    return "; ".join(show)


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
    bad = []
    ordinary, extra = [h for h in homes if h["kind"] == "ordinary"], [h for h in homes if h["kind"] == "of the repairs"]
    named = [h for h in homes if h["kind"] not in ("ordinary", "of the repairs")]
    get = lambda t, m: runs[f"{t} {m}"]  # noqa: E731
    print("##### homes with a name: main, earlier, new | the same beside a household that enters is_parent | by law", flush=True)
    for h in named:
        i = str(h["id"])
        print(f"{h['id']} | {h['kind']} | {' | '.join(text(get(t, 'plain')[i]) for t in ('main', 'old', 'new'))} | {' | '.join(text(get(t, 'beside')[i]) for t in ('main', 'old', 'new'))} | {text(h['law'])}" + (" | the entries can't tell" if h["unsure"] else ""))
    lists = {}
    for mode in ("plain", "beside"):
        for title, x, y in (("main to new", "main", "new"), ("main to earlier", "main", "old"), ("earlier to new", "old", "new")):
            a, b = get(x, mode), get(y, mode)
            print(f"##### {mode}, {title}", flush=True)
            lists[f"{mode}, {title}"] = table("ordinary", ordinary, a, b) + table("of the repairs", extra, a, b)
            if mode == "plain":
                for year in (2025, 2026):
                    table(f"  ordinary {year}", [h for h in ordinary if h["year"] == year], a, b)
            groups = collections.defaultdict(list)
            for h in ordinary:
                groups[h["note"].split(",")[0]].append(h)
            if title != "main to earlier":
                for note in sorted(groups):
                    table("  ordinary, " + note, groups[note], a, b)
    for title, rows in lists.items():
        print(f"##### homes that end further or as far, {title}: {len(rows)}", flush=True)
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:40]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['kind']} | {h['note']} | {words(h)}")
    print("##### only the kinds of the two repairs may move against the earlier commit", flush=True)
    for mode in ("plain", "beside", "pairs"):
        a, b = get("old", mode), get("new", mode)
        moved = [h for h in homes if differs(a[str(h["id"])], b[str(h["id"])])]
        allowed = lambda h: "b" in h["touches"] or "+" in h["touches"] or (mode == "beside" and "a" in h["touches"])  # noqa: B023, E731
        others = [h for h in moved if not allowed(h)]
        print(f"{mode}: {len(moved)} of {len(homes)} homes move ({sum(h['kind'] == 'ordinary' for h in moved)} ordinary), {len(others)} of them of another kind")
        for h in others[:25]:
            print("   ", text(a[str(h["id"])]), text(b[str(h["id"])]), text(h["law"]), h["kind"], h["note"], words(h))
        if others:
            bad.append(f"other kinds move, {mode}")
    print("##### does another household change a result?", flush=True)
    for tree in ("main", "old", "new"):
        for mode in ("beside", "pairs", *(("defaults", "single", "duo") if tree == "new" else ())):
            a, b = get(tree, "plain"), get(tree, mode)
            moved = [h for h in homes if str(h["id"]) in b and differs(a[str(h["id"])], b[str(h["id"])])]
            print(f"{tree}, {mode}: {len(b)} homes, {len(moved)} differ from the common run ({sum(h['kind'] == 'ordinary' for h in moved)} ordinary)")
            for h in moved[: 30 if tree == "new" else 6]:
                print("   ", text(a[str(h["id"])]), text(b[str(h["id"])]), text(h["law"]), h["kind"], h["note"], words(h))
            if tree == "new" and moved:
                bad.append(f"new differs, {mode}")
    return bad
