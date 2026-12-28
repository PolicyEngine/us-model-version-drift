"""Main, the earlier commit, the new commit and the law for each home."""
import collections

NEAR = 0.02


def text(v):
    return v[:120] if isinstance(v, str) else " ".join(f"{x:,.2f}".removesuffix(".00") for x in v)


def distance(v, h):
    names = ("ny_eitc", "ny_supplemental_eitc", "nyc_eitc") if h["state"] == "NY" else ("me_529_plan_subtraction",)
    return sum(abs(v[names.index(k)] - x) for k, x in h["law"].items())


def differ(a, b):
    return a != b if isinstance(a, str) or isinstance(b, str) else max(abs(x - y) for x, y in zip(a, b, strict=True)) > NEAR / 4


def table(title, homes, a, b):
    c, big, rows = collections.Counter(homes=len(homes)), {"nearer": 0, "further": 0}, []
    for h in homes:
        x, y = a[h["id"]], b[h["id"]]
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before" if isinstance(x, str) else "stops now"] += 1
            continue
        before, after = distance(x, h), distance(y, h)
        c["right before"] += before <= NEAR
        c["right after"] += after <= NEAR
        if not differ(x, y):
            continue
        gain = before - after
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c["move"] += 1
        c[side] += 1
        if side in big:
            big[side] = max(big[side], abs(gain))
        if side != "nearer":
            rows.append((gain, h, x, y))
    print(f"{title}: " + ", ".join(f"{k} {v}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong, left = [], 200
    by = {t: collections.defaultdict(dict) for t in runs}
    for t, found in runs.items():
        for key, v in found.items():
            way, i = key.rsplit("|", 1)
            by[t][way][int(i)] = v
    by = {t: {way: dict(v) for way, v in w.items()} for t, w in by.items()}
    by["main"]["alone"] = {}
    at = {h["id"]: h for h in homes}
    print("##### homes with a name (New York: state credit, supplement, city credit, state tax): main / earlier / new / by law", flush=True)
    ways = list(by["new"])
    for h in homes:
        if h["kind"] == "named":
            print(f"{h['id']} {h['text']} | by law {({k: round(x, 2) for k, x in h['law'].items()})}")
            for way in ways:
                if h["id"] in by["new"][way]:
                    print(f"   {way}: " + " / ".join(text(by[t][way][h["id"]]) if h["id"] in by[t][way] else "-" for t in ("main", "old", "new")))
    kinds = [k for k in dict.fromkeys(h["kind"] for h in homes) if k != "named"]
    for way in [w for w in ways if w != "alone"]:
        for title, a, b in (("main to new", "main", "new"), ("main to earlier", "main", "old"), ("earlier to new", "old", "new")):
            print(f"##### {way}, {title}", flush=True)
            for kind in kinds:
                drawn = [h for h in homes if h["kind"] == kind and h["id"] in by["new"][way]]
                for year in sorted({h["year"] for h in drawn}):
                    rows = table(f"  {kind}, {year}", [h for h in drawn if h["year"] == year], by[a][way], by[b][way])
                    for gain, h, x, y in sorted(rows, key=lambda q: q[0])[: min(left, 6)] if title != "main to earlier" else []:
                        left -= 1
                        print(f"    ROW {h['id']} | {gain:,.2f} | {text(x)} | {text(y)} | {({k: round(q, 2) for k, q in h['law'].items()})} | {h['text']}")
    print("##### right at the new commit? homes that stay wrong together", flush=True)
    for kind in kinds:
        off = [h for h in homes if h["kind"] == kind and (isinstance(by["new"]["together"][h["id"]], str) or distance(by["new"]["together"][h["id"]], h) > NEAR)]
        if off:
            print(f"  {len(off)} {kind}", *[f"\n    {h['id']} {text(by['new']['together'][h['id']])} | {({k: round(q, 2) for k, q in h['law'].items()})} | {h['text']}" for h in off[:4]])
    print("##### alone, earlier to new: does anything move?", flush=True)
    moved = [i for i in by["new"]["alone"] if differ(by["old"]["alone"][i], by["new"]["alone"][i])]
    print(f"{len(by['new']['alone'])} homes, each in a calculation of its own; {len(moved)} move:", dict(collections.Counter(at[i]["kind"] for i in moved)))
    for i in moved[:40]:
        print(f"    {i} {at[i]['kind']} | {text(by['old']['alone'][i])} | {text(by['new']['alone'][i])} | {({k: round(q, 2) for k, q in at[i]['law'].items()})} | {at[i]['text']}")
    wrong += [f"moves alone: {at[i]['kind']}" for i in moved if not at[i]["entry"]]
    print("##### does another household change a result? The three credits (New York) or the subtraction (Maine)", flush=True)
    credits = lambda v, h: v if isinstance(v, str) else v[: 3 if h["state"] == "NY" else 1]
    for t in ("main", "old", "new"):
        for way in [w for w in by[t] if w != "together" and by[t][w]]:
            tally = collections.Counter()
            for i, v in by[t][way].items():
                h = at[i]
                group = "with care above 5,000" if h["addition"] else h["state"] + " without it" if h["state"] == "NY" else "Maine"
                tally[group + " homes"] += 1
                if differ(credits(v, h), credits(by[t]["together"][i], h)):
                    tally[group + " differ"] += 1
                    if h["entry"]:
                        tally["of them with an entry of their own"] += 1
                    if t == "new" and (h["addition"] and not h["entry"] or differ(credits(v, h), credits(by["main"][way].get(i, v), h))):
                        wrong.append(f"{way}: {h['kind']}")
                        if left:
                            left -= 1
                            print(f"    PAIR {i} {way} | together {text(by[t]['together'][i])} | {text(v)} | {h['text']}")
            print(f"{t}, {way}: {dict(tally)}")
    stops = [v for r in runs.values() for v in r.values() if isinstance(v, str)]
    print("stops:", len(stops), *sorted(set(stops))[:5])
    print("not as expected:", dict(collections.Counter(wrong)))
    return bool(wrong or stops)
