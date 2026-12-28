"""On a GitHub runner: main, 56d50c2129 joined with main and the new commit joined with main, side by side on made-up homes; then the formula checks and the tests of tests.txt, each line in a process of its own."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN, OLD, NEW = "/w/main-tree", "/w/old-tree", "/w/new-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for tree, name in ((OLD, "old"), (NEW, "new")):
    git(MAIN, "worktree", "add", "-q", "--detach", tree, word("base"))
    git(tree, "apply", "--index", str(F / f"{name}.patch"))
    have = git(tree, "write-tree")
    print(name, "tree", have, "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(tree, "commit", "-q", "--no-verify", "-m", "the change")
version = next(line for line in (pathlib.Path(NEW) / "pyproject.toml").read_text().splitlines() if line.startswith("version"))
print("ran at", word("head"), "against main", word("base"), version, "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
bad, began = [], time.time()
if (F / "count").exists():
    T = pathlib.Path("/w/count")
    T.mkdir(exist_ok=True)
    WAVES = [[("main", "plain"), ("old", "plain"), ("new", "plain")], [("main", "pairs"), ("new", "pairs"), ("new", "defaults")], [("main", "entries"), ("old", "entries"), ("new", "entries")]]
    for wave in WAVES:
        running = {}
        for tree, mode in wave:
            log = open(T / f"{tree}-{mode}.log", "w")
            running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/ne_calc.py", CORE, {"main": MAIN, "old": OLD, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
        bad += [f"count {n}" for n, p in running.items() if p.wait()]
        print("wave done after", round(time.time() - began), "s", flush=True)
    for wave in WAVES:
        for tree, mode in wave:
            print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-600:].strip(), flush=True)
    if not any(b.startswith("count") for b in bad):
        sys.path.insert(0, HERE)
        import ne_compare, ne_homes  # noqa: E402, E401

        if ne_compare.show(ne_homes.all_homes(), {f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave}):
            bad.append("another household or a default changes a result")

run = lambda code, tree=NEW: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]).returncode
print("##### formula and rules checks against main", flush=True)
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))
for line in (F / "tests.txt").read_text().splitlines():  # one process for each line, so that the memory is given back
    paths = line.split()
    missing = [f for f in paths if not (pathlib.Path(NEW) / f).exists()]
    if missing:
        bad.append(f"missing {missing}")
    python = [p for p in paths if p.endswith(".py") or p.endswith("code_health")]
    folders = [p for p in paths if p not in python]
    print("##### tests", *paths, flush=True)
    if folders and run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {folders!r}], {{'verbose': False}}))"""):
        bad.append(f"YAML {folders[0]}")
    if python and run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={NEW}', *{python!r}]))"):
        bad.append(f"Python {python[0]}")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
