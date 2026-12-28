"""Main, 52301e3b9c, the new commit, and the law: counts, everybody who ends further, and the homes with a name."""
import collections

WORDS = {"employment_income_before_lsr": "pay", "weekly_hours_worked_before_lsr": "hours", "weeks_worked": "weeks", "self_employment_income_before_lsr": "business", "ks_ccap_self_employment_gross_income": "gross", "ks_ccap_self_employment_expenses": "costs",
         "own_children_in_household": "children", "pre_subsidy_childcare_expenses": "bill"}
SKIP = ("age", "person_id", "childcare_hours_per_week")


def words(h):
    return f"{h['year']}: " + "; ".join(f"{n} {p['age']}" + (f" r{r}" if r else "") + (f" u{u}" if u else "") + "".join(f" {WORDS.get(k, k)}={v:g}" for k, v in p.items() if k not in SKIP and v) for (n, p), r, u in zip(h["people"].items(), h["returns"], h["units"]))


def table(title, homes, a, b, quiet=False):
    c, near, far = collections.Counter(), [], []
    for h in homes:
        x, y = a[str(h["id"])], b[str(h["id"])]
        if isinstance(x, str) or isinstance(y, str):
            c["stops"] += 1
            continue
        p, q, law = x["aid"], y["aid"], h["law"]
        c["at the law before"] += abs(p - law) < 0.5
        c["at the law now"] += abs(q - law) < 0.5
        gain = abs(p - law) - abs(q - law)
        if gain > 0.5:
            near.append((gain, h, p, q, law))
        elif gain < -0.5:
            far.append((gain, h, p, q, law))
        elif abs(p - q) >= 0.5:
            c["moved, as far as before"] += 1
    if not quiet:
        print(f"{title}: {len(homes)} homes, " + ", ".join(f"{k} {v}" for k, v in c.items()) + f" | nearer {len(near)} homes ${sum(r[0] for r in near):,.0f}, largest {max((r[0] for r in near), default=0):,.0f} | further {len(far)} homes ${-sum(r[0] for r in far):,.0f}, largest {-min((r[0] for r in far), default=0):,.0f}", flush=True)
    return near, far


def show(homes, runs):
    main, old, new = (runs[f"{t} plain"] for t in ("main", "old", "new"))
    drawn = [h for h in homes if h["kind"] != "named"]
    ordinary = [h for h in drawn if h["ordinary"]]
    rare = [h for h in drawn if not h["ordinary"]]
    get = lambda r, h: r[str(h["id"])] if isinstance(r[str(h["id"])], str) else f"{r[str(h['id'])]['aid']:,.0f}"
    val = lambda r, h: r[str(h["id"])]["aid"] if isinstance(r[str(h["id"])], dict) else float("nan")
    print("##### homes with a name: main / 52301e3b9c / new / by law", flush=True)
    for h in homes:
        if h["kind"] == "named":
            print(f"{h['note']} | {get(main, h)} / {get(old, h)} / {get(new, h)} / {h['law']:,}" + ("" if abs(val(new, h) - h["law"]) < 0.5 else " <-- not the law"), flush=True)
    blank = [h for h in ordinary if h["weeks_blank"]]
    for title, some in (("ordinary homes", ordinary), ("  weeks blank", blank), ("  weeks entered", [h for h in ordinary if not h["weeks_blank"]]), ("  hours blank", [h for h in ordinary if h["hours_blank"]]), ("  2025", [h for h in ordinary if h["year"] == 2025]), ("  2026", [h for h in ordinary if h["year"] == 2026]), ("rarer homes", rare), ("all drawn homes", drawn)):
        print(f"##### {title}")
        table("  main to 52301e3b9c", some, main, old)
        table("  main to new", some, main, new)
        table("  52301e3b9c to new", some, old, new)
    for title, some in (("ordinary", ordinary), ("rarer", rare)):
        print(f"##### {title} homes by kind", flush=True)
        for kind in dict.fromkeys(h["kind"] for h in some):
            these = [h for h in some if h["kind"] == kind]
            table(f"{kind}: main to 52301e3b9c", these, main, old)
            table(f"{kind}: main to new", these, main, new)
            notes = sorted({h["note"] for h in these})
            if 1 < len(notes) < 9:
                for note in notes:
                    table(f"    {note}: main to new", [h for h in these if h["note"] == note], main, new)
    right = lambda r, h: abs(val(r, h) - h["law"]) < 0.5
    for title, some in (("ordinary", ordinary), ("rarer", rare)):
        lost = [h for h in some if right(main, h) and not right(new, h)]
        lost_old = [h for h in some if right(main, h) and not right(old, h)]
        print(f"##### {title}: main right and 52301e3b9c wrong {len(lost_old)}, main right and new wrong {len(lost)}")
        for k, v in collections.Counter((h["kind"], h["note"]) for h in lost).most_common():
            print("  ", v, *k, sep=" | ")
        for h in lost[:40]:
            print(f"   {get(main, h)} / {get(old, h)} / {get(new, h)} / {h['law']:,} | {words(h)}")
        near, _ = table("  52301e3b9c nearer than main", some, main, old, True)
        back = [r[1] for r in near if abs(val(main, r[1]) - val(new, r[1])) < 0.5]
        print(f"##### {title}: 52301e3b9c brought {len(near)} nearer; {len(back)} of them go back to main's result")
        for k, v in collections.Counter((h["kind"], h["note"], "weeks blank" if h["weeks_blank"] else "weeks entered") for h in back).most_common():
            print("  ", v, *k, sep=" | ")
        _, far = table("  52301e3b9c further than main", some, main, old, True)
        healed = [r[1] for r in far if abs(val(main, r[1]) - val(new, r[1])) < 0.5]
        print(f"##### {title}: 52301e3b9c took {len(far)} further; {len(healed)} of them are back at main's result")
        near, far = table("  once more, main to new", some, main, new)
        print(f"##### {title}: further than main, row by row: main | 52301e3b9c | new | by law")
        for k, v in collections.Counter((h["kind"], h["note"], "weeks blank" if h["weeks_blank"] else "weeks entered") for _, h, *_ in far).most_common():
            print("  ", v, *k, sep=" | ")
        for gain, h, p, q, law in sorted(far, key=lambda r: r[0])[:60]:
            print(f"   {p:,.0f} | {get(old, h)} | {q:,.0f} | {law:,} | {h['kind']}, {h['note']} | {words(h)}")
        print(f"##### {title}: nearer than main, by kind")
        for k, v in collections.Counter((h["kind"], h["note"], "weeks blank" if h["weeks_blank"] else "weeks entered") for _, h, *_ in near).most_common(30):
            print("  ", v, *k, sep=" | ")
    print("##### ordinary homes off the law with the new commit, by kind; below the law / above it", flush=True)
    c = collections.defaultdict(lambda: [0, 0])
    for h in ordinary:
        if not right(new, h):
            c[h["kind"], h["note"], "hours blank" if h["hours_blank"] else "", "weeks blank" if h["weeks_blank"] else ""][val(new, h) > h["law"]] += 1
    for k, v in sorted(c.items(), key=lambda kv: -sum(kv[1])):
        print("  ", *k, v, sep=" | ")
    shown = 0
    for h in ordinary:  # full-time wages with everything entered should be at the law
        if not right(new, h) and h["kind"] in ("one parent, wages", "two parents, both with wages") and not h["hours_blank"] and shown < 25:
            shown += 1
            print(f"   {get(main, h)} | {get(old, h)} | {get(new, h)} | {h['law']:,} | {h['kind']} | {words(h)}")
    print("##### does another household, a default or a run alone change a result?", flush=True)
    bad = False
    for title, one, two in (("main, another home before it", main, runs["main pairs"]), ("52301e3b9c, another home before it", old, runs["old pairs"]), ("new, another home before it", new, runs["new pairs"]), ("new, defaults entered", new, runs["new defaults"]), ("new, alone in a run", new, runs["new single"])):
        moved = [h for h in homes if str(h["id"]) in two and one[str(h["id"])] != two[str(h["id"])]]
        print(f"{title}: {len(two)} homes, {len(moved)} differ", dict(collections.Counter(h["kind"] for h in moved)))
        for h in moved[:12]:
            print("   ", one[str(h["id"])], two[str(h["id"])], h["law"], h["kind"], h["note"], words(h))
        bad |= title.startswith("new") and bool(moved)
    stops = {t: sum(isinstance(v, str) for v in r.values()) for t, r in runs.items()}
    print("stops:", stops, [v for r in runs.values() for v in r.values() if isinstance(v, str)][:3])
    return bad or any(stops.values())
