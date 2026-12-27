"""On a GitHub runner: work out the same made-up homes on main, with the change and with the change plus one line."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
one = (F / "one.py").read_text()
bad = 0
def run(label):
    global bad
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['one', {label!r}]\n" + one
    bad |= subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
run("MAIN")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
run("CHANGE")
p = pathlib.Path(TREE) / "policyengine_us/variables/gov/states/id/tafi/eligibility/id_tafi_age.py"
t = p.read_text(); assert t.count("    definition_period = MONTH\n") == 1
p.write_text(t.replace("    definition_period = MONTH\n", "    definition_period = MONTH\n    quantity_type = STOCK\n"))
run("CHANGE+LINE")
print("SUMMARY", "FAILED" if bad else "passed")
sys.exit(1 if bad else 0)
