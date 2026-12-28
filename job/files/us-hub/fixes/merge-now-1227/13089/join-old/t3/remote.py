"""On a GitHub runner: the named tests at the commit, core's formula check and rules guard against the base, then the probe cases at the base and drawn homes at both."""
import os, pathlib, runpy, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
base = (F / "base").read_text().split()[0]
try:
    runpy.run_path("/w/us-hub/scripts/gh_run/batch_remote.py", run_name="__main__"); tests = 0
except SystemExit as stop:
    tests = stop.code
probe = pathlib.Path(TREE) / "policyengine_us/tests/policy/probe.yaml"
if probe.exists():
    probe.unlink()
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
git("commit", "-q", "-m", "change"); head = git("rev-parse", "HEAD")
bad = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""import sys, os
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {base!r}]
sys.exit(entry.load()())"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", r.returncode); print((r.stdout + r.stderr)[-3000:], flush=True)
    if r.returncode:
        bad.append(command[0])
def probes(where):
    probe.write_text((F / "probe.yaml").read_text())
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nimport policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(probe)!r}], {{'verbose': False}}))"], capture_output=True, text=True)
    text = r.stdout + r.stderr; probe.unlink()
    print("##### probe cases", where, "rc", r.returncode); print(text[-1500:] if not r.returncode else text[-6000:], flush=True); return r.returncode
def compare(out):
    r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), TREE, CORE, out]); print("draw", out, "rc", r.returncode, flush=True); return r.returncode
now = probes("at the commit")
drawn = compare("/w/now.npz")
git("checkout", "-q", base); print("##### at the base", git("rev-parse", "HEAD"), flush=True)
drawn |= compare("/w/main.npz")
if not drawn:
    import numpy as np
    a, b = np.load("/w/main.npz"), np.load("/w/now.npz")
    for y in (2026, 2027, 2028):
        same = lambda v: int((a[f"{y}{v}"] != b[f"{y}{v}"]).sum())
        print("YEAR", y, "people", len(a[f"{y}age"]), "| differ:", {v: same(v) for v in ("cat", "is_medicaid_eligible", "medicaid_enrolled", "medicaid", "medicaid_federal_share", "is_medicaid_ineligible_due_to_work_requirement", "chip", "is_aca_ptc_eligible", "snap", "net")})
        c = a[f"{y}cat"] != b[f"{y}cat"]; keys = {}
        for s, g, x, z, p, q in zip(a[f"{y}state"][c], a[f"{y}age"][c], a[f"{y}cat"][c], b[f"{y}cat"][c], a[f"{y}medicaid_federal_share"][c], b[f"{y}medicaid_federal_share"][c]):
            k = (str(s), int(g), str(x), str(z), round(float(p), 4), round(float(q), 4)); keys[k] = keys.get(k, 0) + 1
        for k in sorted(keys): print("  ", *k, "|", keys[k])
        n = (b[f"{y}cat"] == "YOUNG_ADULT"); print("   still YOUNG_ADULT", int(n.sum()), "of them failing the work test while it applies", int((n & b[f"{y}is_medicaid_work_requirement_in_effect"] & ~b[f"{y}medicaid_work_requirement_eligible"]).sum()), flush=True)
    for y in (2026, 2027, 2028):
        n, p, q = a[f"{y}lname"], (a[f"{y}lcat"], a[f"{y}lelig"], a[f"{y}lshare"]), (b[f"{y}lcat"], b[f"{y}lelig"], b[f"{y}lshare"])
        print("LIMITS", y, "homes", len(n), "| eligibility differs:", int((p[1] != q[1]).sum()), "| category differs:", int((p[0] != q[0]).sum()))
        for i, name in enumerate(n):
            if "age 20" in str(name) or p[0][i] != q[0][i]:
                print("  ", name, "|", p[0][i], bool(p[1][i]), round(float(p[2][i]), 4), "->", q[0][i], bool(q[1][i]), round(float(q[2][i]), 4))
    d = [f"{y}{v}" for y in (2026, 2027, 2028) for v in ("is_medicaid_eligible", "medicaid", "snap", "net") if (a[f"{y}{v}"] != b[f"{y}{v}"]).any()]
    print("COMPARE:", "eligibility, Medicaid value, SNAP and net income identical" if not d else f"DIFFER {d}")
probes("at the base (differences expected)")
print("CHECKS SUMMARY:", "FAILED " + " ".join(bad) if bad else "both checks passed", "| tests", "FAILED" if tests else "passed", "| draw", "FAILED" if drawn else "finished", "| probes at the commit", "FAILED" if now else "passed")
sys.exit(1 if bad or tests or drawn or now else 0)
