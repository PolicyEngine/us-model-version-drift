"""On a GitHub runner: main, main with the pull request as it is public (before), and with the new commit (now), against Florida's rules in four orders of rounding."""
import collections, json, os, pathlib, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
word = lambda n: (F / n).read_text().split()[0]
W = pathlib.Path("/w/check-trees")
W.mkdir(exist_ok=True)


def git(where, *a):
    return subprocess.run(["git", "-C", str(where), *a], check=True, capture_output=True, text=True).stdout.strip()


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
    print(name, "tree", have, "is right", flush=True)

from ck_homes import draw
from ck_law import snap
homes = draw()
(W / "homes.json").write_text(json.dumps(homes))
print(len(homes), "homes", flush=True)
answers = {}
for name in ("main", "before", "now"):
    start = time.time()
    r = subprocess.run([sys.executable, str(HERE / "ck_model.py"), str(W / name), str(W / "homes.json"), str(W / f"{name}.json")], env={**os.environ, "COREPATH": CORE}, capture_output=True, text=True)
    print(name, "rc", r.returncode, round(time.time() - start), "s", r.stdout.strip(), r.stderr[-1500:] if r.returncode else "", flush=True)
    if r.returncode:
        sys.exit(2)
    answers[name] = json.loads((W / f"{name}.json").read_text())

cents = lambda c: f"{c / 100:.2f}"
def show(h):
    who = " ".join(("k" if p.get("kid") else "a") + ("-" if p["bad"] else "") + ":" + ",".join(f"{w} {cents(p[w])}" for w in ("wages", "own", "costs", "alimony", "support") if p.get(w)) for p in h["people"])
    return f"{who} | rent {cents(h['rent'])} care {cents(h['care'])} allowance {h['allowance']}"


print("##### named homes: SNAP in June, September, October 2026 on main, before, now, and by the rules in the orders A B C D")
for h in homes:
    if h["group"] == "named":
        got = [[x[0] for x in answers[n][str(h["id"])]] for n in ("main", "before", "now")]
        law = {o: [snap(h, m, o)[0] for m in (6, 9, 10)] for o in "ABCD"} if h["state"] == "FL" else ""
        print(h["name"], "|", *got, "|", law, "| net June now", answers["now"][str(h["id"])][0][3])

same = lambda x, y: abs(x - y) < 0.5
KINDS = ("right in both", "right only now", "right only on main", "right in neither")
table, note, rows = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), []
worst = collections.Counter()
for h in homes:
    g = h["group"]
    if g == "named":
        continue
    a, b, c = (answers[n][str(h["id"])][0] for n in ("main", "before", "now"))
    law = {o: snap(h, h["month"], o) for o in "ABCD"}
    if law["A"][3]:
        note[g]["left out, within $3 of the gross limit"] += 1
        continue
    if c[1] != sum(not p["bad"] for p in h["people"]):
        note[g]["left out, another unit size"] += 1
        continue
    note[g]["homes"] += 1
    for o in "ABCD":
        y = law[o][0]
        k = KINDS[0] if same(a[0], y) and same(c[0], y) else KINDS[1] if same(c[0], y) else KINDS[2] if same(a[0], y) else KINDS[3]
        table[g, o][k] += 1
    note[g]["the four orders don't give one benefit"] += len({law[o][0] for o in "ABCD"}) > 1
    note[g]["A and B differ"] += law["A"][0] != law["B"][0]
    note[g]["now moves against main"] += a[0] != c[0]
    note[g]["now moves against before"] += b[0] != c[0]
    note[g]["largest move against main"] = max(note[g]["largest move against main"], abs(a[0] - c[0]))
    note[g]["counted earnings now a cent or more off A"] += abs(c[2] * 100 - law["A"][1]) > 0.5
    note[g]["net income now off A"] += abs(c[3] * 100 - law["A"][2]) > 0.5
    if not same(c[0], law["A"][0]) or abs(c[2] * 100 - law["A"][1]) > 0.5 or law["A"][0] != law["B"][0]:
        rows.append((g, h["month"], a, b, c, [law[o][:3] for o in "ABCD"], show(h)))
print("##### group, order | " + " | ".join(KINDS))
for (g, o), row in table.items():
    print(g, o, "|", " | ".join(str(row[k]) for k in KINDS))
for g, n in note.items():
    print(g, dict(n))
print("##### rows:", len(rows), "(at most 80 shown): group, month, main, before, now as (SNAP, unit, earned, net), rules A B C D as (SNAP, earned, net), home")
for x in rows[:80]:
    print(*x, sep=" | ")
print("DONE")
