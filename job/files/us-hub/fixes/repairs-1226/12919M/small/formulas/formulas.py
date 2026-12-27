"""On a GitHub runner: put the whole change on its merge base and on newer main, and run the locked core's formula check against each. Then run New Mexico's test folder on newer main with the change."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
C = pathlib.Path(os.environ["COUNTDIR"]); W = pathlib.Path("/w/tmp/formulas"); bad = 0
word = lambda n: (C / n).read_text().split()[0]
for label, base, patch, want in (("merge base", word("c_main.txt"), "whole.patch", "new_tree.txt"), ("newer main", word("c_newer.txt"), "joined.patch", "joined_tree.txt")):
    t = W / label.replace(" ", "-"); t.mkdir(parents=True, exist_ok=True)
    git = lambda *a: subprocess.run(["git", "-C", str(t), "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(C / patch)); assert git("write-tree") == word(want), "another tree"
    git("commit", "-q", "-m", "the change"); print(f"\n{label}: tree", word(want), "on", git("rev-parse", "HEAD^"), flush=True)
    core = W / ("core-" + label.replace(" ", "-")); lock = (t / "uv.lock").read_text().split('name = "policyengine-core"\nversion = "')[1].split('"')[0]
    subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", str(core), f"policyengine-core=={lock}"], check=True)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{str(core)!r}, {str(t)!r}]
os.chdir({str(t)!r})
from importlib.metadata import distribution
sys.argv = ["policyengine-core", "check-formulas", "--base-ref", {base!r}]
sys.exit(next(e for e in distribution("policyengine-core").entry_points if e.name == "policyengine-core").load()())"""], capture_output=True, text=True)
    print(f"FORMULAS core {lock} check-formulas --base-ref {base}: rc {done.returncode}\n" + (done.stdout + done.stderr)[-3000:], flush=True); bad |= done.returncode
folder = "policyengine_us/tests/policy/baseline/gov/states/nm"
done = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {str(t)!r}]
os.chdir({str(t)!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(t / folder)!r}], {{'verbose': False}}))"""], capture_output=True, text=True); text = done.stdout + done.stderr
print("\nNEW MEXICO'S FOLDER on newer main with the change: rc", done.returncode, next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-1500:]), flush=True)
for l in text.splitlines():
    if l.strip().startswith("Test '") or "differs from" in l: print("  ", l.strip()[:250])
print("FORMULAS DONE"); sys.exit(1 if bad or done.returncode else 0)
