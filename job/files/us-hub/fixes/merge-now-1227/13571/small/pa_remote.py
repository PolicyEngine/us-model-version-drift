"""On a GitHub runner: main, the commit, and the commit joined with main, side by side on made-up homes; then the formula checks and the tests of tests.txt, each line of folders in a process of its own."""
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
    print(name, "tree", have, "is the commit's tree:" if name == "old" else "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(tree, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("head"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
WAVES = [[("main", "plain"), ("old", "plain"), ("new", "plain")], [("main", "pairs"), ("new", "pairs"), ("new", "defaults")], [("main", "settled"), ("new", "settled"), ("new", "single")]]
bad, began = [], time.time()
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        log = open(T / f"{tree}-{mode}.log", "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/pa_calc.py", CORE, {"main": MAIN, "old": OLD, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
for wave in WAVES:
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-600:].strip(), flush=True)
if not any(b.startswith("count") for b in bad):
    sys.path.insert(0, HERE)
    import pa_compare, pa_homes  # noqa: E402, E401

    if pa_compare.show(pa_homes.all_homes(), {f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave}):
        bad.append("another household, a default or a run alone changes a result")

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
    folders = line.split()
    missing = [f for f in folders if not (pathlib.Path(NEW) / f).exists()]
    if missing:
        bad.append(f"missing {missing}")
    print("##### YAML", *folders, flush=True)
    if folders and run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {folders!r}], {{'verbose': False}}))"""):
        bad.append(f"YAML {folders[0]}")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
