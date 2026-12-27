"""On a GitHub runner: fetch named commits of policyengine-us, apply a patch where the commit isn't there yet, and run the household scripts, the new test files and the formula check in each."""
import os
import pathlib
import subprocess
import sys
import time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
REMOTE = "https://github.com/PolicyEngine/policyengine-us"
bad = 0
for name in os.environ["AT_LIST"].split():
    tree = f"/w/tree-{name}"
    start = word({"head": "base", "joined": "newer"}.get(name, name))
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", REMOTE, start]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "head":
        git("apply", "--index", str(F / "change.patch"))
        print("the tree is the new commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
    if name == "joined":
        git("apply", "--index", str(F / "joined.patch"))
        git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    print("#####", name, "starts at", start, "core", CORE.rsplit("core-")[-1], flush=True)
    front = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n"
    run = lambda code, **k: subprocess.run([sys.executable, "-I", "-B", "-c", front + code], **k)
    bad |= run(f"sys.argv = ['work.py', {name!r}]\nrunpy.run_path({str(F / 'work.py')!r}, run_name='__main__')").returncode != 0
    done = run(f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(F / 'new')!r}], {{'verbose': False}}))""", capture_output=True, text=True)
    lines = (done.stdout + done.stderr).splitlines()
    keep = [l[:230] for l in lines if ".yaml" in l and ("::" in l or l.rstrip().endswith((".", "F")) or "FAILED" in l) or " passed" in l or " failed" in l or "@" in l and "assert" not in l]
    print(f"NEW CASES at {name}: rc", done.returncode, "\n" + "\n".join(keep[-90:]), flush=True)
    if name in ("head", "joined"):
        bad |= done.returncode != 0
    if name == "joined":
        code = f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {start!r}]
sys.exit(entry.load()())"""
        done = run(code, capture_output=True, text=True)
        print("CHECK-FORMULAS rc", done.returncode, "\n" + (done.stdout + done.stderr)[-6000:], flush=True)
        folders = [f for f in (F / "tests.txt").read_text().split() if (pathlib.Path(tree) / f).exists()]
        yaml, py = [f for f in folders if not f.endswith(".py")], [f for f in folders if f.endswith(".py")]
        bad |= run(f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {yaml!r}], {{'verbose': False}}))""").returncode != 0
        bad |= run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={tree}', *{py!r}]))").returncode != 0
bad |= subprocess.run([sys.executable, "-I", "-B", str(F / "look.py")]).returncode != 0
print("SUMMARY:", "something FAILED" if bad else "all passed")
sys.exit(1 if bad else 0)
