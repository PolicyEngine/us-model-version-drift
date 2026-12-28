"""On a GitHub runner: the formula check, 1,000 drawn students on main, on the change without the repairs and on the change, then the tests."""
import os, pathlib, runpy, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
work = pathlib.Path("/w/draw")
work.mkdir(exist_ok=True)
for name in ("homes.py", "rule.py", "calc.py", "compare.py", "named.py"):
    shutil.copy(F / name, work / name)
shutil.copy(F / "rule.py", work / "rule_status.py")
trees = {}
for name, patch in (("main", None), ("joined", "joined.patch"), ("now", "change.patch")):
    tree = trees[name] = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(F / patch))
    if name == "now":
        print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
        git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {trees['now']!r}]\nos.chdir({trees['now']!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
print("##### FORMULA CHECK rc", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)
print("##### DRAWS", flush=True)
clean = [sys.executable, "-B"]
subprocess.run([*clean, str(work / "homes.py"), str(work / "drawn_students.json")], check=True)
for name, tree in trees.items():
    print("--", name, flush=True)
    print("rc", subprocess.run([*clean, str(work / "calc.py"), CORE, tree, str(work / "drawn_students.json"), str(work / f"students_{name}.json")]).returncode, flush=True)
print("compare rc", subprocess.run([*clean, str(work / "compare.py"), str(work / "drawn_students.json"), *(str(work / f"students_{n}.json") for n in trees)]).returncode, flush=True)
print("##### NAMED HOUSEHOLDS", flush=True)
import json
for name in ("main", "now"):
    print("rc", subprocess.run([*clean, str(work / "named.py"), CORE, trees[name], str(work / f"named_{name}.json")]).returncode, flush=True)
before, after = (json.load(open(work / f"named_{n}.json")) for n in ("main", "now"))
for (label, b, law), (_, a, _) in zip(before, after):
    print(f"{label} | main {b:,.0f} | now {a:,.0f} | law {law if law is None else format(law, ',')}", flush=True)
print("##### TESTS", flush=True)
runpy.run_path(os.environ["LOCALREMOTE"], run_name="__main__")
