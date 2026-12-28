"""compare.py <folder with the results> <folder with homes.py>: homes by year, nearer and further on main, at 1322a0f12a (before) and at the new commit (now), by kind. A year counts as moved from 50 cents on."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes as H
V = ("main", "before", "variant", "now"); R = {n: json.load(open(f"{sys.argv[1]}/{n}.json")) for n in V}; bad = 0; rows = []
for i, h in enumerate(H.homes()):
    for j, y in enumerate(H.YEARS): rows.append({**h, "i": i, "year": y, "law": H.by_year(h, y), **{n: R[n]["together"][f"h{i}"][j] for n in V}})
off = lambda r, n: abs(r[n] - r["law"]); drawn = [r for r in rows if r["set"] != "fixed"]; ordinary = [r for r in drawn if r["set"] == "ordinary"]
def score(rs, a, b):
    d = [off(r, a) - off(r, b) for r in rs]; up = [x for x in d if x > .5]; down = [-x for x in d if x < -.5]
    return f"{a}->{b} nearer {len(up):4} (most {max(up, default=0):8.2f}, sum {sum(up):9.0f}) further {len(down):4} (most {max(down, default=0):8.2f}, sum {sum(down):8.0f})"
PAIRS = (("main", "now"), ("main", "before"), ("before", "now"))
PAIRS = PAIRS + (("variant", "now"),)
def table(title, key, rs, pairs=PAIRS):
    print(f"\n## {title}"); g = collections.defaultdict(list)
    for r in rs: g[key(r)].append(r)
    for k in sorted(g, key=str): print(f"{str(k)[:90]:90} {len(g[k]):4} | at the law: main {sum(off(r, 'main') <= .5 for r in g[k]):4} before {sum(off(r, 'before') <= .5 for r in g[k]):4} now {sum(off(r, 'now') <= .5 for r in g[k]):4} | " + " | ".join(score(g[k], a, b) for a, b in pairs))
short = {"age": "", "w": "w", "h": "h", "o": "o", "s": "s", "sup": "sup", "ssi": "ssi", "dep": "dep", "un": "unrel", "stu": "student"}
def line(r): return " ".join(str(x) for x in (r["year"], r["i"], "|", r["name"], "|", r["mode"], r["truth"], "enrolled" if r["enrolled"] else "applicant", "| main", r["main"], "before", r["before"], "now", r["now"], "law", r["law"], "|", "; ".join(k + " " + " ".join(f"{short[a]}{'' if v is True else v}" for a, v in p.items() if v or a == "age") for k, p in r["people"].items())))
def listed(title, rs, n): print(f"\n## {title}: {len(rs)}"); [print(line(r)) for r in rs[:n]]
print("HOMES", len(rows) // 3, "drawn", len(drawn) // 3, "ordinary", len(ordinary) // 3, "| household-years", len(rows))
table("all drawn", lambda r: "all", drawn, PAIRS + (("before", "variant"), ("variant", "now"))); table("2025 and 2026 only", lambda r: r["set"], [r for r in drawn if r["year"] < 2027]); table("by set", lambda r: r["set"], drawn); table("by year", lambda r: r["year"], drawn)
table("by kind", lambda r: (r["set"], r["name"]), drawn); table("claimants, by entries", lambda r: (r["name"], r["mode"]), [r for r in drawn if r["set"].startswith("adult")])
def income(r): return "no own return" if "g" not in r["people"] or r["people"]["g"]["dep"] else "nothing countable" if not r["people"]["g"]["o"] and r["people"]["g"]["w"] <= 160 else "countable income"
table("grown children, by income", lambda r: (r["name"], income(r)), [r for r in drawn if "g" in r["people"]])
def y_of(r):
    q = r["people"]["n"]; y = q["o"] + max(q["w"] - 160, 0) / (3 if r["enrolled"] else 1); return "no income" if not y else "up to the middle" if y <= 212 else "above it"
table("claimants without entries, by countable income", lambda r: (r["name"], y_of(r)), [r for r in drawn if r["set"].startswith("adult") and r["mode"] == "none"])
def beside(r):
    k = "g" if "g" in r["people"] else "x"; q = r["people"][k]; y = q["o"] + max(q["w"] - 160, 0) / (3 if r["enrolled"] else 1)
    return "with a parent of its own" if q["dep"] else "nothing countable" if not y else "up to $207" if y <= 207 else "above $207"
other = [r for r in drawn if ("g" in r["people"] or "x" in r["people"]) and r["set"] == "somebody on SSI" and "savings" not in r["name"]]
table("other adult beside somebody on SSI, by countable income", lambda r: beside(r), other); table("the same by kind", lambda r: (r["name"], beside(r)), other)
print("\n## right and wrong, main and now, by set and in all")
for k in sorted({r["set"] for r in drawn}) + ["all"]:
    rs = [r for r in drawn if k in (r["set"], "all")]; a = [(off(r, "main") <= .5, off(r, "now") <= .5) for r in rs]
    print(k, len(rs), "right on both", a.count((True, True)), "only now", a.count((False, True)), "only main", a.count((True, False)), "neither", a.count((False, False)), "| sum of steps nearer", round(sum(max(off(r, "main") - off(r, "now"), 0) for r in rs)), "further", round(sum(max(off(r, "now") - off(r, "main"), 0) for r in rs)))
listed("right on main and not now", [r for r in drawn if off(r, "main") <= .5 < off(r, "now")], 60)
listed("ordinary homes further than on main", [r for r in ordinary if off(r, "now") - off(r, "main") > .5], 40); listed("ordinary homes at the law on main and not now", [r for r in ordinary if off(r, "main") <= .5 < off(r, "now")], 20)
worse = [r for r in drawn if off(r, "now") - off(r, "main") > .5]; seen = collections.Counter(); few = []
for r in sorted(worse, key=lambda r: off(r, "main") - off(r, "now")):
    seen[r["name"], r["mode"]] += 1
    if seen[r["name"], r["mode"]] <= 5: few.append(r)
listed(f"drawn homes further than on main ({len(worse)}), the five largest of a kind", few, 90); listed("drawn homes further than at 1322a0f12a", sorted([r for r in drawn if off(r, "now") - off(r, "before") > .5], key=lambda r: off(r, "before") - off(r, "now")), 45)
listed("one parent or couple, nobody else, moved", [r for r in ordinary if r["name"] in ("one parent", "couple", "two unmarried parents") and abs(r["main"] - r["now"]) > .005], 10)
print("\n## fixed homes: 2026 and 2027, main, before, now, law")
for r in rows:
    if r["set"] != "fixed" or r["year"] == 2025: continue
    want = {"main": r["main"], "before": r["before"], "both": r["main"]}[r["rule"]]; ok = r["year"] == 2027 and r["rule"] == "main" and "claims" in r["name"] or abs(r["now"] - want) < .02 and (r["rule"] != "both" or abs(r["before"] - r["main"]) < .02); bad += not ok
    print(r["year"], f"{r['name'][:88]:88} {r['mode']:5} {'enrolled ' if r['enrolled'] else 'applicant'} {r['main']:9} {r['before']:9} {r['now']:9} {r['law']:9}", "" if ok else f"<<< EXPECTED AS {r['rule']}")
for n in V:
    for way in ("beside", "alone"):
        if way in R[n]: d = [(k, R[n]["together"][k], v) for k, v in R[n][way].items() if max(abs(a - b) for a, b in zip(v, R[n]["together"][k])) > .01]; print("NEIGHBORS", n, way, len(R[n][way]), "homes, changed", len(d), d[:4]); bad += n == "now" and len(d)
a, b, c = (R[n]["years"] for n in ("main", "now", "before")); stop = lambda v: isinstance(v, str); new = [k for k in a if stop(b[k]) and not stop(a[k])]; bad += len(new)
print("YEARS 2011 to 2027:", len(a), "amounts, stops on main", sum(map(stop, a.values())), "at 1322a0f12a", sum(map(stop, c.values())), "now", sum(map(stop, b.values())), "new stops", new[:5], "| years with a stop:", sorted({k[:4] for k in b if stop(b[k])}), sorted({v for v in b.values() if stop(v)}))
for k in a:
    if a[k] != b[k] and not stop(b[k]) and k[5:7] == "10": print("  ", k, "main", a[k], "before", c[k], "now", b[k])
print("COMPARISON", "PROBLEMS" if bad else "clean", bad); sys.exit(1 if bad else 0)
