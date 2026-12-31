"""On a GitHub runner: a few households before and after two local commits, and core's three source checks at each commit."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/extra-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
ENV = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
results = []


def cases(name):
    target = f"{TREE}/policyengine_us/tests/policy/{name}"
    shutil.copy(F / name, target)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{target!r}], {{'verbose': False}}))"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=ENV).returncode
    os.unlink(target)
    results.append(f"{name}: {'passed' if not r else 'FAILED'}")
    print("#####", results[-1], flush=True)


def checks(label):
    for command in (["check-formulas"], ["check-usage"], ["rules", "guard"]):
        r = subprocess.run([sys.executable, "-B", "-m", "policyengine_core.scripts.policyengine_command", *command, "--base-ref", word("base")], cwd=TREE, env=ENV, capture_output=True, text=True)
        print((r.stdout + r.stderr)[-2500:], flush=True)
        results.append(f"{label} {' '.join(command)}: rc {r.returncode}")
        print("#####", results[-1], flush=True)


print("at base", word("base"), flush=True)
cases("cases-main.yaml")
for label, source_checks in (("foster-now", True), ("plan-start", False), ("plan-now", True)):
    git("reset", "-q", "--hard", "FETCH_HEAD")
    git("clean", "-fdq")
    git("apply", "--index", str(F / f"{label}.patch"))
    have = git("write-tree")
    print("#####", label, "tree", have, "is the commit's tree:", have == word(f"{label}.tree"), flush=True)
    if source_checks:
        checks(label)
    cases(f"cases-{label}.yaml")
print("SUMMARY:", " | ".join(results))
