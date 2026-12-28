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
