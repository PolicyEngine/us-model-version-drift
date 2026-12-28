"""Main, ea4bb686d1, the first repair alone, both repairs, the wider helper, and the law; prints counts, everybody who ends further, and the homes with a name."""
import collections

WORDS = {"employment_income_before_lsr": "pay", "weekly_hours_worked_before_lsr": "hours", "social_security_retirement": "ss", "pre_subsidy_care_expenses": "adult care", "va_tanf_dependent_care_payer_id": "payer", "va_tanf_dependent_care_expenses": "bill",
         "va_tanf_dependent_care_monthly_hours": "month hours", "own_children_in_household": "children", "is_incapable_of_self_care": "incapacitated", "is_full_time_college_student": "student"}
val = lambda v: next(iter(v.values())) if isinstance(v, dict) else v


def words(h):
    return f"{h['year']} group {h['group']} care {h['care']:g}: " + "; ".join(f"{n} {p['age']}" + (f" r{r}" if r else "") + "".join(f" {WORDS.get(k, k)}={val(v):g}" for k, v in p.items() if k not in ("age", "person_id")) for (n, p), r in zip(h["people"].items(), h["returns"])) + f" | true bills {h['bills']}"


def table(title, homes, a, b, quiet=False):
    c, near, far = collections.Counter(), [], []
    for h in homes:
        x, y = a[str(h["id"])], b[str(h["id"])]
        if isinstance(x, str) or isinstance(y, str):
            c["stops"] += 1
            continue
        p, q, law = x["tanf"], y["tanf"], h["law"]
        c["at the law before"] += abs(p - law) < 0.5
        c["at the law now"] += abs(q - law) < 0.5
        gain = abs(p - law) - abs(q - law)
        if abs(p - q) >= 0.5:
            (near if gain > 0.5 else far if gain < -0.5 else c.__setitem__("moved, as far as before", c["moved, as far as before"] + 1) or []).append((gain, h, p, q, law))
    if not quiet:
        print(f"{title}: {len(homes)} homes, " + ", ".join(f"{k} {v}" for k, v in c.items()) + f" | nearer {len(near)} homes ${sum(r[0] for r in near):,.0f}, largest {max((r[0] for r in near), default=0):,.0f} | further {len(far)} homes ${-sum(r[0] for r in far):,.0f}, largest {-min((r[0] for r in far), default=0):,.0f}", flush=True)
    return near, far


def show(homes, runs):
    main, old, first, new, wide = (runs[f"{t} plain"] for t in ("main", "old", "first", "new", "wide"))
    drawn = [h for h in homes if h["kind"] != "named"]
    ordinary = [h for h in drawn if h["ordinary"]]
    rare = [h for h in drawn if not h["ordinary"]]
    get = lambda r, h, n="tanf": r[str(h["id"])] if isinstance(r[str(h["id"])], str) else f"{r[str(h['id'])][n]:,.0f}"
    print("##### homes with a name: main / ea4bb686d1 / first repair / both / wider helper / by law | care in January main, ea4bb686d1, both | snap main, both", flush=True)
    for h in homes:
        if h["kind"] == "named":
            print(f"{h['note']} | {' / '.join(get(r, h) for r in (main, old, first, new, wide))} / {h['law']:,}" + ("" if get(new, h) == f"{h['law']:,.0f}" else " <-- not the law") + f" | {' '.join(str(r[str(h['id'])]['january']) if isinstance(r[str(h['id'])], dict) else 'STOP' for r in (main, old, new))} | {get(main, h, 'snap')} {get(new, h, 'snap')}", flush=True)
    for title, some in (("ordinary homes", ordinary), ("rare homes", rare), ("all drawn homes", drawn)):
        print(f"##### {title}")
        table("  main to ea4bb686d1", some, main, old)
        table("  main to both repairs", some, main, new)
        table("  ea4bb686d1 to the first repair", some, old, first)
        table("  first repair to both", some, first, new)
        table("  ea4bb686d1 to both", some, old, new)
        table("  both to the wider helper", some, new, wide)
    print("##### main to both repairs, by kind", flush=True)
    for kind in dict.fromkeys(h["kind"] for h in drawn):
        some = [h for h in drawn if h["kind"] == kind]
        table(kind, some, main, new)
        for note in sorted({h["note"] for h in some}):
            if len({h["note"] for h in some}) > 1:
                table(f"    {note}", [h for h in some if h["note"] == note], main, new)
    print("##### ordinary homes without a relative in the home", flush=True)
    table("  main to both", [h for h in ordinary if not h["relative"]], main, new)
    table("  with a relative, main to both", [h for h in ordinary if h["relative"]], main, new)
    print("##### what each repair moves (any of care, grant, SNAP)", flush=True)
    same = lambda a, b, h: a[str(h["id"])] == b[str(h["id"])]
    for title, a, b in (("ea4bb686d1 to the first repair", old, first), ("first repair to both", first, new), ("both to the wider helper", new, wide)):
        moved = [h for h in homes if not same(a, b, h)]
        print(f"{title}: {len(moved)} of {len(homes)} homes move;", dict(collections.Counter(h["kind"] for h in moved)))
        for h in moved[:70]:
            print(f"   {get(a, h)} -> {get(b, h)}, by law {h['law']:,} | {h['kind']}, {h['note']} | {words(h)}")
    near, far = table("all drawn, main to both, once more", drawn, main, new)
    print("##### further than main, by kind", flush=True)
    for k, v in collections.Counter((h["kind"], h["note"], "the entries can't tell" if len(h["lawful"]) > 1 else "relative outside the unit" if h["relative"] else "-") for _, h, *_ in far).most_common():
        print(v, *k, sep=" | ")
    print("##### further than main, row by row: main | ea4bb686d1 | both | by law (every lawful amount the entries allow)", flush=True)
    for gain, h, p, q, law in sorted(far, key=lambda r: r[0])[:200]:
        print(f"{p:,.0f} | {get(old, h)} | {q:,.0f} | {law:,} {h['lawful'] if len(h['lawful']) > 1 else ''} | {h['kind']}, {h['note']} | {words(h)}")
    print("##### not at the law with both repairs, by kind; below the law / above it", flush=True)
    c = collections.defaultdict(lambda: [0, 0])
    for h in drawn:
        r = new[str(h["id"])]
        if isinstance(r, dict) and abs(r["tanf"] - h["law"]) >= 0.5:
            c[h["kind"], h["note"]][r["tanf"] > h["law"]] += 1
    for k, v in sorted(c.items(), key=lambda kv: -sum(kv[1])):
        print(*k, v, sep=" | ")
    shown = 0
    for h in ordinary:  # ordinary homes that stay off the law although nothing is uncertain
        r = new[str(h["id"])]
        if isinstance(r, dict) and abs(r["tanf"] - h["law"]) >= 0.5 and len(h["lawful"]) == 1 and not h["relative"] and "left out" not in h["kind"] and shown < 25:
            shown += 1
            print(f"   {get(main, h)} | {get(new, h)} | {h['law']:,} | {h['kind']}, {h['note']} | {words(h)}")
    print("##### does another household, a default or a run alone change a result?", flush=True)
    bad = False
    for title, one, two in (("main, another home before it", main, runs["main pairs"]), ("ea4bb686d1, another home before it", old, runs["old pairs"]), ("first repair, another home before it", first, runs["first pairs"]), ("both, another home before it", new, runs["new pairs"]),
                            ("both, defaults entered", new, runs["new defaults"]), ("ea4bb686d1, alone in a run", old, runs["old single"]), ("both, alone in a run", new, runs["new single"])):
        part = lambda r: r if isinstance(r, str) else {k: r[k] for k in ("care", "january", "tanf")}
        moved = [h for h in homes if str(h["id"]) in two and part(one[str(h["id"])]) != part(two[str(h["id"])])]
        print(f"{title}: {len(two)} homes, {len(moved)} differ", dict(collections.Counter(h["kind"] for h in moved)))
        for h in moved[:12]:
            print("   ", part(one[str(h["id"])]), part(two[str(h["id"])]), h["law"], h["kind"], h["note"], words(h))
        bad |= title.startswith("both") and bool(moved)
    a, b = runs["old single"], runs["new single"]
    moved = [h for h in homes if str(h["id"]) in a and a[str(h["id"])] != b[str(h["id"])]]
    print(f"each home alone, ea4bb686d1 against both: {len(a)} homes, {len(moved)} move:", dict(collections.Counter(h["kind"] for h in moved)))
    stops = {t: sum(isinstance(v, str) for v in r.values()) for t, r in runs.items()}
    print("stops:", stops, [v for v in new.values() if isinstance(v, str)][:2])
    return bad or any(stops.values())
