"""On a GitHub runner: core's check-formulas and check-usage for a local commit against the commit it starts from; then the new household cases at that commit without the change, and at main."""
import os, pathlib, shutil, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent
START, MAIN = "90141ad135ad1f2c59f5e1a2828de382b275f7d1", "de7e6c6fef96bbd46c9e03581960b002a1ee57d7"
bad = 0


def checkout(name, commit):
    tree = f"/w/check-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit)
    git("checkout", "-q", "FETCH_HEAD")
    return tree, git


tree, git = checkout("change", START)
git("apply", "--index", str(HERE / "a.patch"))
git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "test")
env = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, tree])}
for check in ("check-formulas", "check-usage"):
    r = subprocess.run([sys.executable, "-B", "-m", "policyengine_core.scripts.policyengine_command", check, "--base-ref", START], cwd=tree, env=env, capture_output=True, text=True)
    print(check, "exit", r.returncode, "\n", (r.stdout + r.stderr)[-3500:], flush=True)
    bad |= r.returncode
for name, commit in (("start", START), ("main", MAIN)):
    tree, _ = checkout(name, commit)
    case = f"{tree}/policyengine_us/tests/policy/probe.yaml"
    shutil.copy(HERE / "ssi_older_claim.yaml", case)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {tree!r}]
os.chdir({tree!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{case!r}], {{'verbose': False}}))"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, tree])}, capture_output=True, text=True)
    lines = [l[:260] for l in (r.stdout + r.stderr).splitlines() if any(w in l for w in ("FAILED", "passed", "failed", "differs", "AssertionError", "Error:", "expected"))]
    print("NEW CASES AT", name, commit[:10], "exit", r.returncode, "\n" + "\n".join(lines[-80:]), flush=True)
sys.exit(1 if bad else 0)
