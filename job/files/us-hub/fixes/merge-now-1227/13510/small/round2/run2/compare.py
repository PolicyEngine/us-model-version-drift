"""compare.py <folder with main.json, before.json, now.json> <folder with homes.py>: nearer and further than main and than 135110eec3, by kind, with the largest amount. A home counts as moved from 50 cents a year on."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes as H
R = {n: json.load(open(f"{sys.argv[1]}/{n}.json")) for n in ("main", "before", "now")}; rows = []; bad = 0
for y in (2025, 2026):
    for i, h in enumerate(H.homes(y)): rows.append({**h, "year": y, "i": i, **{n: R[n][str(y)]["together"][f"h{i}"] for n in R}})
def score(rs, a, b):
    near = [abs(r[a] - r["law"]) - abs(r[b] - r["law"]) for r in rs]; up = [d for d in near if d > .5]; down = [-d for d in near if d < -.5]
    return f"nearer {len(up):4} (largest {max(up, default=0):8.2f}) further {len(down):4} (largest {max(down, default=0):8.2f})"
def right(rs, n): return sum(abs(r[n] - r["law"]) <= .5 for r in rs)
def table(title, key, rs):
    print(f"\n## {title}"); g = collections.defaultdict(list)
    for r in rs: g[key(r)].append(r)
    for k in sorted(g, key=str): print(f"{str(k)[:130]:130} homes {len(g[k]):4} | right on main {right(g[k], 'main'):4}, 1351 {right(g[k], 'before'):4}, new {right(g[k], 'now'):4} | main->new {score(g[k], 'main', 'now')} | 1351->new {score(g[k], 'before', 'now')} | main->1351 {score(g[k], 'main', 'before')}")
drawn = [r for r in rows if r["set"] != "fixed"]
print("HOMES", len(rows), "drawn", len(drawn)); table("all drawn homes", lambda r: "all", drawn); table("by year", lambda r: r["year"], drawn); table("by set", lambda r: r["set"], drawn)
table("by set, entries, fact", lambda r: (r["set"], r["mode"], r["fact"]), drawn); table("ordinary homes by kind", lambda r: r["name"], [r for r in drawn if r["set"] == "ordinary"])
table("older child", lambda r: (r["name"], r["mode"], r["fact"]), [r for r in drawn if r["set"] == "older child without care"]); table("family entered", lambda r: (r["name"], r["mode"]), [r for r in drawn if r["set"] == "family entered"]); table("one parent known, by kind", lambda r: (r["name"], r["fact"]), [r for r in drawn if r["set"] == "one parent known"]); table("dependent parents", lambda r: (r["name"], r["mode"], r["fact"]), [r for r in drawn if r["set"] == "dependent parent"])
def show(r): return " ; ".join(f"{p['age']}{p['unit']}{p['role']}" + "".join(f" {k}{p[k]}" for k in ("inc", "hrs", "dib", "own", "p1", "p2") if p[k]) + (" student" if p["stu"] else "") + (" disabled" if p["dis"] else "") + (" CT" if p["ct"] else "") for p in r["people"])
worse = [r for r in drawn if abs(r["now"] - r["law"]) - abs(r["main"] - r["law"]) > .5]
print("\n## drawn homes that end further than on main (up to 100)", len(worse))
for r in worse[:100]: print(r["year"], r["i"], r["set"], "|", r["name"], "|", r["mode"], "|", r["fact"], "| main", r["main"], "1351", r["before"], "new", r["now"], "law", r["law"], "|", show(r))
back = [r for r in drawn if abs(r["now"] - r["law"]) - abs(r["before"] - r["law"]) > .5]; other = [r for r in back if abs(r["now"] - r["main"]) > .5]
print("\n## drawn homes further than at 135110eec3:", len(back), "of them back at main's amount", len(back) - len(other), "; the others (up to 40):")
for r in other[:40]: print(r["year"], r["i"], r["name"], "|", r["mode"], "|", r["fact"], "| main", r["main"], "1351", r["before"], "new", r["now"], "law", r["law"], "|", show(r))
wrong = [r for r in drawn if r["set"] == "ordinary" and abs(r["now"] - r["law"]) > .5]; c = collections.Counter((r["name"], r["mode"], "as on main" if abs(r["now"] - r["main"]) <= .5 else "moved") for r in wrong)
print("\n## ordinary homes not at the law now:", len(wrong)); [print("  ", n, *k, sep=" | ") for k, n in c.most_common(60)]
print("\n## homes with known amounts (2026: main, 1351, new)")
for r in rows:
    if r["set"] != "fixed": continue
    got = (r["main"], r["before"], r["now"]); ok = r["year"] == 2025 or all(abs(a - b) <= .5 for a, b in zip(got, r["want"])); bad += not ok
    print(r["year"], f"{r['name'][:72]:72} {got} law {r['law']}", "" if ok else f"<<< EXPECTED {r['want']}")
for n in R:
    for way in ("beside", "alone", "mixed"):
        d = [(y, k) for y in R[n] for k, v in R[n][y][way].items() if abs(v - R[n][y]["together"][k]) > .01]; print("NEIGHBORS", n, way, sum(len(R[n][y][way]) for y in R[n]), "homes, changed", len(d), d[:5]); bad += n == "now" and len(d)
print("COMPARISON", "PROBLEMS" if bad else "clean", bad); sys.exit(1 if bad else 0)
