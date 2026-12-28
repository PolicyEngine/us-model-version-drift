"""On a GitHub runner: the starting commit and the two repairs side by side on made-up homes, then the tests, on the exact tree of the commit."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
NEW, OLD = "/w/change-tree", "/w/start-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", NEW, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", NEW], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", NEW, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
for name in ("start", "change"):
    git("apply", "--index", str(F / f"{name}.patch"))
    have = git("write-tree")
    print("tree", have, f"is the {name} commit's tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git("commit", "-q", "--no-verify", "-m", name)
    if name == "start":
        START = git("rev-parse", "HEAD")
        git("worktree", "add", "-q", "--detach", OLD, START)
print("ran at head", word("head"), "against the starting commit", word("start"), "on main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
jobs = {"before": (OLD, "plain"), "now": (NEW, "plain"), "defaults": (NEW, "defaults"), "alone": (NEW, "alone")}


def start(name):
    tree, mode = jobs[name]
    log = open(T / f"{name}.log", "w")
    return subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/mp_calc.py", CORE, tree, str(T / f"{name}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")


bad = []


def together(names):
    running = {n: start(n) for n in names}
    for n, p in running.items():
        if p.wait():
            bad.append(f"count {n}")


together(("before", "now"))
together(("defaults", "alone"))
for n in jobs:
    print("log", n, (T / f"{n}.log").read_text()[-1800:].strip(), flush=True)
sys.path.insert(0, HERE)
import mp_homes as H  # noqa: E402
import mp_compare  # noqa: E402

if not bad:
    bad += mp_compare.show(H.all_homes(), {n: json.loads((T / f"{n}.json").read_text()) for n in jobs})
sys.stdout.flush()

run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {NEW!r}]\nos.chdir({NEW!r})\n" + code]).returncode
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    for label, ref in (("main", word("base")), ("the starting commit", START)):
        argv = ["policyengine-core", *words, "--base-ref", ref]
        rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
        print("#####", " ".join(words), "against", label, "exit", rc, flush=True)
        if rc:
            bad.append(" ".join(words) + " against " + label)
files = (F / "tests.txt").read_text().split()
yaml = [f for f in files if "/policy/" in f]
print("#####", len(yaml), "YAML folders", *yaml, flush=True)
missing = [f for f in files if not (pathlib.Path(NEW) / f).exists()]
if missing:
    bad.append(f"missing {missing}")
if run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {yaml!r}], {{'verbose': False}}))"""):
    bad.append("YAML")
py = [f for f in files if "/policy/" not in f]
print("##### Python tests", *py, flush=True)
if py and run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '-W', 'ignore', '--rootdir={NEW}', *{py!r}]))"):
    bad.append("Python")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
