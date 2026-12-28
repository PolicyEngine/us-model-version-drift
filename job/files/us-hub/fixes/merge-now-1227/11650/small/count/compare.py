"""compare.py <folder of the three result files> <this folder>: main, the earlier commit (b50e7998dd joined with main) and the new commit against the rules worked out in homes.py."""
import collections, json, pathlib, sys

OUT, HERE = map(pathlib.Path, sys.argv[1:3])
sys.path.insert(0, str(HERE))
import homes as H  # noqa: E402

homes = H.all_homes()
R = {t: json.loads((OUT / f"{t}.json").read_text()) for t in ("main", "old", "new")}
NEAR, wrong = 0.5, []
text = lambda v: v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")
year = lambda t, h, mode="plain": R[t][mode][str(h["id"])][0]


def words(h):
    people = "; ".join(f"{a['role']} {a['age']}" + (f" wages {a['wages']}" if a["wages"] else "") + (f" {a['hours']} h" if a["hours"] else "") + (" own business" if a["own"] else "") + (f" benefits {a['pension']}" if a["pension"] else "") for a in h["adults"])
    return f"{h['year']} | {h['kind']} | {people} | children {h['kids']} | TANF {h['tanf']}" + (f" | support {h['support']}" if h["support"] else "") + (f" | care {h['care']}" if h["care"] else "")


def table(title, some, a, b, rows=None):
    c, big = collections.Counter(), collections.Counter()
    for h in some:
        x, y, right = year(a, h), year(b, h), h["law"]
        c["homes"] += 1
        if isinstance(x, str) or isinstance(y, str):
            c["stopped before"] += isinstance(x, str); c["stops now"] += isinstance(y, str); continue
        c["right before"] += abs(x - right) <= NEAR; c["right after"] += abs(y - right) <= NEAR
        if abs(x - y) <= NEAR: continue
        gain = abs(x - right) - abs(y - right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c["move"] += 1; c[side] += 1; c[side + " $"] += round(abs(gain)); big[side] = max(big[side], abs(gain))
        if rows is not None and side != "nearer": rows.append((gain, h))
    print(f"{title}: " + ", ".join(f"{k} {v:,}" for k, v in c.items()) + (f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}" if c["move"] else ""), flush=True)


print("##### homes with a name: main | earlier | new | by the rules | worked out by hand (main, earlier, new)")
for h in homes:
    if h["block"] == "named":
        got = [year(t, h) for t in R]
        ok = all(not isinstance(g, str) and abs(g - e) <= NEAR for g, e in zip(got, h["hand"], strict=True))
        print(("  " if ok else "##") + f" {h['year']} | {h['kind']} | " + " | ".join(map(text, got)) + f" | {text(h['law'])}" + (" (open)" if h["unsure"] else "") + ("" if ok else f" | HAND {h['hand']}"))
drawn = [h for h in homes if h["block"] != "named"]
for a, b in (("main", "new"), ("main", "old"), ("old", "new")):
    print(f"##### {len(drawn)} drawn homes, {a} to {b}")
    rows = []
    table("all", drawn, a, b, rows)
    table("without the homes whose entries leave the law open", [h for h in drawn if not h["unsure"]], a, b)
    for y in H.YEARS: table(str(y), [h for h in drawn if h["year"] == y], a, b)
    for block in ("ordinary", "recipients at work", "job starts"):
        table(block, [h for h in drawn if h["block"] == block], a, b)
        for kind in sorted({h["kind"] for h in drawn if h["block"] == block}): table("    " + kind, [h for h in drawn if h["block"] == block and h["kind"] == kind], a, b)
    print(f"further or as far, {a} to {b}: {len(rows)}")
    for gain, h in sorted(rows, key=lambda r: r[0])[:30]: print(f"  {gain:,.2f} | {text(year(a, h))} | {text(year(b, h))} | {text(h['law'])}" + (" (open)" if h["unsure"] else "") + f" | {words(h)}")
print("##### drawn homes that the new commit gets wrong, by kind")
miss = [h for h in drawn if isinstance(year("new", h), str) or abs(year("new", h) - h["law"]) > NEAR]
print(len(miss), dict(collections.Counter(h["kind"] + (" (open)" if h["unsure"] else "") for h in miss)))
seen = collections.Counter()
for h in miss:
    seen[h["kind"]] += 1
    if seen[h["kind"]] <= 5: print("  ", " | ".join(text(year(t, h)) for t in R), "|", text(h["law"]), "(open)" if h["unsure"] else "", "|", words(h))
print("##### does another household change a result? (whole year, January and April)")
for t in R:
    for mode in ("after", "before", "all"):
        moved = [h for h in homes if R[t]["plain"][str(h["id"])] != R[t][mode][str(h["id"])] and any(isinstance(x, str) or isinstance(y, str) or abs(x - y) > .02 for x, y in zip(R[t]["plain"][str(h["id"])], R[t][mode][str(h["id"])], strict=True))]
        print(f"{t}, {mode}: {len(homes)} homes, {len(moved)} differ", dict(collections.Counter(h["kind"] for h in moved)))
        for h in moved[:4]: print("     alone", R[t]["plain"][str(h["id"])], mode, R[t][mode][str(h["id"])], words(h))
        if t == "new" and moved: wrong.append(f"beside others ({mode})")
for mode in ("single", "single, one household before it", "defaults"):
    other = R["new"][mode]
    moved = [h for h in homes if str(h["id"]) in other and any(isinstance(x, str) or isinstance(y, str) or abs(x - y) > .02 for x, y in zip(other[str(h["id"])], R["new"]["plain"][str(h["id"])], strict=True))]
    print(f"new, {mode}: {len(other)} homes, {len(moved)} differ from the common run")
    for h in moved[:12]: print("    ", R["new"]["plain"][str(h["id"])], other[str(h["id"])], words(h))
    if moved: wrong.append(mode)
print("##### odd entries: [year, January, April] alone | after another household | before one")
for name in R["new"]["odd"]:
    print(name)
    for t in R: print("    ", t, " | ".join(str(x) for x in R[t]["odd"][name]))
print("##### years before the rule, and after: a parent of 35, a child of 8, $0 the year before, $10,800 now, TANF in both")
for y in R["new"]["old years"]: print(y, {t: R[t]["old years"][y] for t in R})
stops = {t: sum(isinstance(v[0], str) for mode in ("plain", "after", "before", "all") for v in R[t][mode].values()) for t in R}
print("stops:", stops)
if stops["new"] or stops["old"]: wrong.append("stops")
print("COMPARISON:", "LOOK AT " + ", ".join(wrong) if wrong else "no home differs beside another, no stop")
