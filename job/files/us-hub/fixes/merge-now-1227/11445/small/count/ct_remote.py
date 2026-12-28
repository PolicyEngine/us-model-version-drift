"""On a GitHub runner: main, 1b13f687ec ("old") and the new commit, each joined with main, side by side on made-up homes; then the formula checks and the tests."""
import importlib.metadata, json, os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN = "/w/main-tree"
TREE = {"main": MAIN, "old": "/w/old-tree", "new": "/w/new-tree", "opt": "/w/opt-tree"}
CASES = "policyengine_us/tests/policy/baseline/gov/states/ct/oec/c4k/ct_c4k_child_charges.yaml"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
for name in ("old", "new", "opt"):
    git(MAIN, "worktree", "add", "-q", "--detach", TREE[name], word("base"))
    git(TREE[name], "apply", "--index", str(F / f"{name}.patch"))
    have = git(TREE[name], "write-tree")
    print(name, "tree", have, "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
    git(TREE[name], "commit", "-q", "--no-verify", "-m", "the change")
version = next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core")
print("ran at", word("new"), "and", word("old"), "against main", word("base"), "core", version, flush=True)

T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
WAVES = [[("main", "plain"), ("old", "plain"), ("new", "plain")], [("main", "pairs"), ("old", "pairs"), ("new", "pairs")], [("new", "defaults"), ("new", "single"), ("opt", "plain")], [("opt", "pairs")]]
bad, began = [], time.time()
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        log = open(T / f"{tree}-{mode}.log", "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/ct_calc.py", CORE, TREE[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-900:].strip(), flush=True)
if not bad:
    sys.path.insert(0, HERE)
    import ct_compare  # noqa: E402
    bad += ct_compare.show({f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave})

def run(code, tree=TREE["new"], **more):
    return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], **more)


print("##### formula and rules checks against main", flush=True)
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())").returncode
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))

yaml_code = lambda paths: f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), {paths!r}, {{'verbose': False}}))"""
files = (F / "tests.txt").read_text().split()
missing = [f for f in files if not (pathlib.Path(TREE["new"]) / f).exists()]
if missing:
    bad.append(f"missing {missing}")
yaml = [f for f in files if not f.endswith(".py") and "/code_health" not in f]
print("#####", len(yaml), "YAML folders", *yaml, flush=True)
if run(yaml_code([f"{TREE['new']}/{p}" for p in yaml])).returncode:
    bad.append("YAML")
print("##### the new commit's own cases on 1b13f687ec: the ones that fail are the repairs", flush=True)
shutil.copy(f"{TREE['new']}/{CASES}", f"{TREE['old']}/{CASES}")
r = run(yaml_code([f"{TREE['old']}/{CASES}"]), TREE["old"], capture_output=True, text=True)
print("\n".join(line[:220] for line in r.stdout.splitlines() if "passed" in line or "FAILED" in line)[-3000:], flush=True)
C4K = "policyengine_us/tests/policy/baseline/gov/states/ct/oec/c4k"
print("##### the optional commit's Care 4 Kids folder", flush=True)
if run(yaml_code([f"{TREE['opt']}/{C4K}"]), TREE["opt"]).returncode:
    bad.append("YAML of the optional commit")
py = [f for f in files if f not in yaml]
print("##### Python tests", *py, flush=True)
if run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '-W', 'ignore', '--rootdir={TREE['new']}', *{py!r}]))").returncode:
    bad.append("Python")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(map(str, bad)) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
