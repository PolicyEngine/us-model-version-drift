"""On a GitHub runner: the usual test files, then the formula check against the base commit, then a household probe at the new commit and at the base."""
import os, pathlib, runpy, subprocess, sys
F = pathlib.Path(os.environ["PROBEDIR"]); AT = os.environ.get("AT", "head")
CORE = next(p for p in sys.path if "/runtime/core-" in p); TREE = "/w/change-tree"; BASE = "/w/base-tree"
base = (F / "base").read_text().split()[0]
here = pathlib.Path(__file__).resolve().parent
code = 0
try:
    runpy.run_path(str(next(p for p in (F.parents[3] / "scripts/gh_run/local_remote.py", here / "local_remote.py") if p.exists())), run_name="__main__")
except SystemExit as stop:
    code = 1 if stop.code else 0
def core(words):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', *{words!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True)
    print("##### policyengine-core", *words, "-> exit", r.returncode); print("\n".join((r.stdout + r.stderr).splitlines()[-14:]), flush=True)
    return r.returncode
formula = core(["check-formulas", "--base-ref", base])
rules = core(["rules", "guard", "--base-ref", base])
subprocess.run(["git", "-C", TREE, "worktree", "add", "-q", "--detach", BASE, base], check=True)
probe = 0
for script in ("probe.py", "households.py"):
    for name, tree in (("new commit", TREE), ("main", BASE)):
        print(f"##### {script} at {name}", flush=True)
        r = subprocess.run([sys.executable, "-I", "-B", "-W", "ignore", "-c", f"import runpy, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nsys.argv = [{script!r}, {name!r}]\nrunpy.run_path({str(here / script)!r}, run_name='__main__')"], capture_output=True, text=True)
        print("\n".join(r.stdout.splitlines()[-70:])); print("\n".join(r.stderr.splitlines()[-6:]) if r.returncode else "", flush=True)
        probe |= bool(r.returncode)
print("SUMMARY ALL: tests", "FAILED" if code else "passed", "| formula check exit", formula, "| rules guard exit", rules, "| probe", "FAILED" if probe else "ran")
sys.exit(1 if code or formula or probe else 0)
