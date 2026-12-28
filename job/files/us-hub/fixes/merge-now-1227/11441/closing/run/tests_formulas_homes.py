"""On a GitHub runner: the named tests at the change, main's formula and registry checks, then eleven families on three versions of the code."""
import json, os, pathlib, runpy, shutil, subprocess, sys

code = 0
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
except SystemExit as stop:
    code = stop.code if isinstance(stop.code, int) else 1
    print("tests ended with", stop.code, flush=True)
core = next(p for p in sys.path if "/runtime/core-" in p)
folder, tree = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda name: (folder / name).read_text().split()[0]
base = word("base")


def git(where, *a):
    return subprocess.run(["git", "-C", where, "-c", "user.name=test", "-c", "user.email=test@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()


print("tree still the commit's:", git(tree, "write-tree") == word("tree.txt"), flush=True)
git(tree, "commit", "-q", "-m", "change")
for command in (["check-formulas", "--base-ref", base], ["rules", "guard", "--base-ref", base]):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['policyengine-core', *{command!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"])
    print("SUMMARY:", " ".join(command[:2]), "passed" if not done.returncode else f"FAILED rc {done.returncode}", flush=True)
    code = code or done.returncode

joined, before = "/w/joined-tree", "/w/before-tree"
shutil.copytree(tree, joined, symlinks=True)
git(joined, "apply", "--index", str(folder / "joined.patch"))
print("joined tree right:", git(joined, "write-tree") == word("joined.tree"), flush=True)
subprocess.run(["git", "init", "-q", before], check=True)
git(before, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("before.base"))
git(before, "checkout", "-q", "FETCH_HEAD")
git(before, "apply", "--index", str(folder / "before.patch"))
print("earlier commit's tree right:", git(before, "write-tree") == word("before.tree"), flush=True)
amounts = {}
for label, where in (("now", tree), ("joined", joined), ("before", before)):
    out = f"/w/homes-{label}.json"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import runpy, sys\nsys.path[:0] = [{core!r}, {where!r}]\nsys.argv = ['calc_homes.py', {out!r}, {str(folder)!r}]\nrunpy.run_path({str(folder / 'calc_homes.py')!r}, run_name='__main__')"])
    print(label, "rc", done.returncode, flush=True)
    code = code or done.returncode
    amounts[label] = json.load(open(out)) if not done.returncode else {}
bad = 0
for name, now in amounts["now"].items():
    print("HOME", name)
    for variable, values in now.items():
        numbers = [float(v) for v in values]
        shown = numbers[0] if len(set(numbers)) == 1 else numbers
        same = {label: amounts[label].get(name, {}).get(variable) == values for label in ("joined", "before")}
        print("   ", variable, shown, "| same as before the rewrite:", same["joined"], "| same as the earlier commit:", same["before"])
        if not same["before"]:
            print("        earlier commit:", amounts["before"].get(name, {}).get(variable))
        bad += not same["joined"]
        bad += not same["before"] and not name.startswith("11")
print("SUMMARY: homes", "all equal" if not bad else f"{bad} rows differ", flush=True)
sys.exit(code or (1 if bad else 0))
