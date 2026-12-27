"""On a GitHub runner: main, main with the pull request before this commit, and main with this commit; the shared formula rules; the rounding of a counted share; then made-up homes in Florida against the law worked out apart from the model."""
import collections, json, os, pathlib, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
word = lambda n: (F / n).read_text().split()[0]
W = pathlib.Path("/w/count-trees")
W.mkdir(exist_ok=True)


def git(where, *a, **more):
    return subprocess.run(["git", "-C", str(where), *a], check=True, capture_output=True, text=True, **more).stdout.strip()


subprocess.run(["git", "init", "-q", str(W / "main")], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", str(W / "main"), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("main")]).returncode:
        break
    time.sleep(20)
git(W / "main", "checkout", "-q", "FETCH_HEAD")
print("main", word("main"), flush=True)
for name in ("before", "now"):
    git(W / "main", "worktree", "add", "-q", "--detach", str(W / name), "HEAD")
    git(W / name, "apply", "--index", str(F / f"{name}.patch"))
    have = git(W / name, "write-tree")
    assert have == word(f"{name}.tree"), (name, have)
    git(W / name, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", name)
    print(name, "tree", have, "is right", flush=True)
for name in ("before", "now"):
    for command in (["check-formulas", "--base-ref", "HEAD^1"], ["rules", "guard", "--base-ref", "HEAD^1"]):
        print("#####", name, "against main:", *command, flush=True)
        r = subprocess.run([sys.executable, "-c", f"import sys\nsys.path[:0] = [{CORE!r}, {str(W / name)!r}]\nsys.argv = ['policyengine-core', *{command!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], cwd=W / name, capture_output=True, text=True)
        print("rc", r.returncode, (r.stdout + r.stderr)[-6000:], flush=True)

def python(script, *args):
    return subprocess.run([sys.executable, str(HERE / script), *map(str, args)], env={**os.environ, "COREPATH": CORE}, capture_output=True, text=True)


print("##### the rounding function against whole-number arithmetic", flush=True)
r = python("fl_sweep.py", W / "now")
print("rc", r.returncode, r.stdout, r.stderr[-1500:] if r.returncode else "", flush=True)

from fl_homes import draw
from fl_law import law, tenth_first, year
homes = draw()
(W / "fl_homes_13283.json").write_text(json.dumps(homes))
print(len(homes), "homes", flush=True)
answers = {}
for name in ("main", "before", "now"):
    start = time.time()
    r = python("fl_model.py", W / name, W / "fl_homes_13283.json", W / f"{name}.json")
    print(name, "rc", r.returncode, round(time.time() - start), "s", r.stdout.replace("\n", "; "), r.stderr[-1500:] if r.returncode else "", flush=True)
    if r.returncode:
        sys.exit(2)
    answers[name] = json.loads((W / f"{name}.json").read_text())

dollars = lambda c: f"{c / 100:.2f}"
def show(h):
    who = " ".join(("k" if p.get("kid") else "o" if p.get("old") else "a") + ("" if p["eligible"] else "-" + p["why"][:2]) + ":" + ",".join(f"{w[:4]} {dollars(p[w])}" for w in ("wages", "business", "pension", "alimony", "support", "medical", "social") if p.get(w)) for p in h["people"])
    return f"{who} | rent {dollars(h['rent'])} care {dollars(h['care'])} allowance {h['allowance']} costs {dollars(h['costs'])}"


print("##### listed homes, SNAP for 2026: main, before, now, by law with one rounding, by law with the month rounded before the share; then January, June, November")
for h in homes:
    if h["group"] == "listed":
        three = [answers[name][str(h["id"])] for name in ("main", "before", "now")]
        lawful = [year(h), year(h, twice=True)] if h["state"] == "FL" else ["", ""]
        print(h["name"], "|", " | ".join(str(round(sum(x), 2)) for x in three), "|", *lawful, "|", [[x[0], x[5], x[10]] for x in three])

near = lambda x, y: abs(x - y) < 0.5
KINDS = ("right in both", "right only now", "right only on main", "right in neither")
kind = lambda a, c, y: KINDS[0] if near(a, y) and near(c, y) else KINDS[1] if near(c, y) else KINDS[2] if near(a, y) else KINDS[3]
tables, twice, notes = (collections.defaultdict(collections.Counter) for _ in range(3))
losers, odd = [], []
for h in homes:
    g = h["group"]
    if g == "listed":
        continue
    a, b, c = (answers[name][str(h["id"])] for name in ("main", "before", "now"))
    if g == "other states":
        tables[g]["homes"] += 1
        notes[g]["now differs from the commit before"] += b != c
        notes[g]["now differs from main"] += a != c
        if b != c:
            odd.append(("other state", h["state"], a, b, c, show(h)))
        continue
    lawful, way, close = law(h, h["month"])
    if close:
        notes[g]["left out, within $3 of a limit"] += 1
        continue
    if c[1] != sum(p["eligible"] for p in h["people"]):
        notes[g]["left out, another number of eligible people"] += 1
        odd.append(("size", h["month"], c, show(h)))
        continue
    tables[g]["homes"] += 1
    k = kind(a[0], c[0], lawful)
    tables[g][k] += 1
    other = law(h, h["month"], twice=True)[0]
    twice[g][kind(a[0], c[0], other)] += 1
    n = notes[g]
    if other != lawful:
        n["the two readings differ"] += 1
        n["... main has the one with one rounding"] += near(a[0], lawful)
        n["... main has the one with two"] += near(a[0], other)
        n["... now has the one with one rounding"] += near(c[0], lawful)
        n["... largest difference between them"] = max(n["... largest difference between them"], abs(other - lawful))
    n["right in the commit before"] += near(b[0], lawful)
    n["now differs from the commit before"] += b[0] != c[0]
    n["gains against main"] += c[0] > a[0]
    n["loses against main"] += c[0] < a[0]
    n["largest change against main"] = max(n["largest change against main"], abs(c[0] - a[0]))
    if abs(c[0] - lawful) > abs(a[0] - lawful) + 0.005:
        n["FURTHER FROM THE LAW THAN ON MAIN"] += 1
    if abs(c[0] - lawful) > abs(b[0] - lawful) + 0.005:
        n["FURTHER FROM THE LAW THAN IN THE COMMIT BEFORE"] += 1
    if not near(c[0], lawful):
        costs = "with business costs" if h["costs"] else ""
        losers.append((k, g, h["month"], way, costs, a, b, c, lawful, show(h)))
print("##### one rounding: group | homes | " + " | ".join(KINDS))
for g, row in tables.items():
    print(g, "|", row["homes"], "|", " | ".join(str(row[k]) for k in KINDS), "|", dict(notes[g]))
print("##### the month rounded before the share: group | " + " | ".join(KINDS))
for g, row in twice.items():
    print(g, "|", " | ".join(str(row[k]) for k in KINDS))
print("##### wrong now:", len(losers), "(at most 100 shown): kind, group, month, way, main, before, now, law, home")
for x in losers[:100]:
    print(*x, sep=" | ")
print("##### odd:", len(odd), "(at most 60 shown)")
for x in odd[:60]:
    print(*x, sep=" | ")
print("DONE")
