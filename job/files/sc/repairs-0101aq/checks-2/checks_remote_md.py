"""On a GitHub runner: the repository's three source checks (rules guard, check-formulas, check-usage) for a commit that is only in the local store, against its main. Nothing is calculated."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/check-tree"
word = lambda n: (F / n).read_text().split()[0]
ENV = {**os.environ, "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.com", "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.com", "PYTHONPATH": os.pathsep.join([CORE, TREE])}
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True, env=ENV).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
git("commit", "-q", "-m", "check"); bad = 0
for command in (["rules", "guard"], ["check-formulas"], ["check-usage"]):
    code = f"import sys; sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]; from policyengine_core.scripts.policyengine_command import main; sys.exit(main())"
    t = time.time(); r = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env=ENV, capture_output=True, text=True); out = r.stdout + r.stderr
    print("#####", *command, "rc", r.returncode, round(time.time() - t), "s"); print("\n".join(l[:600] for l in out.split("\n") if "note: " in l or "new" in l or "rule" in l or r.returncode)[-5000:], flush=True); bad |= r.returncode
print("CHECKS", "FAILED" if bad else "passed", flush=True)
# The change's own cases without the repaired lines: they have to fail. Nothing of this is a result of the commit.
P = pathlib.Path(TREE) / "policyengine_us/variables/gov/states/md/tca/income/md_tca_monthly_business_receipts.py"; good = P.read_text()
T = "policyengine_us/tests/policy/baseline/gov/states/md/tca/income/md_tca_receipts_by_month.yaml"
weak = good.replace("np.where(entered >= 0, entered, array)", "entered"); assert weak != good
for name, text in (("the commit itself", good), ("the handler before the repair", (F / "old_handler.txt").read_text()), ("without the look for minus one", weak)):
    P.write_text(text)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, {T!r})], {{'verbose': False}}))"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=TREE, env=ENV, capture_output=True, text=True); out = (r.stdout + r.stderr).split("\n")
    print("#### OWN CASES,", name, "| rc", r.returncode, "|", next((l for l in reversed(out) if " passed" in l or " failed" in l), out[-1])[:200])
    print("\n".join(l[:400] for l in out if l.startswith("FAILED") or "AssertionError" in l or "md_tca@" in l)[:5000], flush=True)
P.write_text(good)
sys.exit(1 if bad else 0)
