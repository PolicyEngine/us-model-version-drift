"""On a GitHub runner: main, main with the pull request before this commit, and main with this commit; the shared formula rules; then made-up homes against the law worked out apart from the model."""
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
    print("##### formula rules,", name, "against main", flush=True)
    r = subprocess.run([sys.executable, "-c", f"import sys\nsys.path[:0] = [{CORE!r}]\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', 'HEAD^1']\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], cwd=W / name, capture_output=True, text=True)
    print("rc", r.returncode, (r.stdout + r.stderr)[-3500:], flush=True)

from homes import draw
from law import law, passes

homes = draw()
(W / "or_draw_13283.json").write_text(json.dumps(homes))
print(len(homes), "homes", flush=True)
answers = {}
for name in ("main", "before", "now"):
    start = time.time()
    r = subprocess.run([sys.executable, str(HERE / "model.py"), str(W / name), str(W / "or_draw_13283.json"), str(W / f"{name}.json")], env={**os.environ, "COREPATH": CORE}, capture_output=True, text=True)
    print(name, "rc", r.returncode, round(time.time() - start), "s", r.stdout.replace("\n", "; "), r.stderr[-1500:] if r.returncode else "", flush=True)
    if r.returncode:
        sys.exit(2)
    answers[name] = json.loads((W / f"{name}.json").read_text())

tables = collections.defaultdict(collections.Counter)
notes = collections.defaultdict(collections.Counter)
losers, odd = [], []
show = lambda h: " ".join(f"{'k' if p.get('kid') else 'o' if p.get('old') else 'a'}{'' if p['eligible'] else '-' + p['why'][0]}:{p['wages']}/{p['other']}" for p in h["people"] if p["wages"] or p["other"] or not p["eligible"]) + f" n{len(h['people'])} rent {h['rent']} care {h['care']}"
print("##### listed homes, a year's SNAP: main, before, now, by law; and months January, June, November")
for h in homes:
    if h["group"] == "listed":
        three = [answers[name][str(h["id"])] for name in ("main", "before", "now")]
        print(h["name"], "|", " | ".join(str(round(sum(x), 2)) for x in three), "|", sum(law(h, m)[0] for m in range(1, 13)), "|", [[x[0], x[5], x[10]] for x in three], [law(h, m)[0] for m in (1, 6, 11)])
homes = [h for h in homes if h["group"] != "listed"]
for h in homes:
    a, b, c = (answers[name][str(h["id"])] for name in ("main", "before", "now"))
    g = h["group"]
    row, note = tables[g], notes[g]
    row["homes"] += 1
    k = sum(p["eligible"] for p in h["people"])
    if g != "other states" and c[2] != k:
        note["another number of eligible people than drawn"] += 1
        odd.append(("size", h["id"], g, h["month"], c[2], k, show(h)))
        continue
    note["now differs from the pull request before"] += b[:2] != c[:2]
    note["now differs from main"] += a[0] != c[0]
    if "nobody" in g and b[:2] != c[:2]:
        odd.append(("nobody ineligible", h["id"], h["month"], a, b, c, show(h)))
    if g == "other states":
        if b[:2] != c[:2]:
            odd.append(("other state", h["state"], a, b, c, show(h)))
        continue
    if h["year"] == 2019:
        note["the test differs from main"] += a[1] != c[1]
        if "ineligible" in g and "nobody" not in g and a[:2] != c[:2]:
            odd.append(("2019", h["id"], a, b, c, show(h)))
        continue
    if h["year"] < 2026:
        ok, unsettled = passes(h)
        if unsettled:
            note["not settled"] += 1
            continue
        kind = ("right in both" if a[1] == ok == c[1] else "right only now" if c[1] == ok else "right only on main" if a[1] == ok else "right in neither")
        row[kind] += 1
        if c[1] != ok:
            losers.append((g, h["year"], h["month"], "test", a, b, c, ok, show(h)))
        continue
    lawful, way, unsettled = law(h, h["month"])
    if unsettled:
        note["not settled"] += 1
        note["not settled, now differs from main"] += a[0] != c[0]
        note["not settled, gains"] += c[0] > a[0]
        note["not settled, loses"] += c[0] < a[0]
        continue
    near = lambda x: abs(x - lawful) < 0.5
    kind = "right in both" if near(a[0]) and near(c[0]) else "right only now" if near(c[0]) else "right only on main" if near(a[0]) else "right in neither"
    row[kind] += 1
    note["right in the pull request before"] += near(b[0])
    if near(c[0]) and not near(a[0]):
        note["gains" if c[0] > a[0] else "loses"] += 1
        note["largest change a month"] = max(note["largest change a month"], abs(c[0] - a[0]))
    if abs(c[0] - lawful) > abs(a[0] - lawful) + 0.005:
        note["FURTHER FROM THE LAW THAN ON MAIN"] += 1
    if not near(c[0]):
        losers.append((g, h["year"], h["month"], way, a, b, c, lawful, show(h)))
kinds = ("homes", "right in both", "right only now", "right only on main", "right in neither")
print("##### group | " + " | ".join(kinds))
for g, row in tables.items():
    print(g, "|", " | ".join(str(row[k]) for k in kinds), "|", dict(notes[g]))
print("##### wrong now:", len(losers), "(at most 100 shown): group, year, month, way, main, before, now, law, home")
for x in losers[:100]:
    print(*x, sep=" | ")
print("##### odd:", len(odd), "(at most 60 shown)")
for x in odd[:60]:
    print(*x, sep=" | ")
print("DONE")
