"""On a GitHub runner: the named tests at the exact commit, then the made-up homes at main, at the earlier commit and at the new one, then core's formula check and rules guard."""
import importlib.metadata, json, os, pathlib, runpy, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, NEW, MAIN, OLD = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree", "/w/main-tree", "/w/old-tree"
HERE = str(pathlib.Path(__file__).resolve().parent)
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
print("core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/local_remote.py", run_name="__main__")
    tests = 0
except SystemExit as stop:
    tests = stop.code
bad = ["tests"] if tests else []
git(NEW, "worktree", "add", "-q", "--detach", MAIN, word("base"))
git(NEW, "worktree", "add", "-q", "--detach", OLD, word("base"))
git(OLD, "apply", "--index", str(F / "old.patch"))
print("earlier commit", word("old"), "tree equal:", git(OLD, "write-tree") == word("old.tree"), flush=True)
if git(OLD, "write-tree") != word("old.tree"):
    sys.exit("another earlier tree")
T = pathlib.Path("/w/count"); T.mkdir(exist_ok=True); began = time.time()
WAVES = [[("main", "plain"), ("old", "plain")], [("new", "plain"), ("new", "pairs")], [("main", "pairs"), ("old", "pairs")], [("new", "blanks"), ("new", "limits")], [("main", "limits"), ("old", "limits")]]
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        log = open(T / f"{tree}-{mode}.log", "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/c_calc.py", CORE, {"main": MAIN, "old": OLD, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
for wave in WAVES:
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-900:].strip(), flush=True)
subprocess.run(["git", "-C", NEW, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "--no-verify", "-m", "change"], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", NEW, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("held")]).returncode:
        break
    time.sleep(20)
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {NEW!r}]
os.chdir({NEW!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('held')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "against", word("held"), "rc", result.returncode)
    print((result.stdout + result.stderr)[-3500:], flush=True)
    if result.returncode:
        bad.append(command[0])
if not any(b.startswith("count") for b in bad):
    sys.path.insert(0, HERE)
    import c_compare  # noqa: E402
    if c_compare.show({f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave}):
        bad.append("comparison")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
