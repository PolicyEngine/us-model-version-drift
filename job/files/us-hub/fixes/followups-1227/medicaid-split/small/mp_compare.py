"""Before (the starting commit) and now (the commit) against the hand rule."""
import collections

import mp_homes as H
import mp_law

SHOW = 200
AMOUNTS = ("household size", "household income", "parent group", "Medicaid and CHIP", "premium tax credit")


def show(homes, runs):
    before, now = runs["before"], runs["now"]
    get = lambda run, h, style, n, var: run[f"h{h['id']}_{H.STYLES.index(style)}_{n}|{var}"]
    bad = []
    # 1. the same results with every default entered, and alone
    for name in [n for n in ("defaults", "alone") if n in runs]:
        off = [k for k, v in runs[name].items() if abs(v - now[k]) > 0.011]
        print(f"{name}: {len(runs[name])} results, {len(off)} differ from the run of all homes together", off[:12])
        bad += [name] if off else []
    # 2. by law
    rows = []
    checks = collections.Counter()
    known = collections.Counter()
    for h in homes:
        for style in H.STYLES:
            files = [bool(get(now, h, style, i, "medicaid_expects_to_file")) for i in range(len(h["returns"]))]
            if files != [bool(get(before, h, style, i, "medicaid_expects_to_file")) for i in range(len(h["returns"]))]:
                checks["expects to file moved"] += 1
            law = mp_law.Law(h, files)
            for n in h["people"]:
                if n in law.dep:
                    checks["must file: same as the hand rule" if law.required(n) == bool(get(now, h, style, n, "medicaid_person_is_required_to_file")) else "must file: other than the hand rule"] += 1
            group = h["state"] == "MT" or (h["state"], h["year"]) == ("HI", 2016)
            lawful = {
                "household size": {n: law.size(n) for n in h["people"]},
                "household income": {n: law.income(n) for n in h["people"]},
                "parent group": {n: float(law.group(n)) for n in h["people"]} if group else {},
            }
            model = lambda run, what: {
                "household size": lambda: {n: get(run, h, style, n, "medicaid_household_size") for n in h["people"]},
                "household income": lambda: {n: get(run, h, style, n, "medicaid_household_income") for n in h["people"]},
                "parent group": lambda: {n: get(run, h, style, n, "is_parent_for_medicaid_nfc") for n in h["people"]} if group else {},
            }[what]()
            if style == "ids":
                # With the parents named, is everything lawful? Then this way's dollars are the lawful dollars.
                known[h["id"]] = all(abs(model(now, w)[n] - x) < 0.02 for w in lawful for n, x in lawful[w].items())
                checks["parents named: lawful size, income and group" if known[h["id"]] else "parents named: something not lawful"] += 1
            for what in AMOUNTS[:3]:
                if lawful[what]:
                    rows.append((h, style, what, model(before, what), model(now, what), lawful[what]))
            if known[h["id"]]:
                dollars = lambda run, s: {n: get(run, h, s, n, "medicaid") + get(run, h, s, n, "chip") for n in h["people"]}
                rows.append((h, style, AMOUNTS[3], dollars(before, style), dollars(now, style), dollars(now, "ids")))
                ptc = lambda run, s: {f"return {i}": get(run, h, s, i, "aca_ptc") for i in range(len(h["returns"]))}
                rows.append((h, style, AMOUNTS[4], ptc(before, style), ptc(now, style), ptc(now, "ids")))
    print("checks:", dict(checks))
    # 3. the table
    table = collections.defaultdict(lambda: collections.Counter())
    largest = collections.defaultdict(float)
    further, nearer, wrong_now = [], [], []
    for h, style, what, b, a, l in rows:
        tol = 0.5 if what in AMOUNTS[3:] else 0.02
        db, da = (sum(abs(x[n] - l[n]) for n in l) for x in (b, a))
        moved = any(abs(a[n] - b[n]) > tol for n in l)
        chosen = h["kind"].startswith("chosen")
        which = "others" if h["kind"].startswith("others") else "random"
        if db <= tol < da:
            wrong_now.append((h, style, what))
        for key in ([("chosen", "", what, style)] if chosen else [(which, "all", what, style), (which, "all", what, "any"), (which, h["kind"], what, style), (which, h["kind"], what, "any")]):
            t = table[key]
            t["homes"] += 1
            t["right before"] += db <= tol
            t["right now"] += da <= tol
            t["moved"] += moved
            t["right before, wrong now"] += db <= tol < da
            if da < db - tol:
                t["nearer"] += 1
                t["nearer by"] += db - da
                largest[key, "nearer"] = max(largest[key, "nearer"], db - da)
            elif da > db + tol:
                t["further"] += 1
                t["further by"] += da - db
                largest[key, "further"] = max(largest[key, "further"], da - db)
            elif moved:
                t["moved, as far"] += 1
        if da > db + tol:
            further.append((h, style, what, b, a, l))
        elif da < db - tol:
            nearer.append((da - db, h, style, what, b, a, l))
    cols = ("homes", "right before", "right now", "moved", "nearer", "further", "moved, as far", "right before, wrong now", "nearer by", "further by")
    print("TABLE set | kind | result | entered | " + " | ".join(cols) + " | largest nearer | largest further")
    for key in sorted(table):
        t = table[key]
        if key[1] in ("", "all") or t["moved"] or t["right now"] != t["homes"]:
            print("ROW", " | ".join(map(str, key)), "|", " | ".join(f"{t[c]:,.0f}" for c in cols), "|", f"{largest[key, 'nearer']:,.2f} | {largest[key, 'further']:,.2f}")
    people = lambda h: "; ".join(f"{n} {c['age']} ${c['wages']:,}" + (f"+{c['interest']}" if c["interest"] else "") + (" undoc" if c["undocumented"] else "") + (f" of {'+'.join(c['parents'])}" if c["parents"] else "") for n, c in h["people"].items())
    returns = lambda h: " / ".join("+".join(t["filers"]) + "<" + "+".join(t["dependents"]) for t in h["returns"])
    short = lambda d: ",".join(f"{n}={x:,.0f}" for n, x in d.items())
    print(f"FURTHER {len(further)} results; by kind, result and way of entering:")
    for k, n in collections.Counter((h["kind"], what, style) for h, style, what, *_ in further).most_common():
        print("  ", n, k)
    seen = collections.Counter()
    printed = 0
    for h, style, what, b, a, l in further:
        seen[h["kind"], what, style] += 1
        if seen[h["kind"], what, style] <= 3 and printed < SHOW:
            printed += 1
            print(f"  F h{h['id']} {h['kind']} {h['state']} {h['year']} [{style}] {what}: before {short(b)} now {short(a)} law {short(l)} || {people(h)} || {returns(h)}")
    print("RIGHT BEFORE, WRONG NOW:", len(wrong_now), {str(k): n for k, n in collections.Counter((h["kind"], what, style) for h, style, what in wrong_now).most_common()})
    print("  homes:", sorted({(h["id"], h["kind"]) for h, *_ in wrong_now}))
    print("NEARER, the largest for each result:")
    for what in AMOUNTS:
        for d, h, style, _, b, a, l in sorted((x for x in nearer if x[3] == what and not x[1]["kind"].startswith("chosen")), key=lambda x: x[0])[:2]:
            print(f"  N h{h['id']} {h['kind']} {h['state']} {h['year']} [{style}] {what}: before {short(b)} now {short(a)} law {short(l)} || {people(h)} || {returns(h)}")
    print("CHOSEN homes:")
    for h, style, what, b, a, l in rows:
        if h["kind"].startswith("chosen") and (what in ("household income", "household size", "parent group") or b != a) and what != ("parent group" if h["people"].get("A") else "household income"):
            print(f"  C {h['kind'][8:]} [{style}] {what}: before {short(b)} | now {short(a)} | law {short(l)}")
    print("STILL WRONG, unmoved or moved, random homes, by kind (first two each):")
    seen = collections.Counter()
    for h, style, what, b, a, l in rows:
        da = sum(abs(a[n] - l[n]) for n in l)
        if da > 0.5 and what in AMOUNTS[:3] and not h["kind"].startswith("chosen"):
            seen[h["kind"], what, style] += 1
            if seen[h["kind"], what, style] <= 1:
                print(f"  W h{h['id']} {h['kind']} {h['state']} {h['year']} [{style}] {what}: before {short(b)} now {short(a)} law {short(l)} || {people(h)} || {returns(h)}")
    for k, n in sorted(seen.items()):
        print("  still wrong", n, k)
    # 4. how many people gain or lose Medicaid
    c = collections.Counter()
    for h in homes:
        if h["kind"].startswith(("chosen", "others")):
            continue
        for style in H.STYLES:
            for n in h["people"]:
                x, y, z = (bool(get(run, h, s, n, "is_medicaid_eligible")) for run, s in ((before, style), (now, style), (now, "ids")))
                if x != y:
                    c[(style, "gain" if y else "lose", "as with the parents named" if y == z else "other than with the parents named")] += 1
    print("PEOPLE whose Medicaid eligibility moves:", {str(k): v for k, v in sorted(c.items())})
    return bad
