"""On a GitHub runner: the made-up homes on main and with the change, then the tests, core's formula check and the rules guard."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
say = lambda *a: print("#####", *a, flush=True)
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
START = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", START + code]).returncode


def script(name, *args):
    return run(f"sys.path.insert(0, {str(F)!r})\nimport runpy\nsys.argv = {[name, *args]!r}\nrunpy.run_path({str(F / name)!r}, run_name='__main__')")


def yaml(*names):
    return run(f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {list(names)!r}], {{'verbose': False}}))""")


bad = []
version = next(l for l in (pathlib.Path(TREE) / "pyproject.toml").read_text().splitlines() if l.startswith("version"))
say("main", git("rev-parse", "HEAD"), version, "core", CORE.rsplit("-", 1)[1])
if script("calc.py", "/tmp/b11146-before.json", "main"):
    bad.append("homes-main")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
say("tree", have, "is the commit's tree:", have == word("tree.txt"), "commit", word("head"))
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "-m", "change")
if script("calc.py", "/tmp/b11146-after.json", "change") or script("compare.py", "/tmp/b11146-before.json", "/tmp/b11146-after.json"):
    bad.append("homes-change")
for line in (F / "groups.txt").read_text().splitlines():
    names = line.split()
    if not names:
        continue
    say("group", *names)
    began = time.time()
    if names[0].endswith(".py") or names[0].endswith("code_health"):
        code = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={TREE}', *{names!r}]))")
    else:
        code = yaml(*names)
    say("GROUP rc", code, names[0], round(time.time() - began), "s")
    if code:
        bad.append(names[0])
for command in (["check-formulas"], ["rules", "guard"]):
    code = run(f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())""")
    say("CHECK rc", code, *command)
    if code:
        bad.append(command[0])
print("SUMMARY:", "FAILED " + " ".join(bad) if bad else "all passed")
sys.exit(1 if bad else 0)
