"""On a GitHub runner: main and the change side by side on made-up homes, then the change's tests, on the exact tree of the commit."""
import collections, importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
NEW, OLD = "/w/change-tree", "/w/main-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", NEW, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", NEW], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", NEW, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("worktree", "add", "-q", "--detach", OLD, word("base"))
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "--no-verify", "-m", "the change")
print("ran at head", word("head"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
jobs = {}
for name, tree, mode in (("main", OLD, "plain"), ("now", NEW, "plain"), ("defaults", NEW, "defaults"), ("main_defaults", OLD, "defaults"), ("alone", NEW, "alone")):
    jobs[name] = (tree, mode)


def start(name):
    tree, mode = jobs[name]
    log = open(T / f"{name}.log", "w")
    return subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/pa_calc.py", CORE, tree, str(T / f"{name}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")


bad = []
running = {n: start(n) for n in ("main", "now")}
wait = lambda: [bad.append(f"count {n}") for n, p in running.items() if p.wait()]
wait()
running = {n: start(n) for n in ("defaults", "main_defaults", "alone")}

run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {NEW!r}]\nos.chdir({NEW!r})\n" + code]).returncode
print("##### formula and rules checks against main", flush=True)
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))
wait()

sys.path.insert(0, HERE)
import pa_homes as K  # noqa: E402
import pa_compare  # noqa: E402

for n in jobs:
    print("log", n, (T / f"{n}.log").read_text()[-4500:].strip(), flush=True)
have = {n: json.loads((T / f"{n}.json").read_text()) for n in jobs if (T / f"{n}.json").exists()}
if "main" in have and "now" in have:
    if pa_compare.show(K.all_homes(), have):
        bad.append("comparison")

files = (F / "tests.txt").read_text().split() if (F / "tests.txt").exists() else []
yaml = [f for f in files if "/policy/" in f]
missing = [f for f in files if not (pathlib.Path(NEW) / f).exists()]
if missing:
    bad.append(f"missing {missing}")


def cases(tree, paths):
    return subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {tree!r}]
os.chdir({tree!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), {paths!r}, {{'verbose': False}}))"""]).returncode


if yaml:
    print("#####", len(yaml), "YAML folders", *yaml, flush=True)
    if cases(NEW, [os.path.join(NEW, p) for p in yaml]):
        bad.append("YAML")
py = [f for f in files if "/policy/" not in f]
if py:
    print("##### Python tests", *py, flush=True)
    if run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '-W', 'ignore', '--rootdir={NEW}', *{py!r}]))"):
        bad.append("Python")
if (F / "onmain.txt").exists():
    names = (F / "onmain.txt").read_text().split()
    print("##### the change's case files on main, for information", *names, flush=True)
    for n in names:
        to = pathlib.Path(OLD) / n
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_text((pathlib.Path(NEW) / n).read_text())
    print("exit", cases(OLD, [os.path.join(OLD, n) for n in names]), flush=True)
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
