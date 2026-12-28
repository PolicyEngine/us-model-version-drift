"""Main, the earlier commit joined with main, the new commit and the law for each home: counts, everybody who ends further, and the homes with a name."""
import collections

import vt_law as L

NEAR = 0.5
DRAWN = ("random", "near")


def text(v):
    return v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")


def words(h):
    support = "/".join(text(s) for s in dict.fromkeys(h["support"])) if any(h["support"]) else "0"
    gap = L.month(h, 1)[1]
    return (f"{h['place']} rent {h['rent']} wages {'+'.join(str(w) for w in h['wages'])} pension {h['pension']} interest {h['interest']} support {support} kids {h['kids']}"
            f" difference in January {float(gap):.4f}" + (f" entry {h['form']}" if h["form"] else ""))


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
    trees = ("main", "old", "new")
    R = {t: runs[f"{t} plain"] for t in trees}
    P = {t: runs[f"{t} pairs"] for t in trees}
    drawn, close = [h for h in homes if h["kind"] == "random"], [h for h in homes if h["kind"] == "near"]
    print("##### homes with a name: main / earlier commit joined with main / new / by law || the same three with other households before them", flush=True)
    for h in homes:
        if h["kind"] not in DRAWN:
            i = str(h["id"])
            print(f"{h['id']} | {h['year']} | {h['kind']} | " + " | ".join(text(R[t][i][0]) for t in trees) + f" | {text(h['law'])} || " + " | ".join(text(P[t][i][0]) for t in trees) + (" | the entries can't tell" if h["unsure"] else ""))
            if R["old"][i] != R["new"][i]:
                print("      TANF, SNAP, net income, Head Start months: ", R["old"][i][1:], R["new"][i][1:])
    steps = (("main to new", R["main"], R["new"]), ("earlier to new", R["old"], R["new"]),
             ("WITH OTHER HOUSEHOLDS: main to earlier", P["main"], P["old"]), ("WITH OTHER HOUSEHOLDS: main to new", P["main"], P["new"]), ("WITH OTHER HOUSEHOLDS: earlier to new", P["old"], P["new"]))
    lists = {}
    for title, a, b in steps:
        for label, some in (("random homes", drawn), ("homes near the minimum", close)):
            print(f"##### {label}, {title}", flush=True)
            lists[f"{label}, {title}"] = table("all", some, a, b)
            for year in (2025, 2026):
                table(str(year), [h for h in some if h["year"] == year], a, b)
            table("with wages", [h for h in some if any(h["wages"])], a, b)
            for note in sorted({h["note"] for h in some}):
                table("  " + note, [h for h in some if h["note"] == note], a, b)
    for title, rows in lists.items():
        print(f"##### further or as far, {title}: {len(rows)}", flush=True)
        for gain, h, x, y, right in sorted(rows, key=lambda r: r[0])[:20]:
            print(f"{gain:,.2f} | {text(x)} | {text(y)} | {text(right)} | {h['year']} | {h['note']} | {words(h)}")
    print("##### drawn homes that the new commit gets wrong", flush=True)
    miss = [h for h in drawn + close if isinstance(R["new"][str(h["id"])][0], str) or abs(R["new"][str(h["id"])][0] - h["law"]) > NEAR]
    print(len(miss), dict(collections.Counter(h["note"] for h in miss)))
    for h in miss[:40]:
        print(f"   main {text(R['main'][str(h['id'])][0])} | earlier {text(R['old'][str(h['id'])][0])} | new {text(R['new'][str(h['id'])][0])} | law {text(h['law'])} | {h['year']} | {h['note']} | {words(h)}")
    print("##### homes without an entry of the parent share: does the step from the earlier commit to the new one move anything (grant, TANF, SNAP, net income, Head Start months)?", flush=True)
    none = [h for h in homes if h["form"] in (None, "default")]
    moved = [h for h in none if R["old"][str(h["id"])] != R["new"][str(h["id"])]]
    print(f"{len(none)} homes without the entry, {len(moved)} move", [(h["id"], h["kind"], R["old"][str(h["id"])], R["new"][str(h["id"])]) for h in moved[:20]])
    some = [h for h in homes if h not in none]
    moved = [h for h in some if R["old"][str(h["id"])] != R["new"][str(h["id"])]]
    print(f"{len(some)} homes with the entry, {len(moved)} move", [(h["id"], h["kind"], h["form"], R["old"][str(h["id"])][0], R["new"][str(h["id"])][0]) for h in moved[:20]])
    wrong |= any(R["old"][str(h["id"])] != R["new"][str(h["id"])] for h in none)
    print("##### does another household change a result?", flush=True)
    for tree in trees:
        moved = [h for h in homes if R[tree][str(h["id"])] != P[tree][str(h["id"])]]
        big = max([abs(R[tree][str(h["id"])][0] - P[tree][str(h["id"])][0]) for h in moved if not isinstance(R[tree][str(h["id"])][0], str) and not isinstance(P[tree][str(h["id"])][0], str)], default=0)
        print(f"{tree}, a second household before each: {len(homes)} homes, {len(moved)} differ, largest grant {big:,.2f}")
        for h in moved[:12]:
            print("   ", R[tree][str(h["id"])], P[tree][str(h["id"])], h["kind"], h["note"])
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
