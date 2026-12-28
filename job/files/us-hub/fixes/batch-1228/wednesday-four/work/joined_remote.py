"""On a GitHub runner: the listed tests at the commit (local_remote.py as it is), then main's two checks of formulas and rules on the same tree."""
import os, runpy, subprocess, sys

CORE, TREE = next(p for p in sys.path if "/runtime/core-" in p), "/w/change-tree"
code = 0
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
except SystemExit as end:
    code = end.code if isinstance(end.code, int) else 1
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=test", "-c", "user.email=test@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
base = git("rev-parse", "HEAD")
git("commit", "-q", "--no-verify", "-m", "change")
print("##### checks against", base, "tree", git("rev-parse", "HEAD^{tree}"), "files", len(git("diff", "--name-only", base, "HEAD").splitlines()), flush=True)
for words in (["check-formulas"], ["rules", "guard"]):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = {['policyengine-core', *words, '--base-ref', base]!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"]).returncode
    print("SUMMARY:", " ".join(words), "passed" if r == 0 else f"FAILED, code {r}", flush=True)
    code = code or r
sys.exit(code)
