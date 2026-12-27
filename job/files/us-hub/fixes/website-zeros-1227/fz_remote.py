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
if os.environ.get("REPAIR"):
    general = pathlib.Path(TREE) / "policyengine_us/tools/general.py"
    text = general.read_text()
    old = "            return (variable, branch_name, period) in input_keys\n"
    assert text.count(old) == 1, text.count(old)
    only = "holder.variable.is_input_variable() and " if os.environ["REPAIR"] == "plain" else ""
    new = f"""            if (variable, branch_name, period) not in input_keys:
                return False
            stored = np.asarray(holder.get_array(period, branch_name))
            blank = np.asarray(holder.variable.default_array(1))[0]
            return not ({only}bool(np.all(stored == blank)))
"""
    general.write_text(text.replace(old, new))
    if "import numpy as np" not in text:
        general.write_text("import numpy as np\n" + general.read_text())
print("tree", SHA, "core", CORE.rsplit("-", 1)[-1], "repair", os.environ.get("REPAIR", "none"), flush=True)
script = "tests.py" if os.environ.get("MODE") == "tests" else "fz.py"
code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = [{str(F / script)!r}, {TREE!r}, {str(F)!r}]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
