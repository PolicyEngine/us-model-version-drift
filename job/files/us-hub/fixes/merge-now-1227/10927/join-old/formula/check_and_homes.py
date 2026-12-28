"""On a GitHub runner: apply the change to its base commit, run policyengine-core check-formulas against that base, then compare made-up West Virginia homes before and after."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE, OLD = pathlib.Path(os.environ["PROBEDIR"]), "/w/wv-tree", "/w/wv-base"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("worktree", "add", "-q", "--detach", OLD, "HEAD")
git("apply", "--index", str(F / "change.patch"))
print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("SUMMARY: check-formulas rc", r, flush=True)
res = []
for tree, name in ((OLD, "base"), (TREE, "head")):
    bad = subprocess.run([sys.executable, "-I", "-B", str(F / "homes_run.py"), tree, CORE, f"/w/wv-{name}.json"]).returncode
    print("homes", name, "rc", bad, flush=True)
    r |= bad
    res.append(json.load(open(f"/w/wv-{name}.json")) if not bad else None)
if all(res):
    a, b = res
    assert a["homes"] == b["homes"]
    for kind in sorted({h[0] for h in a["homes"]}):
        ix = [i for i, h in enumerate(a["homes"]) if h[0] == kind]
        d = [round(b["wv_income_tax"][i] - a["wv_income_tax"][i], 2) for i in ix]
        up, down = [x for x in d if x > 0.005], [x for x in d if x < -0.005]
        print(f"KIND {kind}: homes {len(ix)}, pay more {len(up)} (largest {max(up, default=0)}), pay less {len(down)} (largest {min(down, default=0)}), sum of change {round(sum(d), 2)}")
        moved = [(i, x) for i, x in zip(ix, d) if abs(x) > 0.005]
        for i, x in sorted(moved, key=lambda t: -abs(t[1]))[:3] + sorted(moved, key=lambda t: -t[1])[:3]:
            print("   ", a["homes"][i][1:], "tax", round(a["wv_income_tax"][i], 2), "->", round(b["wv_income_tax"][i], 2), "| senior", round(a["wv_sctc"][i], 2), "->", round(b["wv_sctc"][i], 2), "| homestead", round(a["heptc"][i], 2), "->", round(b["heptc"][i], 2))
print("SUMMARY: all rc", r)
sys.exit(1 if r else 0)
