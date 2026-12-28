"""On a GitHub runner: main, the earlier commit and the new commit (each joined with main) side by side on made-up homes; then the formula checks and the tests of tests.txt."""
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
print("ran at", word("head"), "and", word("earlier"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
bad, began = [], time.time()
if not os.environ.get("NOCOUNT"):
    T = pathlib.Path("/w/count")
    T.mkdir(exist_ok=True)
    running = {n: subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/calc.py", CORE, tree, str(T / f"{n}.json"), n, HERE], stdout=open(T / f"{n}.log", "w"), stderr=subprocess.STDOUT, cwd="/w") for n, tree in (("main", MAIN), ("old", OLD), ("new", NEW))}
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    for n in running:
        print("log", n, (T / f"{n}.log").read_text()[-1500:].strip(), flush=True)
    if not bad:
        sys.path.insert(0, HERE)
        import compare, homes
        if compare.show(homes.all_homes(), {n: json.loads((T / f"{n}.json").read_text()) for n in running}, homes.MONEY):
            bad.append("another household or a default changes a result")
    print("count done after", round(time.time() - began), "s", flush=True)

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
files = (F / "tests.txt").read_text().split()
missing = [f for f in files if not (pathlib.Path(NEW) / f).exists()]
if missing:
    bad.append(f"missing {missing}")
yaml, py = [f for f in files if not f.endswith(".py") and "code_health" not in f], [f for f in files if f.endswith(".py") or "code_health" in f]
print("##### YAML", len(yaml), "folders or files, in one command", flush=True)
if yaml and run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {yaml!r}], {{'verbose': False}}))"""):
    bad.append("YAML")
print("##### Python", len(py), "folders or files, in one command, after", round(time.time() - began), "s", flush=True)
if py and run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={NEW}', *{py!r}]))"):
    bad.append("Python")
for f in (F / "late.txt").read_text().split() if (F / "late.txt").exists() else []:  # reform cases, one file a process, because each reform keeps its memory
    print("##### late", f, flush=True)
    if run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, {f!r})], {{'verbose': False}}))"""):
        bad.append(f)
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
