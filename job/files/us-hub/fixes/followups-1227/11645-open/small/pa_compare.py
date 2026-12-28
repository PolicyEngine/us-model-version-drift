"""Main, the change and the law for every home: counts, everybody who ends further, twins, and the homes with a name."""
import collections, copy
import pa_law as L

YES = "is_medicaid_eligible"


def show(homes, runs):
    main, now = runs["main"], runs["now"]
    every = homes
    homes = [h for h in every if all(f"h{h['id']}_{i}|{v}" in r for i in range(len(h["people"])) for v in (YES, "medicaid", "medicaid_category") for r in (main, now))]
    print("homes with a result on both:", len(homes), "of", len(every))
    wrong = len(homes) < len(every)
    get = lambda r, h, i, v: r.get(f"h{h['id']}_{i}|{v}")
    whole = lambda r, h, v: r.get(f"h{h['id']}|{v}")
    amount = collections.defaultdict(collections.Counter)
    for h in homes:
        for i, p in enumerate(h["people"]):
            for r in (main, now):
                if get(r, h, i, "medicaid") > 0:
                    amount[h["year"], p["age"] >= 65, p["blind"]][round(get(r, h, i, "medicaid"), 2)] += 1

    def worth(h, i):
        """A year of Medicaid for this person: what either version gives them, else the usual amount of the kind."""
        m = max(get(main, h, i, "medicaid"), get(now, h, i, "medicaid"))
        p = h["people"][i]
        kind = amount[h["year"], p["age"] >= 65, p["blind"]]
        return m or (kind.most_common(1)[0][0] if kind else 0)

    def line(h):
        def one(i, p):
            bits = [f"{p['place']}{p['age']}" + (" blind" if p["blind"] else "")] + [f"{k} {p[k] / 1200:.2f}" for k in ("pension", "benefits", "wages", "costs") if p[k]]
            bits += [f"saved {p['savings'] / 100:.2f}"] if p["savings"] else []
            bits += [f"help {p['help_value'] / 100:.2f}"] if p["help"] else []
            return " ".join(bits + (["OWES THE OTHER'S"] if h["owes"][i] else []))
        return f"{h['year']} {h['how']}" + (f" MOVE {h['move']}" if h["move"] else "") + (" december" if h["december"] else "") + " | " + " + ".join(one(i, p) for i, p in enumerate(h["people"]))

    print("##### a year of Medicaid by kind (year, 65 or older, blind)")
    for k, c in sorted(amount.items()):
        print(k, dict(c.most_common(4)))

    print("##### homes with a name: main | now | by law")
    word = lambda x: "yes" if x else "no"
    for h in homes:
        if h["set"] != "named":
            continue
        n = range(len(h["people"]))
        m, w = [bool(get(main, h, i, YES)) for i in n], [bool(get(now, h, i, YES)) for i in n]
        d = lambda r: "/".join(f"{get(r, h, i, 'medicaid'):.2f}" for i in n)
        c = lambda r: "/".join(str(get(r, h, i, "medicaid_category")) for i in n)
        print(f"{h['name']} | {', '.join(map(word, m))} | {', '.join(map(word, w))} | {', '.join(map(word, h['law']))} | {'right' if w == h['law'] else 'OFF'} | {d(main)} | {d(now)} | {c(main)} | {c(now)}")

    print("##### everybody whose law is worked out")
    rows = []
    for h in homes:
        if h["law"] is None or h["set"] == "named":
            continue
        for i in range(len(h["people"])):
            m, w, law = bool(get(main, h, i, YES)), bool(get(now, h, i, YES)), h["law"][i]
            rows.append(dict(h=h, i=i, main=m, now=w, law=law, worth=worth(h, i)))
    sets = [("all", lambda r: True), ("random couples with a care home", lambda r: r["h"]["set"] == "care home couples"), ("split by a care home", lambda r: r["h"]["split"]),
            ("couples who count together", lambda r: r["h"]["pair"] and not r["h"]["split"]), ("one person in a care home", lambda r: len(r["h"]["people"]) == 1),
            ("2025", lambda r: r["h"]["year"] == 2025), ("2026", lambda r: r["h"]["year"] == 2026), ("entered for the year", lambda r: r["h"]["how"] == "year"),
            ("months entered", lambda r: r["h"]["how"] == "months"), ("costs that each owes entered", lambda r: r["h"]["how"] == "costs")]
    for name, sel in sets:
        g = [r for r in rows if sel(r)]
        near, far = [r for r in g if r["main"] != r["law"] == r["now"]], [r for r in g if r["main"] == r["law"] != r["now"]]
        both, none = sum(r["main"] == r["law"] == r["now"] for r in g), [r for r in g if r["main"] == r["now"] != r["law"]]
        big = lambda x: max([r["worth"] for r in x], default=0)
        print(f"{name}: {len({r['h']['id'] for r in g})} homes, {len(g)} people | right on both {both} | nearer {len(near)} (${sum(r['worth'] for r in near):,.0f}, at most ${big(near):,.2f}) | further {len(far)} (${sum(r['worth'] for r in far):,.0f}, at most ${big(far):,.2f}) | wrong on both {len(none)} (law yes {sum(r['law'] for r in none)}, law no {sum(not r['law'] for r in none)}, right on main {both + len(far)}, right now {both + len(near)})")
        print(f"   homes: nearer {len({r['h']['id'] for r in near})}, further {len({r['h']['id'] for r in far})}, both {len({r['h']['id'] for r in near} & {r['h']['id'] for r in far})}; nearer yes to no {sum(not r['now'] for r in near)}, no to yes {sum(r['now'] for r in near)}; further yes to no {sum(not r['now'] for r in far)}, no to yes {sum(r['now'] for r in far)}")

    def kind(r):
        h, i = r["h"], r["i"]
        if h["move"] == 1 and not h["december"]:
            return "moved in in January, December not entered"
        if len(h["people"]) == 2 and h["people"][1 - i]["costs"] and h["how"] != "costs" and h["split"]:
            return "the other spouse has medical costs, " + ("owed by this spouse too" if h["owes"][i] else "owed by the other alone")
        return "other"
    for title, test in (("FURTHER", lambda r: r["main"] == r["law"] != r["now"]), ("WRONG ON BOTH", lambda r: r["main"] == r["now"] != r["law"])):
        g = [r for r in rows if test(r)]
        print("#####", title, len(g), dict(collections.Counter((kind(r), "law yes" if r["law"] else "law no") for r in g)))
        for r in g[:70]:
            print("  spouse", r["i"] + 1, "|", kind(r), "| main", word(r["main"]), "now", word(r["now"]), "law", word(r["law"]), "|", get(main, r["h"], r["i"], "medicaid_category"), get(now, r["h"], r["i"], "medicaid_category"), "|", line(r["h"]))

    print("##### twins: the same entries, another fact behind them")
    def twin_law(h, **k):
        o = copy.deepcopy(h); o.update(k)
        return L.spouses(*o["people"], o["year"], o["move"], o["owes"])
    jan, owe = collections.Counter(), collections.Counter()
    for r in rows:
        h, i = r["h"], r["i"]
        if not h["split"]:
            continue
        if h["how"] == "year" and not h["december"] and h["places"] != "PD" and all(p["age"] >= 65 for p in h["people"]):
            other = twin_law(h, move=0 if h["move"] else 1)[i]
            if other != r["law"]:
                jan[("main yes" if r["main"] else "main no") + (", now yes" if r["now"] else ", now no"), "moved in in January" if h["move"] else "lived there before", "law yes" if r["law"] else "law no"] += 1
        if h["how"] != "costs" and h["people"][1 - i]["costs"]:
            turned = list(h["owes"]); turned[i] = not turned[i]
            if twin_law(h, owes=turned)[i] != r["law"]:
                owe[("main yes" if r["main"] else "main no") + (", now yes" if r["now"] else ", now no"), "owes the other's costs" if h["owes"][i] else "doesn't owe them", "law yes" if r["law"] else "law no"] += 1
    for title, c in (("the month of the move decides", jan), ("who owes the other spouse's costs decides", owe)):
        print(title, sum(c.values()))
        for k, n in sorted(c.items()):
            print("   ", n, *k, sep=" | ")

    print("##### homes that shouldn't move")
    quiet = [h for h in homes if h["set"] != "named" and not h["split"]]
    moved = []
    for h in quiet:
        keys = [f"h{h['id']}_{i}|{v}" for i in range(len(h["people"])) for v in ("medicaid", YES, "medicaid_category", "medicaid_group", "ssi", "pa_ssp")] + [f"h{h['id']}|{v}" for v in ("aca_ptc", "snap", "household_net_income")]
        if any(main.get(k) != now.get(k) for k in keys):
            moved.append((h, [(k, main.get(k), now.get(k)) for k in keys if main.get(k) != now.get(k)]))
    print(dict(collections.Counter(h["set"] for h in quiet)), "of these move:", len(moved))
    for h, what in moved[:20]:
        print("  ", line(h), what)
    wrong |= bool(moved)

    print("##### other results of the split couples that move")
    c = collections.Counter(); total = collections.Counter()
    for h in homes:
        if not h["split"]:
            continue
        for v in ("aca_ptc", "snap", "household_net_income", "msp", "part_d_low_income_subsidy"):
            a, b = whole(main, h, v), whole(now, h, v)
            if a is None:
                a = sum(get(main, h, i, v) for i in range(2)) if f"h{h['id']}_0|{v}" in main else None
                b = sum(get(now, h, i, v) for i in range(2)) if a is not None else None
            if a is not None and abs(a - b) > .005:
                c[v] += 1; total[v] += b - a
        for i in range(2):
            for v in ("ssi", "pa_ssp", "medicaid_group"):
                if get(main, h, i, v) != get(now, h, i, v):
                    c[v, "same answer" if get(main, h, i, YES) == get(now, h, i, YES) else "other answer"] += 1
    print(dict(c), {k: round(x) for k, x in total.items()})

    print("##### the same homes with every default stored, and homes alone")
    differs = lambda a, b: a != b if isinstance(b, str) else abs(a - b) > max(.01, 1e-5 * abs(b))
    for name, plain in (("defaults", now), ("main_defaults", main), ("alone", now)):
        if name not in runs:
            print(name, "has no result"); wrong = True; continue
        other = runs[name]
        d = [(k, plain[k], x) for k, x in other.items() if k in plain and differs(plain[k], x)]
        print(name, len(other), "results,", len({k.split("|")[0].split("_")[0] for k in other}), "homes; differ:", len(d), dict(collections.Counter(k.split("|")[1] for k, _, _ in d)))
        if name == "defaults":
            d = [(k, a, b) for k, a, b in d if k in main and k in runs["main_defaults"] and not differs(main[k], runs["main_defaults"][k])]
            print("   of these, not so on main:", len(d))
        for k, a, b in d[:12]:
            print("   ", k, a, b, "|", line(every[int(k.split("|")[0].split("_")[0][1:])]))
        if name != "main_defaults":
            wrong |= any(k.split("|")[1] in (YES, "medicaid", "medicaid_category") for k, _, _ in d)
    return wrong
