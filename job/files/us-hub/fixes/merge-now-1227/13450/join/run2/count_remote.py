"""On a GitHub runner: main, the join and the join with two repairs, against a hand rule; then core's formula check and rules guard."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"])
sys.path.insert(0, str(F))
import homes as H  # noqa: E402

word = lambda n: (F / n).read_text().split()[0]
run = lambda *a, **k: subprocess.run(list(map(str, a)), check=True, capture_output=True, text=True, **k).stdout.strip()
MAIN = "/w/tree-main"
run("git", "init", "-q", MAIN)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
run("git", "-C", MAIN, "checkout", "-q", "FETCH_HEAD")
TREES = {"main": MAIN}
for name in ("join", "new"):
    TREES[name] = f"/w/tree-{name}"
    run("git", "-C", MAIN, "worktree", "add", "-q", "--detach", TREES[name], "HEAD")
    run("git", "-C", TREES[name], "apply", "--index", F / f"{name}.patch")
    have = run("git", "-C", TREES[name], "write-tree")
    print(name, "tree", have, "is the commit's tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
print("main", word("base"), "join", word("join"), "new", word("head"))

drawn = H.drawn(1400, 281226)
named = H.named()
typed = []  # the same homes with the defaults typed in, as the website stores them
for home in [h for h in drawn if not h.get("category")][:300]:
    copy = json.loads(json.dumps(home)); copy["typed"] = True
    for person in copy["people"].values():
        person.setdefault("sc_ccap_is_outside_family", False); person.setdefault("own_children_in_household", 0); person.setdefault("is_in_secondary_school", False)
    typed.append((drawn.index(home), copy))
other = H.elsewhere(drawn)
every = drawn + named + [c for _, c in typed] + other
work = pathlib.Path("/w/count"); work.mkdir(exist_ok=True)
(work / "scdraws.json").write_text(json.dumps(every))
got = {}
for name, tree in TREES.items():
    print("#####", name, flush=True)
    done = subprocess.run([sys.executable, "-I", "-B", str(F / "worker.py"), CORE, tree, str(work / "scdraws.json"), str(work / f"{name}.json"), "no" if name == "join" else "yes"])
    if done.returncode:
        sys.exit(f"{name} stopped")
    got[name] = json.loads((work / f"{name}.json").read_text())
year_sum = {name: [round(sum(a[0]), 2) if a else 0.0 for a in rows] for name, rows in got.items()}
law = [H.law(h) for h in every]
near = lambda a, b: abs(a - b) <= 1


def table(title, start, stop, before, after, show=40):
    kinds = {}
    for i in range(start, stop):
        b, a, l = year_sum[before][i], year_sum[after][i], law[i]
        k = kinds.setdefault(every[i]["kind"] if stop - start > 200 else "all", [0] * 7)
        k[0] += 1; k[1] += near(b, l); k[2] += near(a, l)
        if not near(a, b):
            k[3] += 1; k[4] += abs(a - l) < abs(b - l) - 1; k[5] += abs(a - l) > abs(b - l) + 1; k[6] = max(k[6], abs(a - b))
    print(f"\n=== {title}: {before} to {after}\n{'kind':62s} homes  at law before  at law after  moved  nearer  further  largest move")
    for kind, k in sorted(kinds.items(), key=lambda x: -x[1][0]):
        print(f"{kind:62s} {k[0]:5d}  {k[1]:13d}  {k[2]:12d}  {k[3]:5d}  {k[4]:6d}  {k[5]:7d}  {k[6]:12.2f}")
    s = [sum(k[j] for k in kinds.values()) for j in range(6)]
    print(f"{'ALL':62s} {s[0]:5d}  {s[1]:13d}  {s[2]:12d}  {s[3]:5d}  {s[4]:6d}  {s[5]:7d}", flush=True)
    gap = lambda v: sum(abs(year_sum[v][i] - law[i]) for i in range(start, stop))
    print(f"sum of the distances from the law: {before} {gap(before):,.0f}, {after} {gap(after):,.0f}")
    return s


def short(home):
    people = "; ".join(n + " " + ", ".join(f"{k} {v}" for k, v in p.items()) for n, p in home["people"].items())
    return f"{home['year']} | {home['kind']} | bill {home['bill']} | new {home.get('new', False)} | {people}"


n = len(drawn)
first = table("random homes", 0, n, "main", "new")
table("random homes", 0, n, "main", "join")
second = table("random homes", 0, n, "join", "new")
print("\n=== further from the law, random homes, main to new (at most 200)")
lines = [i for i in range(n) if abs(year_sum["new"][i] - law[i]) > abs(year_sum["main"][i] - law[i]) + 1]
for i in lines[:200]:
    print(i, year_sum["main"][i], year_sum["join"][i], year_sum["new"][i], "law", law[i], "|", short(every[i])[:700])
print("\n=== further from the law, random homes, join to new (at most 200)")
worse = [i for i in range(n) if abs(year_sum["new"][i] - law[i]) > abs(year_sum["join"][i] - law[i]) + 1]
for i in worse[:200]:
    print(i, year_sum["main"][i], year_sum["join"][i], year_sum["new"][i], "law", law[i], "|", short(every[i])[:700])
print("\n=== not at the law after the change although every fact is entered (at most 60)")
off = [i for i in range(n) if not near(year_sum["new"][i], law[i]) and "not entered" not in every[i]["kind"]]
print(len(off))
for i in off[:60]:
    print(i, year_sum["main"][i], year_sum["join"][i], year_sum["new"][i], "law", law[i], "|", short(every[i])[:500])
moved = [i for i in range(n) if "sc_ccap_is_outside_family" not in json.dumps(every[i]["people"]) and not every[i]["facts"].get("foster") and year_sum["join"][i] != year_sum["new"][i]]
print("\nmoved by the repairs without the new entry and without a foster child:", len(moved))
print("moved by the repairs in any month outside these kinds:", sum(got["join"][i][0] != got["new"][i][0] for i in range(n) if "sc_ccap_is_outside_family" not in json.dumps(every[i]["people"]) and not every[i]["facts"].get("foster")))
print("\n=== homes at a limit and named homes: main, join, new, law")
for i in range(n, n + len(named)):
    flag = "" if near(year_sum["new"][i], law[i]) else "  <- not the hand amount"
    print(f"{year_sum['main'][i]:9.2f} {year_sum['join'][i]:9.2f} {year_sum['new'][i]:9.2f} {law[i]:9.2f}  {every[i]['year']}  {every[i]['kind']}{flag}")
bad = [k for k, (j, _) in enumerate(typed) if got["new"][n + len(named) + k][0] != got["new"][j][0]]
print("\ndefaults typed in:", len(typed), "homes, moved:", len(bad))
for k in bad[:10]:
    print(typed[k][0], year_sum["new"][typed[k][0]], year_sum["new"][n + len(named) + k], short(every[typed[k][0]])[:400])
odd = [i for i in range(n + len(named)) if near(year_sum["main"][i], year_sum["new"][i]) and abs(got["main"][i][1] - got["new"][i][1]) > 1]
print("net income moves although the scholarship doesn't:", len(odd), odd[:10])
print("not a number anywhere:", sum(x != x for v in got.values() for a in v if a for x in [*a[0], a[1]]))
last = len(every) - len(other)
print("homes in other states:", len(other), "with a South Carolina scholarship:", sum(year_sum["new"][i] != 0 for i in range(last, len(every))), "| net income moves:", sum(abs(got["main"][i][1] - got["new"][i][1]) > 0.01 for i in range(last, len(every))))

tree, base, failed = TREES["new"], word("base"), []
run("git", "-C", tree, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {tree!r}]
os.chdir({tree!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {base!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-2500:], flush=True)
    if result.returncode:
        failed.append(command[0])
print(f"\nSUMMARY: random homes {first[0]}, main to new moved {first[3]}, nearer {first[4]}, further {first[5]}; join to new moved {second[3]}, nearer {second[4]}, further {second[5]}; at law main {first[1]}, new {first[2]}; checks", "FAILED " + " ".join(failed) if failed else "passed")
sys.exit(1 if failed else 0)
