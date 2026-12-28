"""On a GitHub runner: main, the earlier commit as it stands, the same joined with main, and the new commit, side by side on made-up homes; then the formula checks and the tests."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN, OLD, JOIN, NEW = "/w/main-tree", "/w/old-tree", "/w/join-tree", "/w/new-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("old")]).returncode:
        break
    time.sleep(20)
git(MAIN, "worktree", "add", "-q", "--detach", OLD, word("old"))
print("old stands at", git(OLD, "rev-parse", "HEAD"), flush=True)
for tree, name in ((JOIN, "join"), (NEW, "new")):
    git(MAIN, "worktree", "add", "-q", "--detach", tree, word("base"))
    git(tree, "apply", "--index", str(F / f"{name}.patch"))
    have = git(tree, "write-tree")
    print(name, "tree", have, "is the commit's tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(tree, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("new"), "and", word("join"), "and", word("old"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
WAVES = [[("main", "plain"), ("old", "plain"), ("join", "plain")], [("new", "plain"), ("main", "pairs"), ("old", "pairs")], [("join", "pairs"), ("new", "pairs"), ("new", "defaults")], [("new", "single"), ("new", "duo")]]
bad, began = [], time.time()
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        name = f"{tree} {mode}"
        log = open(T / f"{tree}-{mode}.log", "w")
        running[name] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/va_calc.py", CORE, {"main": MAIN, "old": OLD, "join": JOIN, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
for wave in WAVES:
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-2500 if mode == "plain" and tree == "new" else -500:].strip(), flush=True)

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
yaml = [f for f in files if not f.endswith(".py") and "/code_health" not in f]
print("#####", len(yaml), "YAML folders", *yaml, flush=True)
if run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {yaml!r}], {{'verbose': False}}))"""):
    bad.append("YAML")
py = [f for f in files if f not in yaml]
print("##### Python tests", *py, flush=True)
if py and run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '-W', 'ignore', '--rootdir={NEW}', *{py!r}]))"):
    bad.append("Python")

if not any(b.startswith("count") for b in bad):
    sys.path.insert(0, HERE)
    import va_compare, va_homes  # noqa: E402, E401

    if va_compare.show(va_homes.all_homes(), {f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave}):
        bad.append("comparison")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
