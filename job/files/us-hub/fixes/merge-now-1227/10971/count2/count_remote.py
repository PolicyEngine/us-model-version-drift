"""On a GitHub runner: the formula check of main's pull requests, and made-up Texas homes at a base commit and at a local commit, against a hand rule."""
import importlib.metadata, json, os, pathlib, shutil, subprocess, sys, time
from collections import Counter

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
sys.path.insert(0, str(F))
from homes import draw, law, part_a  # noqa: E402

word = lambda n: (F / n).read_text().split()[0]
HEAD, BASE = "/w/change-tree", "/w/base-tree"
def git(*a, at=HEAD):
    done = subprocess.run(["git", "-C", at, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], capture_output=True, text=True)
    assert not done.returncode, (a, done.stderr[-500:])
    return done.stdout.strip()
subprocess.run(["git", "init", "-q", HEAD], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", HEAD, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("worktree", "add", "-q", "--detach", BASE, "HEAD")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), "base", word("base"), "head", word("head"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "--no-verify", "-m", "the change")
print("version", [l for l in pathlib.Path(HEAD, "pyproject.toml").read_text().splitlines() if l.startswith("version")], "core", CORE, flush=True)
bad = 0
found = next(d for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core")
module, name = next(e for e in found.entry_points if e.name == "policyengine-core").value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", "HEAD^1"]
    code = f"import sys\nsys.path[:0] = {[CORE, HEAD]!r}\nsys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, cwd=HEAD, timeout=900)
    print("#####", " ".join(argv), "core", found.version, "exit", done.returncode, "\n", done.stdout[-2500:], done.stderr[-1500:], flush=True)
    bad |= bool(done.returncode)
res = {}
for label, tree in (("main", BASE), ("now", HEAD)):
    code = f"import sys, runpy\nsys.path[:0] = {[CORE, tree, str(F)]!r}\nsys.argv = ['worker.py', '/tmp/{label}.json']\nrunpy.run_path({str(F / 'worker.py')!r}, run_name='__main__')"
    began = time.time()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=tree)
    print(label, "exit", done.returncode, round(time.time() - began), "s", flush=True)
    if done.returncode:
        sys.exit("a simulation failed")
    res[label] = json.load(open(f"/tmp/{label}.json"))
homes = draw()
YEARS = (2016, 2025, 2026)
print("homes", len(homes), "home-years", len(res["now"]), Counter(h["set"] for h in homes))
moved = [k for k in res["now"] if abs(res["now"][k][0] - res["main"][k][0]) > 0.005]
print("home-years that move:", len(moved), "of them enrolled:", sum(homes[int(k.split(":")[0])]["enrolled"] for k in moved),
      "| tanf differs from tx_tanf:", sum(abs(r[k][0] - r[k][2]) > 0.02 for r in res.values() for k in r))
hand = Counter()
for k in res["now"]:   # does the model's answer to Part A match the hand rule, with 25 percent of needs and with the whole-dollar chart?
    i, year = k.split(":")
    h = homes[int(i)]
    if h["enrolled"]:
        continue
    for label in res:
        months, model, right = res[label][k][1], part_a(h, "model"), part_a(h, "law")
        hand[label, year, "below 25% and at most the chart figure (what the change means to do)", months == 12 * model] += 1
        hand[label, year, "at most the chart figure (law)", months == 12 * right] += 1
        if label == "now" and months != 12 * model:
            print("   not as by hand:", k, h, res[label][k])
print("applicants, months that pass the recognizable needs test against the hand rule (True: same answer):")
for key in sorted(hand):
    print("  ", key, hand[key])
for view in ("january", "monthly", "used up"):
    print("##### yearly amount by hand, view:", view)
    for group in ("random", "aimed", "limits", "partner", "exactly at a limit"):
        for year in YEARS:
            near = far = same = 0; sn = sf = mn = mf = 0.0; rows = []
            for k in moved:
                i, y = k.split(":")
                h = homes[int(i)]
                if (h["set"] if not part_a(h, "at") else "exactly at a limit") != group or int(y) != year:
                    continue
                right = float(law(h, year, view)); a, b = res["main"][k][0], res["now"][k][0]
                d = abs(a - right) - abs(b - right)
                if d > 0.005: near += 1; sn += d; mn = max(mn, d)
                elif d < -0.005: far += 1; sf -= d; mf = max(mf, -d); rows.append((k, h, a, b, right))
                else: same += 1
            print(f"{group:8} {year} moves {near + far + same:4} nearer {near:4} by {sn:10.2f} at most {mn:8.2f} | further {far:3} by {sf:9.2f} at most {mf:8.2f} | same {same}")
            if view == "january":
                for k, h, a, b, right in rows[:40]:
                    print("   further:", k, "adults", h["adults"], "children", h["kids"], "wages", [c / 100 for c in h["wages"]], "care", h["care"] / 100, "other", h["other"] / 100, "main", a, "now", b, "law", right, "passes by law", part_a(h))
print("home-years that lose:", [(k, res["main"][k][0], res["now"][k][0]) for k in moved if res["now"][k][0] < res["main"][k][0]][:60])
print("##### moved, by family (adults, children), all sets: number, main, now, law of view january, SNAP main and now")
by = {}
for k in moved:
    i, y = k.split(":"); h = homes[int(i)]
    r = by.setdefault((h["adults"], len(h["kids"]), y), [0, 0, 0, 0, 0, 0])
    for n, x in enumerate((1, res["main"][k][0], res["now"][k][0], float(law(h, int(y), "january")), res["main"][k][3], res["now"][k][3])): r[n] += x
for key in sorted(by): print("  ", key, by[key][0], *[round(x / by[key][0], 2) for x in by[key][1:]])
print("##### limits and partner homes: id, adults, children, wages, passes by hand (this change, law, form), months passed main and now, year main, now, law january, first month now")
for k in res["now"]:
    i, y = k.split(":"); h = homes[int(i)]
    if h["set"] in ("limits", "partner") and y == "2026" and len(h["kids"]) <= 3:
        a, b = res["main"][k], res["now"][k]
        print("  ", i, h["adults"], len(h["kids"]), h["wages"][0] / 100, h["other"] / 100, part_a(h, "model"), part_a(h), part_a(h, "form"), a[1], b[1], a[0], b[0], float(law(h, 2026, "january")), b[4])
print("SUMMARY:", "formula check FAILED" if bad else "formula check passed")
sys.exit(1 if bad else 0)
