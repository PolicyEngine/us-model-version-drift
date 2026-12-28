"""On a GitHub runner: main's formula check, then 1,500 made-up Hawaii homes on main, before the repair and now."""
import collections, json, os, pathlib, runpy, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); TREE = "/w/count-tree"; OUT = pathlib.Path("/tmp/count-out"); OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(F)); import homes as made
word = lambda n: (F / n).read_text().split()[0]
try:
    runpy.run_path(str(F / "formula_check.py"), run_name="__main__")
except SystemExit as end:
    print("formula check ended with", end.code, flush=True)
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
# the three amounts that the test cases work out by hand
assert (made.law(2026, 2, 3500, "REGISTERED_FAMILY", 600), made.law(2026, 2, 4500, "REGISTERED_FAMILY", 600), made.law(2026, 3, 4000, "REGISTERED_FAMILY", 600)) == (3840, 2340, 3840)
homes = made.make()
code = f"""import json, os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}, {str(F)!r}]
import homes as made
from policyengine_us import Simulation
out = {{}}
for year in range(2022, 2027):
    hs = [h for h in made.make() + made.named() if h['year'] == year]
    sim = Simulation(situation=made.situation(hs, year))
    for h, v in zip(hs, sim.calculate('hi_child_care_subsidies', year)): out[h['n']] = round(float(v), 2)
json.dump(out, open(sys.argv[1], 'w'))
"""
got = {}
for name, patch, tree in (("main", None, None), ("before", "before.patch", "before.tree"), ("now", "change.patch", "tree.txt")):
    git("reset", "-q", "--hard", "FETCH_HEAD"); git("clean", "-q", "-fd")
    if patch:
        git("apply", "--index", str(F / patch)); print(name, "tree is the commit's tree:", git("write-tree") == word(tree), flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", code, str(OUT / name)], check=True, cwd=TREE)
    got[name] = {int(k): v for k, v in json.load(open(OUT / name)).items()}
    print("ran", name, len(got[name]), flush=True)
tally = collections.defaultdict(collections.Counter); far = []; off = []
for h in homes:
    m, b, n = (got[k][h["n"]] for k in ("main", "before", "now")); law = h["law"]
    for key in (h["kind"], f"{h['kind']} | {h['entry']}", "ALL", "ALL with another adult" if h["kind"] not in ("one parent", "couple") else "ALL without"):
        c = tally[key]; c["homes"] += 1
        for tag, x, y in (("main>now", m, n), ("before>now", b, n), ("main>before", m, b)):
            d = abs(y - law) - abs(x - law)
            c[f"{tag} " + ("same" if abs(x - y) < 1 else "nearer" if d < -1 else "further" if d > 1 else "level")] += 1
        for tag, x in (("main", m), ("before", b), ("now", n)):
            c[f"{tag} at law"] += abs(x - law) < 1; c[f"{tag} off by"] += round(abs(x - law))
    if abs(n - law) - abs(m - law) > 1: far.append((round(abs(n - law) - abs(m - law)), h, m, b, n, law))
    if abs(n - law) >= 1: off.append((round(abs(n - law)), h, m, b, n, law))
for h in made.named(): print('NAMED', h['year'], h['kind'], '| main', got['main'][h['n']], 'before', got['before'][h['n']], 'now', got['now'][h['n']], 'law', h['law'])
for key in tally: print("TALLY", key, dict(sorted(tally[key].items())))
say = lambda x: print(x[0], x[1]["kind"], x[1]["entry"], x[1]["year"], "couple" if x[1]["couple"] else "one", "size", x[1]["size"], [(p["who"][:7], p["age"], p["wage"] or p.get("ss", 0)) for p in x[1]["people"] if p["who"] != "child"], x[1]["provider"][:3], x[1]["bill"], "| main", x[2], "before", x[3], "now", x[4], "law", x[5])
print("FURTHER THAN MAIN", len(far), "sum", sum(x[0] for x in far))
for x in sorted(far, key=lambda x: -x[0])[:110]: say(x)
print("NOW NOT AT LAW", len(off))
for kind in dict.fromkeys(x[1]["kind"] for x in off):
    rows = [x for x in off if x[1]["kind"] == kind]; print("--", kind, len(rows))
    for x in sorted(rows, key=lambda x: -x[0])[:8]: say(x)
print("SUMMARY: count done")
