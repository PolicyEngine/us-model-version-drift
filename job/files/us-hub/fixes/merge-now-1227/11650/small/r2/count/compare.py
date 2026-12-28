"""compare.py <folder of the three result files> <this folder>: main, 0f05ae3e26 ("old") and the new commit, each joined with main, against the hand rule in homes.py."""
import collections, json, pathlib, sys

OUT, HERE = map(pathlib.Path, sys.argv[1:3])
sys.path.insert(0, str(HERE))
import homes as H  # noqa: E402

homes = H.all_homes()
R = {t: json.loads((OUT / f"{t}.json").read_text()) for t in ("main", "old", "new")}
NEAR, look = 0.5, []
text = lambda v: v if isinstance(v, str) else f"{v:,.2f}".removesuffix(".00")
year = lambda t, h, mode="alone": R[t][mode][str(h["id"])][0]
stop = lambda *v: any(isinstance(x, str) for x in v)


def words(h):
    people = "; ".join(f"{'grandparent' if a['grand'] else 'adult'} {a['age']}" + (f" wages {a['wages']}" if a["wages"] else "") + f" {a['hours']} h" + (" own business" if a["own"] else "") + (" by month too" if a["months"] else "") for a in h["adults"])
    return f"{h['year']} | {h['kind']} | {people} | children {h['kids']} | TANF {h['tanf']} {h['how']}" + (f" | support {h['support']}" if h["support"] else "") + (f" | care {h['bill']} on {h['bill_on']}" if h["bill"] else "")


def table(title, some, a, b, mode="alone", rows=None):
    c, big = collections.Counter(), collections.Counter()
    for h in some:
        x, y, right = year(a, h, mode), year(b, h, mode), h["law"]
        c["homes"] += 1
        if stop(x, y): c["stopped before"] += stop(x); c["stops now"] += stop(y); continue
        c["right before"] += abs(x - right) <= NEAR; c["right after"] += abs(y - right) <= NEAR
        if abs(x - y) <= NEAR: continue
        gain = abs(x - right) - abs(y - right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c["move"] += 1; c[side] += 1; c[side + " $"] += round(abs(gain)); big[side] = max(big[side], abs(gain))
        if rows is not None and side != "nearer": rows.append((gain, x, y, h))
    print(f"{title}: " + ", ".join(f"{k} {v:,}" for k, v in c.items()) + (f", largest nearer {big['nearer']:,.2f}, largest further {big['further']:,.2f}" if c["move"] else ""), flush=True)


def moved(t, mode, some=homes):
    """Homes whose year, January or April isn't the same as alone."""
    return [h for h in some if str(h["id"]) in R[t][mode] and any(stop(x, y) or abs(x - y) > .02 for x, y in zip(R[t]["alone"][str(h["id"])], R[t][mode][str(h["id"])], strict=True))]


print("##### homes with a name, alone: main | 0f05ae3e26 | new | by the rules")
for h in homes:
    if h["block"] == "named": print(f"  {h['year']} | {h['kind']} | " + " | ".join(text(year(t, h)) for t in R) + f" | {text(h['law'])}" + (" (open)" if h["unclear"] else ""))
drawn = [h for h in homes if h["block"] != "named"]
clear = [h for h in drawn if not h["unclear"]]
for a, b in (("main", "new"), ("main", "old"), ("old", "new")):
    print(f"##### {len(drawn)} drawn homes, alone, {a} to {b}")
    rows = []
    table("all", drawn, a, b, rows=rows)
    table("without the homes whose entries leave the law open", clear, a, b)
    for block in ("ordinary", "at work", "both years"):
        table(block, [h for h in drawn if h["block"] == block], a, b)
        for kind in sorted({h["kind"] for h in drawn if h["block"] == block}): table("    " + kind, [h for h in drawn if h["block"] == block and h["kind"] == kind], a, b)
    for gain, x, y, h in sorted(rows, key=lambda r: r[0])[:25]: print(f"  {gain:,.2f} | {text(x)} | {text(y)} | {text(h['law'])}" + (" (open)" if h["unclear"] else "") + f" | {words(h)}")
    if (a, b) == ("main", "new") and any(r[0] < -NEAR for r in rows): look.append("further alone")
print("##### drawn homes that the new commit gets wrong, by kind")
miss = [h for h in drawn if stop(year("new", h)) or abs(year("new", h) - h["law"]) > NEAR]
print(len(miss), "of", len(drawn), "| on main", sum(stop(year("main", h)) or abs(year("main", h) - h["law"]) > NEAR for h in drawn), dict(collections.Counter(h["kind"] + (" (open)" if h["unclear"] else "") for h in miss)))
seen = collections.Counter()
for h in miss:
    seen[h["kind"]] += 1
    if seen[h["kind"]] <= 3: print("  ", " | ".join(text(year(t, h)) for t in R), "|", text(h["law"]), "(open)" if h["unclear"] else "", "|", words(h))
print("##### each home after a second household that enters ...")
for mode in H.NEIGHBOURS:
    print(f"--- {mode}")
    for t in R:
        some = moved(t, mode)
        print(f"  {t}: {len(some)} of {len(homes)} homes differ from alone", dict(collections.Counter(h["kind"] if h["block"] != "named" else "named" for h in some)))
        if t == "new":
            for h in some[:6]: print("       alone", R[t]["alone"][str(h["id"])], "here", R[t][mode][str(h["id"])], "| main alone and here", year("main", h), year("main", h, mode), "|", h["law"], "|", words(h))
    for b in ("old", "new"):
        rows = []
        table(f"  drawn homes here, main to {b}", drawn, "main", b, mode, rows)
        for gain, x, y, h in sorted(rows, key=lambda r: r[0])[:6]:
            if gain < -NEAR: print(f"       further {gain:,.2f} | {text(x)} | {text(y)} | {text(h['law'])}" + (" (open)" if h["unclear"] else "") + f" | {words(h)}")
print("##### homes with a name, 2026, after a second household, where a version differs from alone: main | 0f05ae3e26 | new | by the rules")
for h in homes:
    if h["block"] == "named" and h["year"] == 2026:
        for mode in H.NEIGHBOURS:
            if any(abs(year(t, h, mode) - year(t, h)) > .02 for t in R if not stop(year(t, h, mode), year(t, h))): print(f"  {h['kind']} | after: {mode} | " + " | ".join(text(year(t, h, mode)) for t in R) + f" | {text(h['law'])}")
for t in R:
    bad = [(m, h["kind"]) for h in homes for m in H.NEIGHBOURS if str(h["id"]) in R[t]["before: " + m] and R[t]["before: " + m][str(h["id"])] != R[t][m][str(h["id"])]]
    print(f"{t}: the home first instead of second: {len(bad)} differ", bad[:5])
    if t == "new" and bad: look.append("order")
    for mode in ("single", "defaults"):
        some = moved(t, mode)
        print(f"{t}, {mode}: {len(R[t][mode])} homes, {len(some)} differ from the common run")
        for h in some[:5]: print("    ", R[t]["alone"][str(h["id"])], R[t][mode][str(h["id"])], words(h))
        if t == "new" and some: look.append(mode)
print("##### entries of one family that contradict each other: [year, January, April]")
for name in R["new"]["odd"]: print(" ", name, {t: R[t]["odd"][name] for t in R})
stops = {t: sum(stop(v[0]) for mode in R[t] for v in R[t][mode].values()) for t in R}
print("stops:", stops)
if stops["new"]: look.append("stops")
print("COMPARISON:", "LOOK AT " + ", ".join(look) if look else "nobody further alone, no stop, the order and the website's defaults change nothing")
