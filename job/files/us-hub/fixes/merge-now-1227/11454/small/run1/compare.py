"""compare.py <folder with the results> <folder with homes.py>: nearer and further than on main and than at 095419a2ac, by kind, with the largest amount. A home counts as moved from 50 cents a year on."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes as H
NAMES = ("main", "before", "first", "now"); R = {n: json.load(open(f"{sys.argv[1]}/w1-{n}.json")) for n in NAMES}; rows = []; bad = 0
for y in (2025, 2026):
    for i, h in enumerate(H.homes(y)): rows.append({**h, "year": y, "i": i, **{n: R[n][str(y)]["together"][f"h{i}"] for n in R}, **{"in " + n: round(R[n][str(y)]["income"][f"h{i}"] - R["main"][str(y)]["income"][f"h{i}"], 2) for n in R}})
def off(r, n): return abs(r[n] - r["law"])
def score(rs, a, b):
    near = [off(r, a) - off(r, b) for r in rs]; up = [d for d in near if d > .5]; down = [-d for d in near if d < -.5]
    return f"nearer {len(up):4} (largest {max(up, default=0):8.2f}) further {len(down):4} (largest {max(down, default=0):8.2f})"
def right(rs, n): return sum(off(r, n) <= .5 for r in rs)
def table(title, key, rs, pairs=(("main", "now"), ("before", "now"), ("main", "before"))):
    print(f"\n## {title}"); g = collections.defaultdict(list)
    for r in rs: g[key(r)].append(r)
    for k in sorted(g, key=str): print(f"{str(k)[:105]:105} homes {len(g[k]):4} | at the law: main {right(g[k], 'main'):4}, 095419 {right(g[k], 'before'):4}, new {right(g[k], 'now'):4} | " + " | ".join(f"{a}->{b} {score(g[k], a, b)}" for a, b in pairs))
def show(r): return " ; ".join(f"{p['age']}{p['unit']}{p['role']}" + "".join(f" {k}{p[k]}" for k in ("pay", "win", "inst", "days", "own", "p1", "p2") if p[k]) + (" out" if p["when"] == "out" and p["win"] else "") + (" isp" if p["isp"] else "") for p in r["people"])
def line(r): return " ".join(str(x) for x in (r["year"], r["i"], r["set"], "|", r["name"], "|", r["mode"], "|", r["win"], "| main", r["main"], "095419", r["before"], "dc71", r["first"], "new", r["now"], "law", r["law"], "| prize a month by law", r["due"], "new", r["in now"], "|", show(r)))
def listed(title, rs, n): print(f"\n## {title}:", len(rs)); [print(line(r)) for r in rs[:n]]
drawn = [r for r in rows if r["set"] != "fixed"]; ordinary = [r for r in drawn if r["set"] == "ordinary"]
print("HOMES", len(rows), "drawn", len(drawn), "ordinary", len(ordinary)); table("by set", lambda r: r["set"], drawn); table("ordinary, by year", lambda r: r["year"], ordinary)
table("ordinary, prize", lambda r: r["win"], ordinary); table("ordinary, entries", lambda r: r["mode"], ordinary); table("ordinary, kind", lambda r: r["name"], ordinary); table("ordinary, kind with a grandparent, entries", lambda r: (r["name"], r["mode"]), [r for r in ordinary if "grand" in r["name"]])
table("three generations", lambda r: (r["name"], r["mode"]), [r for r in drawn if r["set"] == "three generations"]); table("other children", lambda r: (r["name"], r["mode"]), [r for r in drawn if r["set"] == "other children"])
table("dc71ccaf49 against the new commit, all drawn", lambda r: r["set"], drawn, (("before", "first"), ("first", "now")))
def judged(r, n): want, got = r["due"], r["in " + n]; return "nothing to count" if want < .01 > got else "counted as by law" if abs(want - got) < .05 else "counted, not by law" if want < .01 else "left out, as on main" if got < .01 else "counted in part"
for title, key, rs in (("ordinary", lambda r: "all", ordinary), ("ordinary, by kind", lambda r: r["name"], ordinary), ("three generations, by entries", lambda r: r["mode"], [r for r in drawn if r["set"] == "three generations"]), ("other children, by kind", lambda r: r["name"], [r for r in drawn if r["set"] == "other children"])):
    print(f"\n## is the prize counted? {title}")
    for k in sorted({key(r) for r in rs}): print(f"{k:50}", *(f"{n}: {dict(sorted(collections.Counter(judged(r, m) for r in rs if key(r) == k and r['win'] != 'no prize').items()))}" for n, m in (("095419", "before"), ("new", "now"))), sep=" | ")
def cause(r): return "the prize counts by law, main already has the aid too low" if judged(r, "now") == "counted as by law" and r["law"] - r["main"] > -.5 else "the prize counts by law, other" if judged(r, "now") == "counted as by law" else judged(r, "now")
worse = [r for r in drawn if off(r, "now") - off(r, "main") > .5]; print("\n## why drawn homes end further than on main")
for k, n in sorted(collections.Counter((r["set"], cause(r)) for r in worse).items()): print("  ", *k, n, sep=" | ")
listed("prize counted, not by law", [r for r in drawn if judged(r, "now") == "counted, not by law"], 30)
listed("ordinary homes right on main and wrong now", [r for r in ordinary if off(r, "main") <= .5 and off(r, "now") > .5], 40); listed("other drawn homes right on main and wrong now", [r for r in drawn if r["set"] != "ordinary" and off(r, "main") <= .5 and off(r, "now") > .5], 30)
listed("drawn homes further than on main", worse, 50); listed("drawn homes further than at 095419a2ac", [r for r in drawn if off(r, "now") - off(r, "before") > .5], 40)
listed("dc71ccaf49 and new differ", [r for r in drawn if abs(r["first"] - r["now"]) > .5], 40); listed("no prize and moved", [r for r in drawn if r["win"] == "no prize" and abs(r["main"] - r["now"]) > .005], 10)
listed("one-parent and couple homes without prizes, main not at the law", [r for r in ordinary if r["win"] == "no prize" and r["name"] in ("one parent", "couple on one return") and off(r, "main") > .5], 8)
print("\n## homes with known amounts (2026: main, 095419a2ac, new)")
for r in rows:
    if r["set"] != "fixed": continue
    got = (r["main"], r["before"], r["now"]); ok = r["year"] == 2025 or not r["want"] or all(abs(a - b) <= .5 for a, b in zip(got, r["want"])); bad += not ok
    print(r["year"], f"{r['name'][:66]:66} {got} dc71 {r['first']} law {r['law']}", "" if ok else f"<<< EXPECTED {r['want']}")
for n in R:
    for way in ("beside", "with is_parent", "alone"):
        d = [(y, k, R[n][y]["together"][k], v) for y in R[n] for k, v in R[n][y][way].items() if abs(v - R[n][y]["together"][k]) > .01]; print("NEIGHBORS", n, way, sum(len(R[n][y][way]) for y in R[n]), "homes, changed", len(d), d[:4]); bad += n == "now" and len(d)
print("BUILDER COMPARISON", "PROBLEMS" if bad else "clean", bad); sys.exit(1 if bad else 0)
