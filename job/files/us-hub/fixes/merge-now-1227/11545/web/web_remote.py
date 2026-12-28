"""On a GitHub runner: work out the same made-up homes on main, with the change, and with the change plus one or two small repairs; then the Virginia test folder."""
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
head = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
def run(label):
    global bad
    bad |= subprocess.run([sys.executable, "-I", "-B", "-c", head + f"sys.argv = ['one', {label!r}]\n" + one]).returncode
TESTS = "policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf"
def tests(label):
    code = head + "from policyengine_core.scripts.policyengine_command import main\n" + f"sys.argv = ['policyengine-core', 'test', {TESTS!r}, '-c', 'policyengine_us']\nsys.exit(main())\n"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    text = (done.stdout + done.stderr).splitlines()
    print("TESTS", label, "exit", done.returncode, "|", "\n".join([l for l in text if "FAILED" in l or "Error" in l][:25] + text[-3:]), flush=True)
run("MAIN")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
run("CHANGE")
tests("CHANGE")
p = pathlib.Path(TREE) / "policyengine_us/variables/gov/states/va/dss/tanf/income/va_tanf_childcare_deduction.py"
t = p.read_text(); assert t.count("itemized = costs != -1\n") == 1
t = t.replace("itemized = costs != -1\n", "itemized = costs >= 0\n"); p.write_text(t)
run("CHANGE+A")
tests("CHANGE+A")
old = "        inferred_part_time = spm_unit.project(spm_unit.any(caretaker & part_time))\n"; assert t.count(old) == 1
new = ("        works = where(monthly_hours >= 0, monthly_hours > 0, weekly_hours > 0)\n"
       "        inferred_part_time = spm_unit.project(\n"
       "            spm_unit.any(caretaker & part_time)\n"
       "            & ~spm_unit.any(caretaker & works & ~part_time)\n"
       "        )\n")
p.write_text(t.replace(old, new))
run("CHANGE+A+B")
tests("CHANGE+A+B")
print("SUMMARY", "FAILED" if bad else "passed")
sys.exit(1 if bad else 0)
