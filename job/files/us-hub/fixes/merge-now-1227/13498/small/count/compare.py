"""Main, the earlier commit and the new one against the law: counts by kind and by the second household, who ends further, and the homes with a name."""
import collections

NEAR = 0.5
text = lambda v: v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def words(h):
    show = [f"{n} {p['age']} " + " ".join(f"{k}={v}" for k, v in p.items() if k != "age") for n, p in h["people"].items()]
    return "; ".join(show) + (f" | {h['unit']}" if h["unit"] else "")


def step(rows):
    """rows: (law, before, after)."""
    c, big = collections.Counter(homes=0, move=0, nearer=0, further=0), {"nearer": 0.0, "further": 0.0}
    for right, x, y in rows:
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stops"] += 1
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
            big[side] = max(big[side], abs(gain))
    return ", ".join(f"{k} {v:,}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}"


def places(K, main, old, new):
    """Federal and state income tax in named states."""
    rows = [(i, h, n, f"{i}|{n}") for i, (h, near) in enumerate(K.state_homes()) for n in near]
    stops = [k for r in (main, old, new) for k, v in r.items() if isinstance(v, str)]
    print("##### states:", len(rows), "results for each version; stops", len(stops), [r[k] for r in (main, old, new) for k in stops[:2] if k in r][:3])
    if stops:
        return True
    off = lambda x, y: abs(x - y) > NEAR
    groups = collections.defaultdict(list)
    for i, h, n, k in rows:
        groups[h["kind"].split(":")[0], h["state"] if not h["kind"].startswith("51") else "all 51", h["year"]].append((i, h, n, k))
    print("kind | state | year | results | federal: new not main | state: new not main | earlier not main | state tax $0 or less where main has some: earlier | new")
    bad = False
    for (kind, state, year), g in groups.items():
        c = [len(g), sum(off(new[k][0], main[k][0]) for *_, k in g), sum(off(new[k][1], main[k][1]) for *_, k in g), sum(off(old[k][1], main[k][1]) for *_, k in g),
             sum(old[k][1] <= 0 < main[k][1] for *_, k in g), sum(new[k][1] <= 0 < main[k][1] for *_, k in g)]
        print(kind, "|", state, "|", year, "|", " | ".join(map(str, c)))
        bad |= kind == "together" and bool(c[1] or c[2])
    print("##### new state tax $0 or less where main has some, at most 25")
    lost = [(h, n, k) for _, h, n, k in rows if new[k][1] <= 0 < main[k][1]]
    print(len(lost))
    for h, n, k in lost[:25]:
        print(h["kind"], h["state"], h["year"], "|", n, "|", main[k], old[k], new[k], "|", words(h))
    print("##### the homes that the reading named: older, younger | state | second household | federal and state tax: main | earlier | new | with head and spouse entries")
    for i, h, n, k in rows:
        if h["kind"] == "together: named":
            p = h["people"]
            print(f"{p['a']['age']} with {p['a']['employment_income']:,}, {p['t']['age']} with {p['t'].get('employment_income', 0):,} | {h['state']} {h['year']} | {n} | " + " | ".join("/".join(text(v) for v in r[k]) for r in (main, old, new)) + " | " + "/".join(text(v) for v in new[f"{i + 1}|{n}"]))
    print("##### joint return with a dependent adult against the same home with every role entered: state | second household | results | state tax: main at it | new at it | nearer | further | $0 or less where the entered home pays: main | new")
    table = collections.defaultdict(collections.Counter)
    for i, h, n, k in rows:
        if h["kind"].split(" ", 1)[-1 if h["kind"].startswith("51 ") else 0].startswith("joint") or h["kind"].startswith("joint"):
            if "entered" in h["kind"]:
                continue
            right, x, y = new[f"{i + 1}|{n}"][1], main[k][1], new[k][1]
            label = "all 51" if h["kind"].startswith("51 ") else f"{h['state']} {h['year']}"
            c = table[h["kind"].removeprefix("51 "), label, n]
            c["n"] += 1
            c["a"] += not off(x, right)
            c["b"] += not off(y, right)
            gain = abs(x - right) - abs(y - right)
            c["nearer"] += gain > NEAR
            c["further"] += gain < -NEAR
            c["z"] += x <= 0 < right
            c["w"] += y <= 0 < right
            if label == "all 51" and y <= 0 < right:
                c["states " + h["state"]] += 1
    gaps = collections.defaultdict(list)
    for i, h, n, k in rows:
        if h["kind"] in ("51 joint: spouse", "joint: spouse"):
            gaps[h["state"], h["year"], n == "alone"].append((new[f"{i + 1}|{n}"][1], main[k][1], new[k][1]))
    print("##### joint return, spouse of 16 or 17: state tax above (+) or below (-) the same home with both spouses entered, lowest to highest: state | main | new (all second households); homes at $0 where the entered home pays are left out")
    for state in sorted({(s, y) for s, y, _ in gaps}):
        both = [v for one in (True, False) for v in gaps[*state, one] if not v[2] <= 0 < v[0]]
        span = lambda j: f"{min(v[j] - v[0] for v in both):+,.2f} to {max(v[j] - v[0] for v in both):+,.2f}"
        print(*state, "|", span(1), "|", span(2), "| nearer", sum(abs(v[1] - v[0]) - abs(v[2] - v[0]) > NEAR for v in both), "further", sum(abs(v[2] - v[0]) - abs(v[1] - v[0]) > NEAR for v in both), "of", len(both))
    for (kind, label, n), c in table.items():
        print(kind, "|", label, "|", n, "|", " | ".join(str(c[x]) for x in ("n", "a", "b", "nearer", "further", "z", "w")), "|", " ".join(sorted(x[7:] for x in c if x.startswith("states "))))
    return bad


def show(K, runs):
    homes, bad = K.all_homes(), False
    main, old, new, single = runs["main all"], runs["old all"], runs["new all"], runs["new single"]
    stops = {n: sum(isinstance(v, str) for v in r.values()) for n, r in runs.items()}
    print("##### calculations that stop:", stops, next((v for r in runs.values() for v in r.values() if isinstance(v, str)), ""))
    bad |= any(stops.values())
    print("##### homes with a name: household | second household | main | earlier | new | by law")
    for i, h in enumerate(K.named()):
        k = f"named {i}"
        print(f"{h['label']} | {h['neighbour']} | {text(main[k])} | {text(old[k])} | {text(new[k])} | {text(h['law'])}")
    kinds = list(dict.fromkeys(h["kind"] for h in homes))
    names = list(K.NEIGHBOURS)
    for title, a, b in (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new)):
        print(f"##### {title}: every home alone and with each of seven second households")
        every = [(h["law"], a[f"{h['id']}|{n}"], b[f"{h['id']}|{n}"]) for h in homes for n in names]
        print("ALL:", step(every))
        for kind in kinds:
            print(f"{kind}:", step([(h["law"], a[f"{h['id']}|{n}"], b[f"{h['id']}|{n}"]) for h in homes if h["kind"] == kind for n in names]))
        print("-- by second household")
        for n in names:
            print(f"{n}: ordinary", step([(h["law"], a[f"{h['id']}|{n}"], b[f"{h['id']}|{n}"]) for h in homes if h["kind"] == "ordinary"]))
            print(f"{n}: the kinds", step([(h["law"], a[f"{h['id']}|{n}"], b[f"{h['id']}|{n}"]) for h in homes if h["kind"] != "ordinary"]))
    print("##### homes whose tax with a second household differs from their tax alone, by kind: main / earlier / new")
    for kind in kinds:
        rows = [h for h in homes if h["kind"] == kind]
        print(f"{kind} ({len(rows)}):", "; ".join(f"{n} " + "/".join(str(sum(r[f"{h['id']}|{n}"] != r[f"{h['id']}|alone"] for h in rows)) for r in (main, old, new)) for n in names[1:]))
    print("##### living together: main / earlier / new, homes where the new amount isn't main's")
    for n in names:
        rows = [h for h in homes if h["kind"].startswith("together")]
        print(n, "earlier", sum(abs(old[f"{h['id']}|{n}"] - main[f"{h['id']}|{n}"]) > NEAR for h in rows), "new", sum(abs(new[f"{h['id']}|{n}"] - main[f"{h['id']}|{n}"]) > NEAR for h in rows), "tax of $0 or less: main", sum(main[f"{h['id']}|{n}"] <= 0 for h in rows), "earlier", sum(old[f"{h['id']}|{n}"] <= 0 for h in rows), "new", sum(new[f"{h['id']}|{n}"] <= 0 for h in rows))
    bad |= places(K, *(runs[f"{t} states"] for t in ("main", "old", "new")))
    a, b, c = (runs[f"{t} roles"] for t in ("main", "old", "new"))
    ended = {str(h["id"]) for h in homes if h.get("ended")}
    for title, keys in (("no pay that ended", [k for k in c if k.split("|")[0] not in ended]), ("also a child whose pay ended", [k for k in c if k.split("|")[0] in ended])):
        print("##### what the filling step gives for homes that live together,", title + ":", len(keys), "requests; new differs from main in", sum(a[k][0] != c[k][0] for k in keys), "| earlier differs from main in", sum(a[k][0] != b[k][0] for k in keys), "| new with the entry differs from new without it in", sum(c[k][0] != c[k][1] for k in keys))
    bad |= any((a[k][0] != c[k][0] and k.split("|")[0] not in ended) or c[k][0] != c[k][1] for k in c)
    print("##### further from main to new, at most 8 of each kind")
    seen = collections.Counter()
    for h in homes:
        for n in names:
            k = f"{h['id']}|{n}"
            loss = abs(new[k] - h["law"]) - abs(main[k] - h["law"])
            if loss > NEAR:
                seen[h["kind"]] += 1
                if seen[h["kind"]] <= 8:
                    print(f"{h['id']} {h['kind']} {h['year']} | {n} | {text(main[k])} | {text(old[k])} | {text(new[k])} | {text(h['law'])} | {words(h)}")
    print("##### ordinary homes that aren't at the hand rule, new commit")
    off = collections.Counter()
    for h in homes:
        if h["kind"] == "ordinary":
            for n in names:
                k = f"{h['id']}|{n}"
                if abs(new[k] - h["law"]) > NEAR:
                    off[h["gap"], n, "main the same" if abs(new[k] - main[k]) <= NEAR else "main other"] += 1
                    if sum(off.values()) <= 12:
                        print(f"{h['id']} {h['year']} {h['gap']} | {n} | {text(main[k])} | {text(new[k])} | {text(h['law'])} | {words(h)}")
    print(dict(off))
    wrong = [(k, v, new[k]) for k, v in single.items() if v != new[k]]
    print("##### one home for each run against shared runs:", len(single), "tried,", len(wrong), "differ", wrong[:5])
    return bad or bool(wrong)
