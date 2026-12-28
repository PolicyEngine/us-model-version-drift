"""Main, 8294e15fb9, 8294e15fb9 joined with today's main, and the law, person by person; prints the counts, everybody who ends further, and the homes with a name."""
import collections

AMOUNT = {2025: 8779.57, 2026: 9231.18}
yes = lambda v: "yes" if v else "no"


def words(h, people=None):
    return "; ".join(f"{n} {p['age']} " + " ".join(f"{k}={v}" for k, v in p.items() if k != "age") for n, p in (people or h["people"]).items())


def rows(homes, a, b):
    for h in homes:
        if h["law"] is None:
            continue
        x, y = a[str(h["id"])], b[str(h["id"])]
        if isinstance(x, str) or isinstance(y, str):
            yield h, -1, x, y, None
            continue
        for i, right in enumerate(h["law"]):
            p, q = x["medicaid"][i], y["medicaid"][i]
            law = (p or q or AMOUNT.get(h["year"], 0)) if right else 0
            yield h, i, p, q, law


def table(title, homes, a, b):
    c, near, far, moved = collections.Counter(), [], [], set()
    for h, i, p, q, law in rows(homes, a, b):
        if i < 0:
            c["stops"] += 1
            continue
        c["persons"] += 1
        c["right before"] += abs(p - law) < 0.5
        c["right now"] += abs(q - law) < 0.5
        if abs(p - q) < 0.5:
            continue
        moved.add(h["id"])
        gain = abs(p - law) - abs(q - law)
        (near if gain > 0.5 else far).append((gain, h, i, p, q, law))
    print(f"{title}: homes {len({h['id'] for h in homes})}, " + ", ".join(f"{k} {v}" for k, v in c.items()) + f" | homes that move {len(moved)} | nearer {len(near)} persons ${sum(r[0] for r in near):,.2f}, largest {max((r[0] for r in near), default=0):,.2f} | further {len(far)} persons ${-sum(r[0] for r in far):,.2f}, largest {-min((r[0] for r in far), default=0):,.2f} | to yes {sum(r[4] > r[3] for r in near + far)}, to no {sum(r[4] < r[3] for r in near + far)}", flush=True)
    return near, far


def show(homes, runs):
    main, old, new = (runs[f"{t} plain"] for t in ("main", "old", "new"))
    couples = [h for h in homes if h["kind"] == "couple"]
    print("##### homes with a name: main / 8294e15fb9 / joined / by law, each person; category in main and joined; SSI and supplement joined", flush=True)
    wrong = []
    for h in homes:
        if h["kind"] != "named":
            continue
        i = str(h["id"])
        got = [r if isinstance(r, str) else " ".join(f"{v:,.2f}" for v in r["medicaid"]) for r in (main[i], old[i], new[i])]
        same = isinstance(new[i], dict) and isinstance(main[i], dict) and (new[i]["ssi"], new[i]["pa_ssp"]) == (main[i]["ssi"], main[i]["pa_ssp"])
        law = "not asked" if h["law"] is None else " ".join(yes(v) for v in h["law"])
        right = h["law"] is None or isinstance(new[i], str) or [v > 0 for v in new[i]["medicaid"]] == [bool(v) for v in h["law"]]
        if not right:
            wrong.append(h["note"])
        cats = "" if isinstance(new[i], str) or isinstance(main[i], str) else f"{'/'.join(main[i]['medicaid_category'])} | {'/'.join(new[i]['medicaid_category'])} | ssi {new[i]['ssi']} ssp {new[i]['pa_ssp']}" + ("" if same else " SSI OR SUPPLEMENT DIFFER FROM MAIN")
        print(f"{h['note']} | {h['year']} | {got[0]} | {got[1]} | {got[2]} | {law}" + ("" if right else " <-- not the law") + (" (entries can't tell)" if h["unsure"] else "") + f" | {cats}")
    print("named homes where the joined commit isn't the law:", wrong)

    print("##### couples, main to joined", flush=True)
    near, far = table("all", couples, main, new)
    table("both entered or known (nobody for whom the entries can't tell)", [h for h in couples if not any(h["unsure"])], main, new)
    table("the entries can't tell for at least one spouse", [h for h in couples if any(h["unsure"])], main, new)
    ordinary = [h for h in couples if not h["costs"] and h["when"] in ("before the year", "no move") and h["style"] != "wage"]
    table("ordinary: lived there before the year or at home, no medical costs, no wages", ordinary, main, new)
    for name in ("when", "note", "style", "entered", "costs", "year"):
        for value in sorted({h[name] for h in couples}, key=str):
            table(f"  {name} = {value}", [h for h in couples if h[name] == value], main, new)
    for entered in (True, False):
        for when in ("before the year", "January", "mid-year"):
            table(f"  {when}, month before {'entered' if entered else 'not entered'}", [h for h in couples if h["when"] == when and h["entered"] == entered], main, new)
    print("##### couples, main to 8294e15fb9 on its own main; 8294e15fb9 to joined", flush=True)
    table("all", couples, main, old)
    table("all, step of today's main", couples, old, new)
    kinds = collections.Counter()
    for gain, h, i, p, q, law in far:
        kinds[(h["note"], h["when"], "month before entered" if h["entered"] else "month before not entered", "costs" if h["costs"] else "no costs", "can't tell" if h["unsure"][i] else "SURE", ["first", "second"][i], f"{'yes' if p else 'no'} to {'yes' if q else 'no'}")] += 1
    print(f"##### further, by kind ({len(far)})", flush=True)
    for k, v in kinds.most_common():
        print(v, *k, sep=" | ")
    print("##### further, row by row: main | joined | by law | person | home", flush=True)
    for gain, h, i, p, q, law in sorted(far, key=lambda r: r[0])[:200]:
        print(f"{p:,.2f} | {q:,.2f} | {law:,.2f} | {['first', 'second'][i]} | {'cannot tell' if h['unsure'][i] else 'SURE'} | {h['year']} | {h['note']}, {h['when']} | {words(h)}")
    print("##### still not the law on the joined commit where the entries can tell", flush=True)
    c = collections.Counter()
    shown = 0
    for h, i, p, q, law in rows(couples, main, new):
        if i >= 0 and abs(q - law) >= 0.5 and not h["unsure"][i]:
            c["the same as main" if abs(p - q) < 0.5 else "moved"] += 1
            shown += 1
            if shown <= 60:
                print(f"{p:,.2f} | {q:,.2f} | {law:,.2f} | {['first', 'second'][i]} | {h['year']} | {h['note']}, {h['when']} | {new[str(h['id'])]['medicaid_category'][i]} | {words(h)}")
    print(dict(c))

    print("##### with everything that is true entered, main to joined", flush=True)
    a, b = runs["main settled"], runs["new settled"]
    near, far2 = table("all couples", couples, a, b)
    table("all couples but those with costs and a move in the year (nothing says who owes)", [h for h in couples if not (h["costs"] and h["when"] in ("January", "mid-year"))], a, b)
    for gain, h, i, p, q, law in sorted(far2, key=lambda r: r[0])[:60]:
        print(f"{p:,.2f} | {q:,.2f} | {law:,.2f} | {['first', 'second'][i]} | {h['year']} | {h['note']}, {h['when']} | {words(h, h['true'])}")
    fixed = collections.Counter()
    for gain, h, i, p, q, law in far:
        v = b[str(h["id"])]
        fixed["settled by the entry" if isinstance(v, dict) and abs(v["medicaid"][i] - law) < 0.5 else "NOT settled"] += 1
    print("the rows that end further, once the truth is entered:", dict(fixed))

    print("##### what else moves, main to joined", flush=True)
    for kind in ("couple", "single", "other", "named"):
        some = [h for h in homes if h["kind"] == kind]
        c = collections.Counter()
        for h in some:
            x, y = main[str(h["id"])], new[str(h["id"])]
            if isinstance(x, str) or isinstance(y, str):
                c["stops"] += 1
                continue
            for name in ("medicaid", "ssi", "pa_ssp", "msp_cost", "part_d_lis", "aca_ptc"):
                u, v = (x[name], y[name]) if isinstance(x[name], list) else ([x[name]], [y[name]])
                for p, q in zip(u, v):
                    if abs(p - q) >= 0.5:
                        c[name] += 1
                        c[name + " net $"] += round(q - p, 2)
                        c[name + " largest"] = max(c[name + " largest"], abs(q - p))
        print(kind, len(some), "homes:", {k: round(v, 2) for k, v in c.items()} or "nothing moves")
    calm = [h for h in homes if h["kind"] in ("single", "other") or (h["kind"] == "couple" and h["note"] in ("no care home", "both in domiciliary care"))]
    print("homes that must not move (alone, no care home, both in domiciliary care):", len(calm), "move:", [h["id"] for h in calm if main[str(h["id"])] != new[str(h["id"])]][:20])
    table("single people against the law", [h for h in homes if h["kind"] == "single"], main, new)

    print("##### does another household, a default or a run alone change a result?", flush=True)
    bad = False
    for title, one, two in (("main beside a second household", main, runs["main pairs"]), ("joined beside a second household", new, runs["new pairs"]), ("joined with the defaults entered", new, runs["new defaults"]), ("joined, alone in a run", new, runs["new single"])):
        moved = [h for h in homes if str(h["id"]) in two and one[str(h["id"])] != two[str(h["id"])]]
        print(f"{title}: {len(two)} homes, {len(moved)} differ")
        for h in moved[:12]:
            print("   ", one[str(h["id"])], two[str(h["id"])], h["note"], words(h))
        bad |= title.startswith("joined") and bool(moved)
    return bad
