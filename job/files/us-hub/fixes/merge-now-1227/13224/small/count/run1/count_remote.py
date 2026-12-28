"""On a GitHub runner: made-up homes at a main commit, at the pull request's commit, at a local commit and at that commit joined with main (both trees are proven),
against the hand rule. Then the Florida cash aid tests, the formula check and the rules guard on the joined tree."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]


def tree(name, commit, patch=None):
    T = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", T], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(F / f"{patch}.patch"))
        have = git("write-tree")
        print(name, "tree", have, "is the expected tree:", have == word(f"{patch}.tree.txt"), flush=True)
        if have != word(f"{patch}.tree.txt"):
            sys.exit("another tree")
        git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
    return T


def start(name, T):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\nsys.argv = ['homes', '/tmp/{name}.json']\nrunpy.run_path({str(F / 'homes.py')!r}, run_name='__main__')"
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code])


trees = {"main": tree("main", word("base")), "before": tree("before", word("before")), "now": tree("now", word("before"), "repair"), "joined": tree("joined", word("base"), "joined")}
print("main", word("base"), "| before", word("before"), "| now", word("head"), flush=True)
began = time.time()
runs = {name: start(name, T) for name, T in trees.items()}
if [name for name, run in runs.items() if run.wait()]:
    sys.exit("the homes didn't run at every commit")
print("homes ran in", round(time.time() - began), "seconds", flush=True)
code = f"import sys, runpy\nsys.path.insert(0, {str(F)!r})\nsys.argv = ['compare', '/tmp/main.json', '/tmp/before.json', '/tmp/now.json', '/tmp/joined.json']\nrunpy.run_path({str(F / 'compare.py')!r}, run_name='__main__')"
bad = [] if not subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode else ["compare"]
sys.stdout.flush()
T = trees["joined"]
head = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\n"
done = subprocess.run([sys.executable, "-I", "-B", "-c", head + f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{T + '/policyengine_us/tests/policy/baseline/gov/states/fl/dcf'!r}], {{'verbose': False}}))"""], capture_output=True, text=True)
print("##### joined with main: tests of states/fl/dcf, rc", done.returncode, "|", " ".join((done.stdout + done.stderr).strip().split("\n")[-1:]), flush=True)
if done.returncode:
    bad.append("tests"); print((done.stdout + done.stderr)[-4000:], flush=True)
for command in (["check-formulas"], ["rules", "guard"]):
    code = head + f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
print('core', next(d.version for d in distributions(path=[{CORE!r}]) if d.metadata['Name'].replace('_', '-').lower() == 'policyengine-core'))
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("##### joined with main:", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-1800:], flush=True)
    if result.returncode:
        bad.append(" ".join(command))
print("SUMMARY:", "FAILED " + ", ".join(bad) if bad else "count done, tests and both checks passed on the joined tree")
sys.exit(1 if bad else 0)
