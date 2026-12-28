"""Main, two earlier commits and the new one against the law: ordinary homes first, by pay and by kind, who ends further, every state, and the homes with a name."""
import collections

NEAR = 0.5
text = lambda v: v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")
off = lambda x, y: abs(x - y) > NEAR


def words(h):
    show = [f"{n} {p['age']} " + " ".join(f"{k}={v}" for k, v in p.items() if k != "age") for n, p in h["people"].items()]
    return "; ".join(show) + (f" | {h['unit']}" if h["unit"] else "")


def step(rows):
    """rows: (law, before, after)."""
    c, big, total = collections.Counter(results=0, move=0, nearer=0, further=0), {"nearer": 0.0, "further": 0.0}, 0.0
    for right, x, y in rows:
        c["results"] += 1
        c["right before"] += not off(x, right)
        c["right after"] += not off(y, right)
        if not off(x, y):
            continue
        gain = abs(x - right) - abs(y - right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        total += gain
        c["move"] += 1
        c[side] += 1
        if side in big:
            big[side] = max(big[side], abs(gain))
    return ", ".join(f"{k} {v:,}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}, sum of all moves towards the law {total:,.0f}"


def places(K, main, new):
    """Federal and state income tax in every state: the change's result against the same home with the entry."""
    rows = [(i, h, n, f"{i}|{n}") for i, (h, near) in enumerate(K.state_homes()) for n in near]
    stops = [(k, v) for r in (main, new) for k, v in r.items() if isinstance(v, str)]
    print("##### every state, 2025:", len(rows), "results for each version; stops", len(stops), stops[:3])
    if stops:
        return True
    table, bad, shown = collections.defaultdict(collections.Counter), False, 0
    for i, h, n, k in rows:
        if h["kind"].startswith("entered"):
            continue
        right, x, y = new[f"{i + 1}|{n}"], main[k], new[k]
        c = table[h["kind"], n]
        c["results"] += 1
        for j, name in enumerate(("federal", "state")):
            c[f"{name}: new not main"] += off(y[j], x[j])
            c[f"{name}: main not at the entry"] += off(x[j], right[j])
            c[f"{name}: new not at the entry"] += off(y[j], right[j])
            gain = abs(x[j] - right[j]) - abs(y[j] - right[j])
            c[f"{name}: nearer"] += gain > NEAR
            c[f"{name}: further"] += gain < -NEAR
            if gain < -NEAR and shown < 25:
                shown += 1
                print("further:", h["kind"], h["state"], n, name, "main", x[j], "new", y[j], "with the entry", right[j], words(h))
        c["state tax to $0"] += y[1] <= 0 < x[1] and right[1] > 0
        if h["kind"].startswith("joint"):
            bad |= off(y[0], x[0]) or off(y[1], x[1])
    for (kind, n), c in table.items():
        print(f"{kind} | {n} |", ", ".join(f"{a} {b}" for a, b in c.items()))
    return bad


def show(K, runs):
    homes, bad = K.all_homes(), False
    main, first, old, new, single = (runs[n] for n in ("main all", "first all", "old all", "new all", "new single"))
    stops = {n: sum(isinstance(v, str) for v in r.values()) for n, r in runs.items()}
    print("##### calculations that stop:", stops, next((v for r in runs.values() for v in r.values() if isinstance(v, str)), ""))
    if any(stops.values()):
        return True
    names = list(K.NEIGHBOURS)
    kinds = list(dict.fromkeys(h["kind"] for h in homes))
    ordinary = [h for h in homes if h["kind"] == "ordinary"]
    take = lambda a, b, hs, ns=names: [(h["law"], a[f"{h['id']}|{n}"], b[f"{h['id']}|{n}"]) for h in hs for n in ns]
    steps = (("main to 60586fc0ac", main, first), ("main to 4e638df49b", main, old), ("main to new", main, new), ("4e638df49b to new", old, new))
    print("##### ORDINARY HOMES, each alone and with each of seven second households")
    for title, a, b in steps:
        print(f"{title}: all:", step(take(a, b, ordinary)))
        print(f"{title}: pay below 60,000:", step(take(a, b, [h for h in ordinary if h["wages"] < 60000])))
        print(f"{title}: pay from 60,000:", step(take(a, b, [h for h in ordinary if h["wages"] >= 60000])))
        print(f"{title}: alone only:", step(take(a, b, ordinary, ["alone"])))
        print(f"{title}: joint return entered:", step(take(a, b, [h for h in ordinary if "filing_status" in h["unit"]])))
    for title, a, b in steps:
        print(f"##### {title}, by kind")
        print("ALL:", step(take(a, b, homes)))
        for kind in kinds:
            print(f"{kind}:", step(take(a, b, [h for h in homes if h["kind"] == kind])))
            low = [h for h in homes if h["kind"] == kind and h["wages"] < 60000]
            print(f"  below 60,000:", step(take(a, b, low)))
    print("##### homes whose tax with a second household differs from their tax alone, by kind: main / new")
    for kind in kinds:
        rows = [h for h in homes if h["kind"] == kind]
        print(f"{kind} ({len(rows)}):", "; ".join(f"{n} " + "/".join(str(sum(off(r[f"{h['id']}|{n}"], r[f"{h['id']}|alone"]) for h in rows)) for r in (main, new)) for n in names[1:]))
    moves = lambda n: sum(off(new[f"{h['id']}|{n}"] - main[f"{h['id']}|{n}"], new[f"{h['id']}|alone"] - main[f"{h['id']}|alone"]) for h in homes if any("dependent" in k for p in h["people"].values() for k in p))
    print("homes with a dependent entry of their own whose MOVE with a second household differs from their move alone:", {n: moves(n) for n in names[1:]})
    print("##### homes with a name: household | second household | main | 60586fc0ac | 4e638df49b | new | by law")
    for i, h in enumerate(K.named()):
        k = f"named {i}"
        print(f"{h['label']} | {h['neighbour']} | " + " | ".join(text(r[k]) for r in (main, first, old, new)) + f" | {text(h['law'])}")
    a, c = runs["main roles"], runs["new roles"]
    kind = {str(h["id"]): h for h in homes} | {f"n{i}": h for i, h in enumerate(K.named())}

    def open_joint(h):
        """A joint return with fewer than two adults who aren't dependents."""
        return "filing_status" in h["unit"] and sum(p["age"] >= 18 and not p.get("is_tax_unit_dependent") for p in h["people"].values()) < 2

    groups = {"joint return, fewer than two adults who aren't dependents": lambda h: open_joint(h), "living together entered": lambda h: "cohabitating_spouses" in h["unit"], "ordinary": lambda h: h["kind"] == "ordinary", "all": lambda h: True}
    print("##### role entries after the filling step: homes with a second household or alone")
    for title, test in groups.items():
        keys = [k for k in c if test(kind[k.split("|")[0]])]
        print(title + ":", len(keys), "requests; not main's in", sum(a[k][0] != c[k][0] for k in keys), "; the entry for living together changes a role in", sum(c[k][0] != c[k][1] for k in keys), "; the default inputs change a role in", sum(c[k][0] != c[k][2] for k in keys))
        if title.startswith("joint"):
            bad |= any(a[k][0] != c[k][0] for k in keys)
    bad |= any(c[k][0] != v for k in c for v in c[k][1:])
    bad |= places(K, runs["main states"], runs["new states"])
    print("##### further from main to new, at most 9 of each kind")
    seen = collections.Counter()
    for h in homes:
        for n in names:
            k = f"{h['id']}|{n}"
            if abs(new[k] - h["law"]) - abs(main[k] - h["law"]) > NEAR:
                seen[h["kind"]] += 1
                if seen[h["kind"]] <= 9:
                    print(f"{h['id']} {h['kind']} {h['year']} | {n} | {text(main[k])} | {text(old[k])} | {text(new[k])} | {text(h['law'])} | {words(h)}")
    print(dict(seen))
    print("##### ordinary homes that aren't at the hand rule, new commit: by entries, second household")
    away = collections.Counter()
    for h in ordinary:
        for n in names:
            k = f"{h['id']}|{n}"
            if off(new[k], h["law"]):
                away[h["gap"], n, "main the same" if not off(new[k], main[k]) else "main other"] += 1
                if sum(away.values()) <= 12:
                    print(f"{h['id']} {h['year']} {h['gap']} | {n} | {text(main[k])} | {text(new[k])} | {text(h['law'])} | {words(h)}")
    print(dict(away))
    wrong = [(k, v, new[k]) for k, v in single.items() if off(v, new[k])]
    print("##### one home for each run against shared runs:", len(single), "tried,", len(wrong), "differ", wrong[:5])
    return bad or bool(wrong)
