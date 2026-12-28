"""On a GitHub runner: main, and main joined with four commits, side by side on made-up homes; then the formula checks and the tests of tests.txt, each line of folders in a process of its own."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
NAMES = ("old", "first", "new", "wide")
TREES = {"main": "/w/main-tree", **{n: f"/w/{n}-tree" for n in NAMES}}
MAIN, NEW = TREES["main"], TREES["new"]
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for name in NAMES:
    tree = TREES[name]
    git(MAIN, "worktree", "add", "-q", "--detach", tree, word("base"))
    git(tree, "apply", "--index", str(F / f"{name}.patch"))
    have = git(tree, "write-tree")
    print(name, "tree", have, "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(tree, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("head"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
WAVES = [[("main", "plain"), ("old", "plain"), ("first", "plain")], [("new", "plain"), ("wide", "plain"), ("main", "pairs")], [("old", "pairs"), ("first", "pairs"), ("new", "pairs")], [("new", "defaults"), ("old", "single"), ("new", "single")]]
bad, began = [], time.time()
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        of = 2 if mode == "single" else 1
        for part in range(of):
            log = open(T / f"{tree}-{mode}-{part}.log", "w")
            running[f"{tree} {mode} {part}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/va_calc.py", CORE, TREES[tree], str(T / f"{tree}-{mode}-{part}.json"), mode, str(part), str(of), HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
results = {}
for wave in WAVES:
    for tree, mode in wave:
        for part in range(2 if mode == "single" else 1):
            print("log", tree, mode, (T / f"{tree}-{mode}-{part}.log").read_text()[-300:].strip().split("\n")[-1], flush=True)
            if (T / f"{tree}-{mode}-{part}.json").exists():
                results.setdefault(f"{tree} {mode}", {}).update(json.loads((T / f"{tree}-{mode}-{part}.json").read_text()))
if not any(b.startswith("count") for b in bad):
    sys.path.insert(0, HERE)
    import va_compare, va_homes  # noqa: E402, E401

    if va_compare.show(va_homes.all_homes(), results):
        bad.append("another household, a default or a run alone changes a result, or something stops")
else:
    for f in T.glob("*.log"):
        print(f.name, f.read_text()[-1500:])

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
folders = (F / "tests.txt").read_text().split()
for tree in ("old", "new"):  # the cases of the new commit on the older code too: which of them need the repairs
    here = TREES[tree]
    if tree == "old":
        test = "policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/income/va_tanf_childcare_deduction.yaml"
        (pathlib.Path(here) / test).write_text((pathlib.Path(NEW) / test).read_text())
        some = [test]
    else:
        some = folders
        missing = [f for f in folders if not (pathlib.Path(here) / f).exists()]
        if missing:
            bad.append(f"missing {missing}")
    print("##### YAML on", tree, *some, flush=True)
    rc = run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({here!r}, p) for p in {some!r}], {{'verbose': False}}))""", here)
    print("exit", rc, flush=True)
    if rc and tree == "new":
        bad.append("YAML")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
