"""On a GitHub runner: fetch named commits of policyengine-us, apply a patch to one of them if wanted, and run a worker script in each, one after the other."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
WORKER = os.environ["WORKER"]
AFTER = os.environ.get("AFTER", "")
bad = 0
for name in os.environ["AT_LIST"].split():
    tree = f"/w/tree-{name}"
    sha = (F / ("base" if name == "head" else name)).read_text().split()[0]
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "head":
        git("apply", "--index", str(F / "change.patch"))
        same = git("write-tree") == (F / "tree.txt").read_text().split()[0]
        print("the tree is the new commit's tree:", same, flush=True)
        if not same:
            sys.exit("another tree")
    print("#####", name, (F / name).read_text().split()[0], "core", CORE.rsplit("core-")[-1], flush=True)
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = [{WORKER!r}, {name!r}]\nrunpy.run_path({str(F / WORKER)!r}, run_name='__main__')"
    bad |= subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode != 0
    if name == "head":  # main's rules for formulas, against the commit where the pull request starts
        start = (F / "main").read_text().split()[0]
        subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", start])
        code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {tree!r}]
os.chdir({tree!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {start!r}]
sys.exit(entry.load()())"""
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        print("CHECK-FORMULAS rc", done.returncode, "\n" + (done.stdout + done.stderr)[-2500:], flush=True)
if AFTER:
    bad |= subprocess.run([sys.executable, "-I", "-B", str(F / AFTER)]).returncode != 0
sys.exit(bad)
