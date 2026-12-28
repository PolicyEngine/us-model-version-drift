"""Main, aba8f7cd36, the new commit and the hand rule side by side."""
import collections

AID = ("used_aca_ptc", "assigned_ca_premium_subsidy")
stop = lambda v: isinstance(v, str)
aid = lambda v: v[AID[0]] + v[AID[1]]
law = lambda h: h["fed"] + h["st"]
pair = lambda v: "STOP" if stop(v) else f"{v[AID[0]]:,.2f} / {v[AID[1]]:,.2f}"


def table(title, homes, a, b):
    c, near, far = collections.Counter(), [], []
    for h in homes:
        x, y = a[str(h["id"])], b[str(h["id"])]
        if stop(x) or stop(y):
            c["stops"] += 1
            continue
        # distance for the two amounts apart, so that one can't hide the other
        off = lambda v: abs(v[AID[0]] - h["fed"]) + (abs(v[AID[1]] - h["st"]) if h["state"] == "CA" and h["year"] == 2027 else 0)
        c["at the law before"] += off(x) < 1
        c["at the law after"] += off(y) < 1
        if abs(x[AID[0]] - y[AID[0]]) + abs(x[AID[1]] - y[AID[1]]) >= 0.05:
            g = off(x) - off(y)
            (near if g > 0.05 else far if g < -0.05 else c.__setitem__("moved, as far", c["moved, as far"] + 1) or []).append((g, h, x, y))
    print(f"{title}: {len(homes)} homes, " + ", ".join(f"{k} {v}" for k, v in c.items()) + f" | nearer {len(near)}, ${sum(r[0] for r in near):,.0f}, largest {max((r[0] for r in near), default=0):,.2f} | further {len(far)}, ${-sum(r[0] for r in far):,.0f}, largest {-min((r[0] for r in far), default=0):,.2f}", flush=True)
    return far


def show(homes, runs, national):
    main, old, new = (runs[f"{t} plain"] for t in ("main", "old", "new"))
    drawn = [h for h in homes if h["kind"] != "named"]
    print("##### homes with a name: federal used / state assigned: main | aba8f7cd36 | new | by law")
    for h in homes:
        if h["kind"] == "named":
            print(f"{h['note']} | {pair(main[str(h['id'])])} | {pair(old[str(h['id'])])} | {pair(new[str(h['id'])])} | {h['fed']:,.2f} / {h['st']:,.2f}")
    for title, some in (("ordinary homes", [h for h in drawn if h["ordinary"]]), ("rare homes", [h for h in drawn if not h["ordinary"]]), ("all drawn homes", drawn)):
        print("#####", title)
        table("  main to aba8f7cd36", some, main, old)
        table("  main to new", some, main, new)
        table("  aba8f7cd36 to new", some, old, new)
    print("##### by kind")
    far = []
    for kind in dict.fromkeys(h["kind"] for h in drawn):
        some = [h for h in drawn if h["kind"] == kind]
        table(kind + ", main to aba8f7cd36", some, main, old)
        far += table(kind + ", main to new", some, main, new)
    print("##### further than main, row by row: main | aba8f7cd36 | new | by law")
    for g, h, x, y in sorted(far, key=lambda r: r[0])[:150]:
        print(f"{pair(x)} | {pair(old[str(h['id'])])} | {pair(y)} | {h['fed']:,.2f} / {h['st']:,.2f} | {h['kind']} | {h['words']}")
    print("##### federal credit not at the law with the new commit")
    c = collections.Counter()
    for h in drawn:
        v = new[str(h["id"])]
        if stop(v) or abs(v[AID[0]] - h["fed"]) >= 1:
            c[h["kind"]] += 1
            if c[h["kind"]] <= 6:
                print(f"   main {pair(main[str(h['id'])])} | new {pair(v)} | law {h['fed']:,.2f} / {h['st']:,.2f} | {h['kind']} | {h['words']}")
    print(dict(c))
    print("##### state subsidy not at the law with the new commit (California 2027)")
    c = collections.Counter()
    for h in drawn:
        v = new[str(h["id"])]
        if h["state"] == "CA" and h["year"] == 2027 and not stop(v) and abs(v[AID[1]] - h["st"]) >= 1:
            c[h["kind"]] += 1
            if c[h["kind"]] <= 4:
                print(f"   main {pair(main[str(h['id'])])} | new {pair(v)} | law {h['fed']:,.2f} / {h['st']:,.2f} | {h['kind']} | {h['words']}")
    print(dict(c))
    bad = False
    print("##### a second household before each home")
    for t, one in (("main", main), ("old", old), ("new", new)):
        two = runs[f"{t} pairs"]
        apart = lambda a, b: a != b if stop(a) or stop(b) else max(abs(a[k] - b[k]) for k in a) > 0.011  # float32 in arrays of another length
        moved = [h for h in homes if apart(two[str(h["id"])], one[str(h["id"])])]
        print(f"{t}: {len(moved)} of {len(homes)} differ, stops {sum(map(stop, two.values()))}", dict(collections.Counter(h["kind"] for h in moved)))
        for h in moved[:6]:
            print("   ", one[str(h["id"])], two[str(h["id"])], h["words"])
        bad |= t == "new" and bool(moved)
    print("##### all states in one run")
    for year in (2026, 2027, 2028):
        H = national(year)
        m, o, n, alone = (runs.get(f"{t} {w}-{year}") for t, w in (("main", "national"), ("old", "national"), ("new", "national"), ("new", "california")))
        print(f"{year}: {len(H)} homes; stops main {sum(map(stop, m.values()))}, aba8f7cd36 {sum(map(stop, o.values()))}, new {sum(map(stop, n.values()))}", next((v for v in o.values() if stop(v)), "")[:150])
        if any(map(stop, n.values())) or any(map(stop, m.values())):
            bad = True
            continue
        gap = lambda a, b: max(abs(a[k] - b[k]) for k in a)
        other = [h for h in H if h["state"] != "CA" and gap(m[str(h["id"])], n[str(h["id"])]) > 0.011]
        ca = [h for h in H if h["state"] == "CA"]
        ids = {h["id"]: h for h in ca}
        lone = [h for h in ca if gap(alone[str(h["id"])], n[str(h["id"])]) > 0.011]
        moved = [h for h in ca if gap(m[str(h["id"])], n[str(h["id"])]) > 0.05]
        take = [h for h in H if m[str(h["id"])]["effective_takes_up_aca"] != n[str(h["id"])]["effective_takes_up_aca"]]
        paid = sum(v["used_aca_ptc"] > 0 for k, v in n.items())
        print(f"   other states: {len(H) - len(ca)} homes, {len(other)} differ from main | California: {len(ca)} homes, {len(moved)} differ from main, {len(lone)} differ from California alone | take-up differs from main: {len(take)} | homes with a credit used: {paid}, not buying at full price: {sum(not h['unit']['takes_up_unsubsidized_aca_marketplace'] for h in H)}, with a draw: {sum('aca_take_up_draw' in h['unit'] for h in H)}")
        for h in moved[:14]:
            a, b = m[str(h["id"])], n[str(h["id"])]
            print("   ", {k: (a[k], b[k]) for k in a if abs(a[k] - b[k]) > 0.05}, h["words"])
        full = [h for h in moved if h["unit"].get("selected_marketplace_plan_benchmark_ratio", 1) >= 1 and "selected_marketplace_plan_category" not in h["unit"]]
        print(f"   moved although the plan isn't cheaper: {len(full)}")
        for h in other[:5] + lone[:5] + take[:5] + full[:5]:
            print("    LOOK", m[str(h["id"])], n[str(h["id"])], h["words"])
        bad |= bool(other or lone or take)
    print("stops:", {k: sum(map(stop, v.values())) for k, v in runs.items()})
    return bad
