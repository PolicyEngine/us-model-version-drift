"""Main, the earlier commit, the new commit and the hand rule for each home; prints the counts, everybody who ends further, and the homes with a name."""
import collections

NEAR, RIGHT = 0.5, 12.01  # the fee is rounded to the dollar on every tree and down by law: at most $12 a year


def text(v):
    return v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def words(h):
    show = []
    for name, p in h["people"].items():
        rest = " ".join(f"{k}={v}" for k, v in p.items() if k not in ("age", "person_id", "parent_1_id", "parent_2_id"))
        show.append(f"{name} {p['age']} {rest}".strip())
    return "; ".join(show) + f" | unit bill {h['spm'].get('spm_unit_pre_subsidy_childcare_expenses', 'blank')} | true costs a month {[k['cost'] for k in h['kids']]} | {h['county'][:4]}"


def table(title, homes, a, b):
    c, big, rows = collections.Counter(), {"nearer": 0, "further": 0}, []
    for h in homes:
        x, y, right = a[str(h["id"])], b[str(h["id"])], h["law"]
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before" if isinstance(x, str) else "stops now"] += 1
            continue
        c["right before"] += abs(x - right) <= RIGHT
        c["right after"] += abs(y - right) <= RIGHT
        c["right before, not after"] += abs(x - right) <= RIGHT < abs(y - right)
        if abs(x - y) <= NEAR:
            continue
        gain = abs(x - right) - abs(y - right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c["move"] += 1
        c[side] += 1
        if side in big:
            c[side + " dollars"] += abs(gain)
            big[side] = max(big[side], abs(gain))
        if side != "nearer":
            rows.append((gain, h, x, y, right))
    print(f"{title}: " + ", ".join(f"{k} {v:,.0f}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong = False
    main, old, new = runs["main plain"], runs["old plain"], runs["new plain"]
    drawn = [h for h in homes if h["kind"] == "random"]
    extra = [h for h in homes if h["kind"] == "drawn"]
    print("##### the 1,069 homes of the first count: 08741e97f8 against the new commit", flush=True)
    moved = [h for h in homes if h["group"] == "first" and old[str(h["id"])] != new[str(h["id"])]]
    print(sum(h["group"] == "first" for h in homes), "homes,", len(moved), "moved")
    for h in moved[:30]:
        print("   ", text(main[str(h["id"])]), text(old[str(h["id"])]), text(new[str(h["id"])]), text(h["law"]), h["kind"], h["note"], words(h))
    wrong |= bool(moved)
    print("##### homes with a name: main / earlier / new / by law", flush=True)
    for h in homes:
        if h["kind"] not in ("random", "drawn"):
            i = str(h["id"])
            miss = h["want"] is not None and (isinstance(new[i], str) or abs(new[i] - h["want"]) > 0.05)
            wrong |= miss
            print(f"{h['id']} | {h['kind'] if h['kind'] != 'named' else h['group'] + ': ' + h['note']} | {text(main[i])} | {text(old[i])} | {text(new[i])} | {text(h['law'])}" + (" | the entries can't tell" if h["unsure"] or not h["tells"] else "") + (f" | EXPECTED {text(h['want'])}" if miss else ""))
    lists = {}
    for title, a, b in (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new)):
        print(f"##### homes of the repairs, drawn at random, {title}", flush=True)
        for group in "abc":
            some = [h for h in extra if h["group"] == group]
            table(f"{group}, all", some, a, b)
            table(f"{group}, only homes whose entries tell the facts", [h for h in some if not h["unsure"] and h["tells"]], a, b)
            for note in sorted({h["note"] for h in some}):
                table("  " + note, [h for h in some if h["note"] == note], a, b)
        rows = table("a to c together", extra, a, b)
        print(f"further or as far, {title}: {len(rows)}")
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:60]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['note']} | {words(h)}")
    for title, a, b in (("main to new", main, new), ("earlier to new", old, new)):
        print(f"##### all 1,400 random homes, {title}", flush=True)
        table("all", drawn + extra, a, b)
    for title, a, b in (("main to new", main, new), ("main to earlier", main, old), ("earlier to new", old, new)):
        print(f"##### random homes, {title}", flush=True)
        lists[title] = table("all", drawn, a, b)
        table("only homes whose entries tell the facts", [h for h in drawn if not h["unsure"] and h["tells"]], a, b)
        table("only homes with one bill whose owner the entries can't tell", [h for h in drawn if not h["tells"]], a, b)
        for year in (2025, 2026):
            table(str(year), [h for h in drawn if h["year"] == year], a, b)
        for way in ("unit", "child", "both", "part"):
            table(f"bill entered: {way}", [h for h in drawn if h["bill"] == way], a, b)
        for note, _ in collections.Counter(h["note"] for h in drawn).most_common():
            table("  " + note, [h for h in drawn if h["note"] == note], a, b)
    for title, rows in lists.items():
        print(f"##### random homes that end further or as far, {title}: {len(rows)}", flush=True)
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:30]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['note']} | {words(h)}")
    print("##### random homes whose entries tell the facts and that the new commit gets wrong", flush=True)
    off = [h for h in drawn if not h["unsure"] and h["tells"] and (isinstance(new[str(h["id"])], str) or abs(new[str(h["id"])] - h["law"]) > RIGHT)]
    print(len(off), collections.Counter(h["note"] for h in off))
    for h in off[:30]:
        print("   ", text(main[str(h["id"])]), text(old[str(h["id"])]), text(new[str(h["id"])]), text(h["law"]), h["year"], h["note"], words(h))
    print("##### does another household change a result?", flush=True)
    for tree in ("main", "old", "new"):
        a, b = runs[f"{tree} plain"], runs[f"{tree} pairs"]
        moved = [h for h in homes if a[str(h["id"])] != b[str(h["id"])]]
        print(f"{tree}, a second household before each: {len(homes)} homes, {len(moved)} differ")
        for h in moved[:12]:
            print("   ", text(a[str(h["id"])]), text(b[str(h["id"])]), h["kind"], h["note"])
        wrong |= tree == "new" and bool(moved)
    for name in ("defaults", "single"):
        other = runs[f"new {name}"]
        moved = [h for h in homes if str(h["id"]) in other and other[str(h["id"])] != new[str(h["id"])]]
        print(f"new, {name}: {len(other)} homes, {len(moved)} differ from the common run")
        for h in moved[:25]:
            print("   ", text(new[str(h["id"])]), text(other[str(h["id"])]), h["kind"], h["note"])
        wrong |= bool(moved)
    single, duo, pairs = runs["new single"], runs["new duo"], collections.Counter()
    for h in homes:
        for other, value in duo.get(str(h["id"]), {}).items():
            pairs[other] += 1
            if value != single[str(h["id"])]:
                pairs[other + ": differ"] += 1
                wrong = True
                print("    alone", text(single[str(h["id"])]), "| after", other, text(value), "|", h["kind"], h["note"])
    print("new, alone and after one other household:", dict(pairs))
    return wrong
