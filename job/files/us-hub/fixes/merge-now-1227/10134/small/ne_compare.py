"""main, 56d50c2129 and the new commit (all on today's main) against the hand rule; prints the counts, everybody who ends further, the homes with a name, and the runs in which another return enters a calculated variable."""
import collections

import ne_homes as K

TREES = ("main", "old", "new")
stop = lambda v: isinstance(v, str)
off = lambda v, law: 1e9 if stop(v) else abs(v - law)
money = lambda v: "stops" if stop(v) else f"{v:,.2f}"


def words(h):
    return f"{h['year']} {h['state']} {h['kind']} {h['note']} [{h['status']}] " + "; ".join(f"{K.role(p)} {p['age']} " + " ".join(f"{k}={v}" for k, v in p.items() if k != "age" and not k.startswith("is_tax_unit")) for p in h["people"])


def table(title, homes, value, a, b):
    near, far, right_a, right_b = [], [], 0, 0
    for h in homes:
        x, y = value(a, h), value(b, h)
        right_a += off(x, h["law"]) < 0.5
        right_b += off(y, h["law"]) < 0.5
        if x == y or (not stop(x) and not stop(y) and abs(x - y) < 0.005):
            continue
        gain = off(x, h["law"]) - off(y, h["law"])
        (near if gain > 0.005 else far).append((gain, h, x, y))
    size = lambda rows: max((abs(g) for g, *_ in rows if abs(g) < 1e8), default=0)
    print(f"{title}: homes {len(homes)}, right {right_a} -> {right_b}, nearer {len(near)} (largest {size(near):,.2f}, stops cleared {sum(stop(r[2]) for r in near)}), further {len(far)} (largest {size(far):,.2f}, new stops {sum(stop(r[3]) for r in far)})", flush=True)
    return near, far


def show(homes, runs):
    bad = False
    plain = {t: runs[f"{t} plain"] for t in TREES}
    lawful = [h for h in homes if h["law"] is not None]
    value = lambda t, h: plain[t][str(h["id"])][K.OUTPUT[h["state"]]]
    print("##### homes with a name: year, state, home | main | 56d50c2129 | new | by law | state tax main, old, new", flush=True)
    for h in lawful:
        if h["group"] == "named":
            v = [value(t, h) for t in TREES]
            print(f"{h['year']} {h['state']} {h['note']} | " + " | ".join(money(x) for x in v) + f" | {h['law']:,.2f}" + ("" if off(v[2], h["law"]) < 0.5 else "  <-- not the law") + " | " + ", ".join(money(plain[t][str(h["id"])]["state_income_tax"]) for t in TREES))
    drawn = [h for h in lawful if h["group"] == "random"]
    for a, b in (("main", "old"), ("main", "new"), ("old", "new")):
        print(f"##### random homes, {a} -> {b}", flush=True)
        near, far = table("all", drawn, value, a, b)
        if (a, b) == ("main", "new"):
            for state in ("NE", "IN", "MA"):
                table(f"  {state}", [h for h in drawn if h["state"] == state], value, a, b)
            for kind in sorted({h["kind"] for h in drawn}):
                table(f"  {kind}", [h for h in drawn if h["kind"] == kind], value, a, b)
            table("  Nebraska, wages up to $200,000 and nobody claimed", [h for h in drawn if h["state"] == "NE" and sum(p.get(K.WAGE, 0) for p in h["people"]) <= 200000 and not any(p.get(K.CLAIMED) for p in h["people"])], value, a, b)
        for gain, h, x, y in sorted(far, key=lambda r: r[0])[:100]:
            print(f"FURTHER {money(x)} | {money(y)} | {h['law']:,.2f} | {words(h)}")
    print("##### still not the law on the new commit, random homes", flush=True)
    for h in [h for h in drawn if off(value("new", h), h["law"]) >= 0.5][:60]:
        print(f"{money(value('main', h))} | {money(value('old', h))} | {money(value('new', h))} | {h['law']:,.2f} | {words(h)}")
    print("##### state tax and net income, main -> new, random homes", flush=True)
    for name in ("state_income_tax", "household_net_income", "ctc_value"):
        rows = [(plain["new"][str(h["id"])][name] - plain["main"][str(h["id"])][name], h) for h in homes if h["group"] == "random" and not stop(plain["new"][str(h["id"])][name]) and not stop(plain["main"][str(h["id"])][name])]
        moved = [(d, h) for d, h in rows if abs(d) >= 0.01]
        print(f"{name}: homes {len(rows)}, up {sum(d > 0 for d, _ in moved)}, down {sum(d < 0 for d, _ in moved)}, largest up {max((d for d, _ in moved), default=0):,.2f}, largest down {min((d for d, _ in moved), default=0):,.2f}, by state {dict(collections.Counter(h['state'] for _, h in moved))}")
    print("##### another household before each home, and the website's defaults", flush=True)
    for run in ("main pairs", "new pairs", "new defaults"):
        base = plain[run.split()[0]]
        differ = [h for h in homes if any((stop(a) != stop(b)) or (not stop(a) and abs(a - b) > 0.02) for a, b in zip(runs[run][str(h["id"])].values(), base[str(h["id"])].values()))]
        print(f"{run} against plain: {len(homes)} homes, {len(differ)} differ")
        for h in differ[:10]:
            print("   ", words(h), base[str(h["id"])], runs[run][str(h["id"])])
        bad |= bool(differ) and run.startswith("new")
    print("##### beside one return that enters a calculated variable: exemption or threshold, by entry and route", flush=True)
    entered = {t: runs[f"{t} entries"] for t in TREES}
    by_id = {str(h["id"]): h for h in homes}
    groups = collections.defaultdict(list)
    for key in entered["new"]:
        name, route, i = key.split(" | ")
        groups[(name, route, by_id[i]["year"])].append((key, by_id[i]))
    kinds = collections.Counter()
    for (name, route, year), rows in sorted(groups.items()):
        out = []
        read = lambda t, key, h: entered[t][key][K.OUTPUT[h["state"]]]
        n = len(rows)
        right = {t: sum(off(read(t, k, h), h["law"]) < 0.5 for k, h in rows) for t in TREES}
        stops = {t: sum(stop(read(t, k, h)) for k, h in rows) for t in TREES}
        negative = {t: sum(not stop(read(t, k, h)) and read(t, k, h) < 0 for k, h in rows) for t in TREES}
        near = [(k, h) for k, h in rows if off(read("new", k, h), h["law"]) < off(read("main", k, h), h["law"]) - 0.5]
        far = [(k, h) for k, h in rows if off(read("new", k, h), h["law"]) > off(read("main", k, h), h["law"]) + 0.5]
        change = [(k, h) for k, h in rows if stop(read("new", k, h)) or stop(plain["new"][str(h["id"])][K.OUTPUT[h["state"]]]) or abs(read("new", k, h) - plain["new"][str(h["id"])][K.OUTPUT[h["state"]]]) > 0.5]
        net_stops = {t: sum(stop(entered[t][k]["household_net_income"]) for k, h in rows) for t in TREES}
        print(f"{name} | {route} | {year} | homes {n} | lawful main {right['main']}, old {right['old']}, new {right['new']} | stops {stops['main']}/{stops['old']}/{stops['new']} | below zero {negative['main']}/{negative['old']}/{negative['new']} | new against main: nearer {len(near)}, further {len(far)} | new differs from the home alone {len(change)} | net income stops {net_stops['main']}/{net_stops['old']}/{net_stops['new']}")
        for k, h in far:
            kinds[(name, route, h["state"], h["kind"], money(read("main", k, h)), money(read("old", k, h)), money(read("new", k, h)), f"{h['law']:,.2f}")] += 1
        for k, h in change[:3]:
            print(f"      alone {money(plain['new'][str(h['id'])][K.OUTPUT[h['state']]])}, here {money(read('new', k, h))}, main here {money(read('main', k, h))}, law {h['law']:,.2f}: {words(h)}")
    print("##### further than main in those runs: entry | route | state | home | main | old | new | by law | homes", flush=True)
    for k, n in kinds.most_common(120):
        print(*k, n, sep=" | ")
    first = next((v for v in (entered["main"][k][o] for k in entered["main"] for o in ("household_net_income", "ctc_value")) if stop(v)), None)
    print("a stop on main:", first)
    return bad
