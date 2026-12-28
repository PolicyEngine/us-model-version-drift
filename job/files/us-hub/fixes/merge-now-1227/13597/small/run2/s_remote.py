"""On a GitHub runner: main, the earlier commit as it stands and the new commit side by side on made-up homes, then the formula checks."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN, OLD, NEW = "/w/main-tree", "/w/old-tree", "/w/new-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)


def fetch(commit):
    for tried in range(3):
        if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
            return
        time.sleep(20)
    sys.exit("could not fetch " + commit)


fetch(word("main")); git(MAIN, "checkout", "-q", "FETCH_HEAD")
git(MAIN, "worktree", "add", "-q", "--detach", OLD, word("main"))
git(OLD, "apply", "--index", str(F / "old.patch"))
if git(OLD, "write-tree") != word("old.tree"):
    sys.exit("another earlier tree")
git(MAIN, "worktree", "add", "-q", "--detach", NEW, word("main"))
git(NEW, "apply", "--index", str(F / "change.patch"))
have = git(NEW, "write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git(NEW, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("new"), "and", word("old"), "each joined with main", word("main"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
T = pathlib.Path("/w/count"); T.mkdir(exist_ok=True)
PLAIN = [("main", "plain"), ("old", "plain"), ("new", "plain")]
REST = [("new", "pairs"), ("new", "limits"), ("main", "limits"), ("old", "limits"), ("new", "early"), ("main", "early"), ("old", "early"), ("new", "blanks"), ("new", "single")]
survey = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/s_survey.py"], stdout=open(T / "survey.log", "w"), stderr=subprocess.STDOUT, cwd="/w")
bad, began = [], time.time()
since = lambda: f"after {round(time.time() - began)} s"


def counts(jobs, at_once=3):
    """Run the counts, at most three at a time."""
    waiting, running = list(jobs), {}
    while waiting or running:
        while waiting and len(running) < at_once:
            tree, mode = waiting.pop(0)
            running[tree, mode] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/s_calc.py", CORE, {"main": MAIN, "old": OLD, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=open(T / f"{tree}-{mode}.log", "w"), stderr=subprocess.STDOUT, cwd="/w")
        time.sleep(2)
        for (tree, mode), p in list(running.items()):
            if p.poll() is None:
                continue
            del running[tree, mode]
            print("count", tree, mode, "exit", p.returncode, since(), "|", " ; ".join((T / f"{tree}-{mode}.log").read_text()[-1500 if p.returncode else -200:].split("\n")), flush=True)
            if p.returncode:
                bad.append(f"count {tree} {mode}")


counts(PLAIN)
files = (F / "tests.txt").read_text().split()
missing = [f for f in files if not (pathlib.Path(NEW) / f).exists()]
if missing:
    bad.append(f"missing {missing}")
yaml = [f for f in files if not f.endswith(".py")]; py = [f for f in files if f.endswith(".py")]
yaml_code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {NEW!r}]
os.chdir({NEW!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {yaml!r}], {{'verbose': False}}))"""
yaml_run = subprocess.Popen([sys.executable, "-I", "-B", "-c", yaml_code], stdout=open(T / "yaml.log", "w"), stderr=subprocess.STDOUT)
counts(REST)
if not any(b.startswith("count") for b in bad):
    code = f"""import json, pathlib, sys
sys.path.insert(0, {HERE!r})
import s_compare, s_homes
T = pathlib.Path({str(T)!r})
R = {{p.stem.replace('-', ' '): json.loads(p.read_text()) for p in T.glob('*-*.json')}}
sys.exit(s_compare.show(s_homes.all_homes(), R))"""
    if subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode:
        bad.append("comparison")
        import gzip
        out = pathlib.Path("/w/us-hub/fixes/evening-1225/11496/ws/out"); out.mkdir(parents=True, exist_ok=True)
        with gzip.open(out / "us13597-results.json.gz", "wt") as handle:   # so that the tables can be made again
            json.dump({p.stem: json.loads(p.read_text()) for p in T.glob("*-*.json") if "pairs" not in p.stem}, handle)
print("comparison done", since(), flush=True)
survey.wait(); print("##### survey count"); print((T / "survey.log").read_text()[:24000], flush=True)
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {NEW!r}]\nos.chdir({NEW!r})\n" + code]).returncode
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("main")]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))
if yaml_run.wait():
    bad.append("YAML")
print("#####", len(yaml), "YAML files or folders", since()); print((T / "yaml.log").read_text()[-30000:], flush=True)
print("#####", len(py), "Python test files", flush=True)
if run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '-W', 'ignore', '--rootdir={NEW}', *{py!r}]))"):
    bad.append("Python")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
