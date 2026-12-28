"""On a GitHub runner: main's formula check, then 1,000 made-up Michigan homes on main, before the repairs and now, in October 2026."""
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
homes, named = made.make(), made.named()
# a bill entered for one person switches the family bills off for the whole simulation, so the two sorts run apart
code = f"""import json, os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}, {str(F)!r}]
import homes as made
from policyengine_us import Simulation
out = {{}}
for homes, periods in ((made.make(), ['2026-10']), (made.named(), ['2026-10', '2026'])):
    for pooled in (True, False):
        hs = [h for h in homes if (h['bill'] is not None) == pooled]
        sim = Simulation(situation=made.situation(hs))
        for when in periods:
            for h, v in zip(hs, sim.calculate('mi_ccap', when)): out[f"{{h['n']}} {{when}}"] = round(float(v), 2)
json.dump(out, open(sys.argv[1], 'w'))
"""
got = {}
for name, patch, tree in (("main", None, None), ("before", "before.patch", "before.tree"), ("now", "change.patch", "tree.txt")):
    git("reset", "-q", "--hard", "FETCH_HEAD"); git("clean", "-q", "-fd")
    if patch:
        git("apply", "--index", str(F / patch)); print(name, "tree is the commit's tree:", git("write-tree") == word(tree), flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", code, str(OUT / name)], check=True, cwd=TREE)
    got[name] = json.load(open(OUT / name)); print("ran", name, len(got[name]), flush=True)
for h in named:
    print("NAMED", h["kind"], "| October: main", *(f"{w} {got[w][str(h['n']) + ' 2026-10']}" for w in got), "law", h["law"], "| 2026:", *(f"{w} {got[w][str(h['n']) + ' 2026']}" for w in got), "law", h["year"])
tally = collections.defaultdict(collections.Counter); far = []; off = []; moved = []
for h in homes:
    m, b, n = (got[k][f"{h['n']} 2026-10"] for k in ("main", "before", "now")); law = h["law"]
    for key in (h["kind"], "ALL", "ALL family bill, two or more children" if h["bill"] is not None and len(h["kids"]) > 1 else "ALL others"):
        c = tally[key]; c["homes"] += 1
        for tag, x, y in (("main>now", m, n), ("before>now", b, n), ("main>before", m, b)):
            d = abs(y - law) - abs(x - law)
            c[f"{tag} " + ("same" if abs(x - y) < 0.05 else "nearer" if d < -0.05 else "further" if d > 0.05 else "level")] += 1
        for tag, x in (("main", m), ("before", b), ("now", n)):
            c[f"{tag} at law"] += abs(x - law) < 0.05; c[f"{tag} off by"] += round(abs(x - law))
    row = (h, m, b, n, law)
    if abs(n - law) - abs(m - law) > 0.05: far.append((abs(n - law) - abs(m - law), *row))
    if abs(n - law) - abs(b - law) > 0.05: moved.append((abs(n - law) - abs(b - law), *row))
    if abs(n - law) >= 0.05: off.append((abs(n - law), *row))
for key in tally: print("TALLY", key, dict(sorted(tally[key].items())))
near = sorted((abs(m - law) - abs(n - law), h["kind"]) for h in homes for m, n, law in [(got["main"][f"{h['n']} 2026-10"], got["now"][f"{h['n']} 2026-10"], h["law"])])
print("LARGEST NEARER", near[-1])
def say(x):
    h = x[1]; print(round(x[0], 2), h["kind"], "| adults", [(a["who"][:6], a["wage"], a["work"], "SSI" if a["ssi"] else "") for a in h["adults"]], "kids", [(k["age"], k["hours"], k["bill"], "care" if k["care"] else "none") for k in h["kids"]], "bill", h["bill"], h["provider"][:3], h["star"], h["level"], h["ids"], "| main", x[2], "before", x[3], "now", x[4], "law", x[5])
for title, rows in (("FURTHER THAN MAIN", far), ("FURTHER THAN BEFORE THE REPAIRS", moved), ("NOW NOT AT LAW", off)):
    print(title, len(rows), "sum", round(sum(x[0] for x in rows)))
    for kind in dict.fromkeys(x[1]["kind"] for x in rows):
        some = [x for x in rows if x[1]["kind"] == kind]; print("--", kind, len(some))
        for x in sorted(some, key=lambda x: -x[0])[:7 if title.startswith("NOW") else 25]: say(x)
print("SUMMARY: count done")
