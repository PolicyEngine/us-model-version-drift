"""On a GitHub runner: main, the earlier commit and the new one, each joined with main, side by side on made-up homes; then the formula checks and the tests of the changed files."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
TREES = {"main": "/w/main-tree", "old": "/w/old-tree", "new": "/w/new-tree"}
MAIN, NEW = TREES["main"], TREES["new"]
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for name in ("old", "new"):
    tree = TREES[name]
    git(MAIN, "worktree", "add", "-q", "--detach", tree, word("base"))
    git(tree, "apply", "--index", str(F / f"{name}.patch"))
    have = git(tree, "write-tree")
    print(name, "tree", have, "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(tree, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("new"), "and", word("old"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
WAVES = [[(t, "together") for t in TREES], [("old", f"alone:{k}/3") for k in range(3)], [("new", f"alone:{k}/3") for k in range(3)]]
bad, began = [], time.time()
file = lambda tree, mode, end: T / f"{tree}-{mode.replace(':', '-').replace('/', '-')}.{end}"
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        log = open(file(tree, mode, "log"), "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/nm_calc.py", CORE, TREES[tree], str(file(tree, mode, "json")), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    failed = [f"count {n}" for n, p in running.items() if p.wait()]
    bad += failed
    print("wave done after", round(time.time() - began), "s", flush=True)
    for tree, mode in wave:
        print("log", tree, mode, file(tree, mode, "log").read_text()[-900:].strip(), flush=True)
    if failed:
        break
if not bad:
    sys.path.insert(0, HERE)
    import nm_compare, nm_homes  # noqa: E402, E401

    runs = {t: {} for t in TREES}
    for wave in WAVES:
        for tree, mode in wave:
            runs[tree] |= json.loads(file(tree, mode, "json").read_text())
    if nm_compare.show(nm_homes.homes(), runs):
        bad.append("comparison")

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
files = (F / "tests.txt").read_text().split()
missing = [f for f in files if not (pathlib.Path(NEW) / f).exists()]
if missing:
    bad.append(f"missing {missing}")
# Files with reforms take gigabytes together, so each has a process of its own.
for path in [f for f in files if f.endswith(".yaml")]:
    print("##### YAML", path, flush=True)
    if run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, {path!r})], {{'verbose': False}}))"""):
        bad.append(f"YAML {path}")
py = [f for f in files if f.endswith(".py")]
if py:
    print("##### Python tests", len(py), "files", flush=True)
    if run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={NEW}', *{py!r}]))"):
        bad.append("Python")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
