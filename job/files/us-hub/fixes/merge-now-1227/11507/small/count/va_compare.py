"""Main, the earlier commit, the earlier commit joined with main, the new commit and the law for each home: counts, everybody who ends further, and the homes with a name."""
import collections

NEAR = 0.5
DAYS = "va_ccsp_reimbursable_days"


def text(v):
    return v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def words(h):
    show = []
    for name, p in h["people"].items():
        rest = " ".join(f"{k.replace('va_ccsp_', '').replace('childcare_', '')}={v if not isinstance(v, dict) else 'by month'}" for k, v in p.items() if k not in ("age", "immigration_status"))
        show.append(f"{name} {p['age']} {rest}".strip())
    return h["place"] + (" enrolled" if h["enrolled"] else "") + f" bill {h['spm']['spm_unit_pre_subsidy_childcare_expenses']}: " + "; ".join(show)


def table(title, homes, a, b):
    c, big, rows = collections.Counter(), {"nearer": 0, "further": 0}, []
    for h in homes:
        i = str(h["id"])
        x, y, right = a[i][0], b[i][0], h["law"]
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before" if isinstance(x, str) else "stops now"] += 1
            rows.append((-1e9, h, x, y, right))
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
            c[side + " dollars"] += abs(gain)
            big[side] = max(big[side], abs(gain))
        if side != "nearer":
            rows.append((gain, h, x, y, right))
    print(f"{title}: " + ", ".join(f"{k} {v:,.0f}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}", flush=True)
    return rows


def show(homes, runs):
    wrong = False
    R = {t: runs[f"{t} plain"] for t in ("main", "old", "join", "new")}
    P = {t: runs[f"{t} pairs"] for t in ("main", "old", "join", "new")}
    drawn = [h for h in homes if h["kind"] == "random"]
    print("##### homes with a name: main / earlier commit / earlier joined with main / new / by law || earlier and new with other households before it", flush=True)
    for h in homes:
        if h["kind"] != "random":
            i = str(h["id"])
            print(f"{h['id']} | {h['year']} | {h['kind']} | " + " | ".join(text(R[t][i][0]) for t in R) + f" | {text(h['law'])} || {text(P['old'][i][0])} | {text(P['new'][i][0])}" + (" | the entries can't tell" if h["unsure"] else ""))
    steps = (("main to new", R["main"], R["new"]), ("main to the earlier commit", R["main"], R["old"]), ("earlier joined with main to new", R["join"], R["new"]),
             ("earlier commit to new", R["old"], R["new"]), ("WITH OTHER HOUSEHOLDS: earlier joined with main to new", P["join"], P["new"]), ("WITH OTHER HOUSEHOLDS: main to new", P["main"], P["new"]))
    lists = {}
    for title, a, b in steps:
        print(f"##### random homes, {title}", flush=True)
        lists[title] = table("all", drawn, a, b)
        table("without the homes whose entries can't tell", [h for h in drawn if not h["unsure"]], a, b)
        for year in (2025, 2026):
            table(str(year), [h for h in drawn if h["year"] == year], a, b)
        for note in sorted({h["note"] for h in drawn}):
            table("  " + note, [h for h in drawn if h["note"] == note], a, b)
    for title, rows in lists.items():
        print(f"##### random homes that end further or as far, {title}: {len(rows)}", flush=True)
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:25]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['note']} | {words(h)}")
    print("##### random homes that the new commit gets wrong", flush=True)
    miss = [h for h in drawn if isinstance(R["new"][str(h["id"])][0], str) or abs(R["new"][str(h["id"])][0] - h["law"]) > NEAR]
    print(len(miss), dict(collections.Counter(h["note"] for h in miss)))
    for h in miss[:25]:
        print(f"   main {text(R['main'][str(h['id'])][0])} | new {text(R['new'][str(h['id'])][0])} | law {text(h['law'])} | {h['year']} | {h['note']} | {words(h)}")
    print("##### homes without an entry of payable days: does the step from the earlier commit joined with main to the new one move anything (payment, SNAP, net income)?", flush=True)
    none = [h for h in homes if not any(DAYS in p for p in h["people"].values())]
    moved = [h for h in none if R["join"][str(h["id"])] != R["new"][str(h["id"])]]
    print(f"{len(none)} homes without the entry, {len(moved)} move", [(h["id"], h["kind"], R["join"][str(h["id"])], R["new"][str(h["id"])]) for h in moved[:20]])
    some = [h for h in homes if h not in none]
    moved = [h for h in some if R["join"][str(h["id"])] != R["new"][str(h["id"])]]
    print(f"{len(some)} homes with the entry, {len(moved)} move")
    wrong |= any(R["join"][str(h["id"])] != R["new"][str(h["id"])] for h in none)
    print("##### does another household change a result?", flush=True)
    for tree in R:
        moved = [h for h in homes if R[tree][str(h["id"])][0] != P[tree][str(h["id"])][0]]
        print(f"{tree}, a second household before each: {len(homes)} homes, {len(moved)} differ" + (f", largest {max(abs(R[tree][str(h['id'])][0] - P[tree][str(h['id'])][0]) for h in moved):,.2f}" if moved and not any(isinstance(x[str(h["id"])][0], str) for h in moved for x in (R[tree], P[tree])) else ""))
        for h in moved[:8]:
            print("   ", text(R[tree][str(h["id"])][0]), text(P[tree][str(h["id"])][0]), h["kind"], h["note"])
        wrong |= tree == "new" and bool(moved)
    for name in ("defaults", "single"):
        other = runs[f"new {name}"]
        moved = [h for h in homes if str(h["id"]) in other and other[str(h["id"])] != R["new"][str(h["id"])]]
        print(f"new, {name}: {len(other)} homes, {len(moved)} differ from the common run")
        for h in moved[:25]:
            print("   ", R["new"][str(h["id"])], other[str(h["id"])], h["kind"], h["note"])
        wrong |= bool(moved)
    single, duo, pairs = runs["new single"], runs["new duo"], collections.Counter()
    for h in homes:
        for other, value in duo.get(str(h["id"]), {}).items():
            pairs[other] += 1
            if value != single[str(h["id"])][0]:
                pairs[other + ": differ"] += 1
                print("    alone", text(single[str(h["id"])][0]), "| after", other, text(value), "|", h["kind"], h["note"])
                wrong = True
    print("new, alone and after one other household:", dict(pairs))
    return wrong
