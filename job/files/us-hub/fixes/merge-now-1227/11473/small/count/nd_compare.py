"""Main, the earlier commit, the new commit and the rules for each home; prints the counts, everybody who ends further, and the homes with a name."""
import collections

stop = lambda v: isinstance(v, str)
AMOUNTS = {"tanf": "nd_tanf", "ccap": "child_care_subsidies", "snap": "snap"}
show_all = lambda v: v[:150] if stop(v) else " / ".join(f"{v[c]:,.2f}" for c in AMOUNTS.values())


def off(h, v, what):
    return sum(abs(v[AMOUNTS[w]] - h["law"][w]) for w in what)


def table(title, homes, a, b, what, slack=0.5):
    c, near, far = collections.Counter(), [], []
    for h in homes:
        x, y = a[str(h["id"])], b[str(h["id"])]
        c["homes"] += 1
        if stop(x) or stop(y):
            c["stopped before" if stop(x) else "stops now"] += 1
            continue
        c["right before"] += off(h, x, what) <= slack
        c["right after"] += off(h, y, what) <= slack
        if all(abs(x[AMOUNTS[w]] - y[AMOUNTS[w]]) <= 0.05 for w in what):
            continue
        c["move"] += 1
        gain = off(h, x, what) - off(h, y, what)
        (near if gain > 0.05 else far if gain < -0.05 else []).append((gain, h, x, y))
        c["as far"] += abs(gain) <= 0.05
    big = lambda rows: max((abs(r[0]) for r in rows), default=0)
    print(f"{title} [{'+'.join(what)}]: " + ", ".join(f"{k} {v}" for k, v in c.items()) + f" | nearer {len(near)}, ${sum(r[0] for r in near):,.0f}, largest {big(near):,.2f} | further {len(far)}, ${-sum(r[0] for r in far):,.0f}, largest {big(far):,.2f}", flush=True)
    return far


def words(h):
    months = "all year" if len(h["answer"]) == 12 else "months " + ",".join(map(str, h["answer"])) if h["answer"] else ""
    return f"{h['year']} {h['note']} kids {h['kids']} wages {h['wages']} bill {h['bill']} care {next(iter(h['care'].values()), 0)} {months} | {h['kind']}"


def show(homes, runs):
    wrong = False
    main, old, new = (runs[f"{t} plain"] for t in ("main", "old", "new"))
    random_homes = [h for h in homes if h["kind"] != "named"]
    alone = [h for h in random_homes if h["note"] != "couple"]
    print("##### homes with a name: TANF / CCAP / SNAP a year: main | earlier | new | by the rules", flush=True)
    for h in homes:
        if h["kind"] != "named":
            continue
        i = str(h["id"])
        r = [runs[f"{t} named"][i] for t in ("main", "old", "new")]
        print(f"{h['note']}\n    " + " | ".join(show_all(v) for v in r) + f" | {h['law']['tanf']:,.2f} / {h['law']['ccap']:,.2f} / {h['law']['snap']:,.2f}")
        if not any(map(stop, r)):
            print("    " + "; ".join(f"{c} " + " | ".join(f"{v[c]:,.2f}" for v in r) for c in ("childcare_expenses", "nd_ccap", "snap_dependent_care_deduction", "household_benefits", "head_start", "early_head_start", "wic", "household_net_income")))
        for t, v in zip(("main", "old", "new"), r):
            two = runs[f"{t} named"][i + " between"]
            same = two == v if stop(two) or stop(v) else all(abs(two[c] - v[c]) <= 0.02 for c in two)
            if not same:
                print(f"    {t}, between two others: {show_all(two)}")
                wrong |= t == "new" and "nd_ccap" not in h["unit"] and "child_care_subsidies" not in " ".join(h["unit"])
    steps = (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new))
    far = {}
    for title, a, b in steps:
        print(f"##### drawn homes, {title}", flush=True)
        for what in (["tanf"], ["ccap"]):
            far[title, what[0]] = table("all", random_homes, a, b, what)
        far[title, "both"] = table("all", random_homes, a, b, ["tanf", "ccap"])
        table("without couples", alone, a, b, ["snap"], 30)
        table("without couples", alone, a, b, ["tanf", "ccap", "snap"], 30)
        for year in (2026, 2025):
            table(str(year), [h for h in random_homes if h["year"] == year], a, b, ["tanf", "ccap"])
        for kind in dict.fromkeys(h["kind"] for h in random_homes):
            table("  " + kind, [h for h in random_homes if h["kind"] == kind], a, b, ["tanf", "ccap"])
    for (title, what), rows in far.items():
        print(f"##### further from the rules, {title}, {what}: {len(rows)}", flush=True)
        for gain, h, x, y in sorted(rows, key=lambda r: r[0])[:30]:
            print(f"{gain:,.2f} | {show_all(x)} | {show_all(y)} | {h['law']} | {words(h)}")
    print("##### new commit, not at the rules (TANF or CCAP)", flush=True)
    c = collections.Counter()
    for h in random_homes:
        v = new[str(h["id"])]
        if stop(v) or off(h, v, ["tanf", "ccap"]) > 0.5:
            # until March 2026 the model takes off no care: how much of the gap is that?
            c[h["kind"], h["year"]] += 1
            if c[h["kind"], h["year"]] <= 3:
                print(f"   {show_all(main[str(h['id'])])} | {show_all(v)} | {h['law']} | {words(h)}")
    print(dict(c))
    print("##### does another household change a result?", flush=True)
    for t, one in (("main", main), ("old", old), ("new", new)):
        two = runs[f"{t} pairs"]
        moved = [h for h in random_homes if one[str(h["id"])] != two[str(h["id"])] and (stop(one[str(h["id"])]) or stop(two[str(h["id"])]) or any(abs(one[str(h["id"])][k] - two[str(h["id"])][k]) > 0.02 for k in one[str(h["id"])]))]
        print(f"{t}, a second household with the other answer before each: {len(random_homes)} homes, {len(moved)} differ")
        for h in moved[:12]:
            print("   ", show_all(one[str(h["id"])]), "|", show_all(two[str(h["id"])]), "|", words(h))
        wrong |= t == "new" and bool(moved)
        table(f"  {t} beside another household, against alone", random_homes, one, two, ["tanf", "ccap"])
    for name in ("defaults", "single"):
        other = runs[f"new {name}"]
        moved = [h for h in random_homes if str(h["id"]) in other and (stop(other[str(h["id"])]) or any(abs(other[str(h["id"])][k] - new[str(h["id"])][k]) > 0.02 for k in other[str(h["id"])]))]
        print(f"new, {name}: {len(other)} homes, {len(moved)} differ from the common run")
        for h in moved[:12]:
            print("   ", show_all(new[str(h["id"])]), "|", show_all(other[str(h["id"])]), "|", words(h))
        wrong |= bool(moved)
    return wrong
