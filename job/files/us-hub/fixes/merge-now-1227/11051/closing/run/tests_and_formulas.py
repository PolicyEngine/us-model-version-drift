"""On a GitHub runner: the named test files (local_remote.py), then core's formula check of the same change against its base."""
import os, runpy, subprocess, sys

code = 0
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
except SystemExit as stop:
    code = stop.code if isinstance(stop.code, int) else 1
    print("tests ended with", stop.code, flush=True)
core = next(p for p in sys.path if "/runtime/core-" in p)
tree = "/w/change-tree"
base = open(os.environ["PROBEDIR"] + "/base").read().split()[0]
git = ["git", "-C", tree, "-c", "user.name=test", "-c", "user.email=test@example.org"]
subprocess.run([*git, "commit", "-q", "-m", "change"], check=True)
for command in (["check-formulas", "--base-ref", base], ["rules", "guard", "--base-ref", base]):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['policyengine-core', *{command!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"])
    print("SUMMARY:", " ".join(command[:2]), "passed" if not done.returncode else f"FAILED rc {done.returncode}", flush=True)
    code = code or done.returncode
sys.exit(code)
