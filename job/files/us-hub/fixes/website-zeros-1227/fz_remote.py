"""On a GitHub runner: fetch policyengine-us at one of two public commits and run fz.py on it. WHICH=main|old, REPAIR=all|plain changes has_input_for_period."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(__file__).resolve().parent, "/w/fz-tree"
SHA = {"main": "a3f3034a03ce35c30c05124ace5453e912c75d6a", "old": "adf8e54a8676db7c5f2c46bf21fdad6284bba4dd"}[os.environ.get("WHICH", "main")]
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", SHA]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
sys.path.insert(0, str(F))
import patch
patch.apply(TREE, os.environ.get("REPAIR"))
print("tree", SHA, "core", CORE.rsplit("-", 1)[-1], "repair", os.environ.get("REPAIR", "none"), flush=True)
script = {"tests": "tests.py", "tests2": "tests2.py", "names": "names.py", "names2": "names2.py", "cases": "cases.py", "ex": "ex.py"}.get(os.environ.get("MODE"), "fz.py")
code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = [{str(F / script)!r}, {TREE!r}, {str(F)!r}]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
