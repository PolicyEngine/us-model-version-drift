"""Main, the earlier commit, the new commit and the value by hand for each home: counts, everybody who ends further, and the homes with a name."""
import collections

NEAR = 0.5
SAME = ("household_net_income", "snap", "medicaid", "chip_premium", "aca_ptc", "is_chip_eligible")


def words(h):
    kids = [p["age"] for n, p in h["people"].items() if n.startswith("kid")]
    more = " pregnant" * h["pregnant"] + " without status" * any(p.get("immigration_status") for p in h["people"].values()) + (" " + h["place"]["county"] if "county" in h["place"] else "")
    return f"{h['year']} {h['state']} {'couple' if h['couple'] else 'one adult'} children {kids} ${h['wages']:,.2f}{more}"


def money(v):
    return "STOP" if v is None else f"{v:,.2f}"


def table(title, homes, a, b):
    c, big, rows = collections.Counter(), {"nearer": 0.0, "further": 0.0}, []
    homes = [h for h in homes if "left out" not in a[str(h["id"])] and "left out" not in b[str(h["id"])]]
    for h in homes:
        i = str(h["id"])
        x, y, right = a[i].get("chip"), b[i].get("chip"), h["law"]
        c["homes"] += 1
        if x is None or y is None:
            c["stopped before" if x is None else "stops now"] += 1
            rows.append((-1e9, h, x, y))
            continue
        c["right before"] += abs(x - right) <= NEAR
        c["right after"] += abs(y - right) <= NEAR
        if abs(x - y) <= NEAR:
            continue
        gain = abs(x - right) - abs(y - right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c["move"] += 1
        c["up" if y > x else "down"] += 1
        c[side] += 1
        if side in big:
            big[side] = max(big[side], abs(gain))
        if side != "nearer":
            rows.append((gain, h, x, y))
    print(f"{title}: " + ", ".join(f"{k} {v:,}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    bad = []
    R = {t: runs[f"{t} plain"] for t in ("main", "old", "new")}
    P = {t: runs[f"{t} pairs"] for t in ("main", "old", "new")}
    get = lambda t, h, v="chip", X=R: X[t][str(h["id"])].get(v)  # noqa: E731
    print("##### homes with a name: chip main | earlier commit | new commit | by hand || net income with health benefits main | new", flush=True)
    for h in homes:
        if h["kind"] == "named":
            law = {-1: "main's amount", -2: "no table"}.get(h["law"], money(h["law"]))
            print(f"{h['year']} | {h['note']} | " + " | ".join("not known there" if "left out" in R[t][str(h["id"])] else money(get(t, h)) for t in R) + f" | {law} || " + " | ".join(money(get(t, h, "household_net_income_including_health_benefits")) for t in ("main", "new")))
            if get("new", h) is None or h["law"] == -1 and get("new", h) != get("main", h):
                bad.append(f"named {h['note']}")
    drawn = [h for h in homes if h["kind"] != "named"]
    kinds = list(dict.fromkeys(h["kind"] for h in drawn))
    lists = {}
    for title, a, b in (("main to new", R["main"], R["new"]), ("main to the earlier commit", R["main"], R["old"]), ("earlier commit to new", R["old"], R["new"]), ("WITH ANOTHER HOUSEHOLD BEFORE EACH: main to new", P["main"], P["new"])):
        print(f"##### random homes, {title}", flush=True)
        lists[title] = table("all", drawn, a, b)
        table("ordinary", [h for h in drawn if h["kind"].startswith("ordinary")], a, b)
        table("rare", [h for h in drawn if h["kind"].startswith("rare")], a, b)
        for year in (2025, 2026):
            table(str(year), [h for h in drawn if h["year"] == year], a, b)
        if title.startswith(("main to new", "earlier")):
            for kind in kinds:
                table("  " + kind, [h for h in drawn if h["kind"] == kind], a, b)
    for title, rows in lists.items():
        print(f"##### random homes that end further or as far, {title}: {len(rows)}", dict(collections.Counter(r[1]["kind"] for r in rows)), flush=True)
        for gain, h, x, y in sorted(rows, key=lambda r: r[0])[:60 if title == "main to new" else 12]:
            print(f"{gain:,.2f} | {money(x)} | {money(y)} | {money(h['law'])} | {h['kind']} | {words(h)}")
    miss = [h for h in drawn if get("new", h) is None or abs(get("new", h) - h["law"]) > NEAR]
    print(f"##### random homes whose amount in the new commit isn't the one by hand: {len(miss)}", dict(collections.Counter(h["kind"] for h in miss)))
    for h in miss[:60]:
        who = "" if get("new", h) is None else f"eligible persons {get('new', h, 'is_chip_eligible'):.0f}"
        print(f"   main {money(get('main', h))} | new {money(get('new', h))} | by hand {money(h['law'])} | {who} | {h['kind']} | {words(h)}")
    stops = [h for h in homes if get("main", h) is None or get("new", h) is None]
    print("homes with a stop on main or in the new commit:", len(stops), [(words(h), R["main"][str(h["id"])].get("stop"), R["new"][str(h["id"])].get("stop")) for h in stops[:5]])
    every, homes = homes, [h for h in homes if h not in stops]
    print("##### from main to the new commit: outputs that may not move, and net income with health benefits, which moves by chip's step", flush=True)
    for v in SAME:
        moved = [h for h in homes if get("main", h, v) != get("new", h, v)]
        print(f"{v}: {len(moved)} of {len(homes)} homes move", [(words(h), get("main", h, v), get("new", h, v)) for h in moved[:5]])
        bad += [f"{v} moves"] * bool(moved)
    step = lambda h, v: get("new", h, v) - get("main", h, v)  # noqa: E731
    for v in ("household_net_income_including_health_benefits", "healthcare_benefit_value"):
        off = [h for h in homes if abs(step(h, v) - step(h, "chip")) > 0.1]
        print(f"{v}: {len(off)} homes move by another amount than chip", [(words(h), step(h, v), step(h, "chip")) for h in off[:5]])
        bad += [f"{v} differs from chip's step"] * bool(off)
    off = [h for h in homes if abs(get("new", h, "chip_federal_cost") + get("new", h, "chip_state_cost") - get("new", h)) > 0.1]
    print(f"federal plus state cost: {len(off)} homes where the sum isn't chip")
    low = [h for h in homes if get("new", h, "chip_gross") + 0.05 < get("new", h) and not any("medicaid_transitional_coverage_months" in p for p in h["people"].values())]
    print(f"chip_gross: {len(low)} homes where it is below chip")
    homes = every
    print("##### does another household change a result?", flush=True)
    for tree in R:
        moved = [h for h in homes if any(abs((get(tree, h, v) or 0) - (get(tree, h, v, P) or 0)) > 0.05 for v in R[tree][str(h["id"])] if v != "stop")]
        print(f"{tree}, another household before each: {sum('left out' not in R[tree][str(h['id'])] for h in homes)} homes, {len(moved)} differ")
        for h in moved[:8]:
            print("   ", {v: (x, get(tree, h, v, P)) for v, x in R[tree][str(h["id"])].items() if x != get(tree, h, v, P)}, h["kind"], words(h))
        bad += ["another household changes a result"] * (tree == "new" and bool(moved))
    for name in ("single", "defaults"):
        other = runs[f"new {name}"]
        moved = [h for h in homes if str(h["id"]) in other and any(abs((x or 0) - (other[str(h["id"])].get(v) or 0)) > 0.05 for v, x in R["new"][str(h["id"])].items() if v != "stop")]
        print(f"new, {name}: {len(other)} homes, {len(moved)} differ from the common run")
        for h in moved[:12]:
            print("   ", {v: (x, other[str(h["id"])].get(v)) for v, x in R["new"][str(h["id"])].items() if x != other[str(h["id"])].get(v)}, h["kind"], words(h), h["note"])
        bad += [f"{name} differs"] * bool(moved)
    return bad
