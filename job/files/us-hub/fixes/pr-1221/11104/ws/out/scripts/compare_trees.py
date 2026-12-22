"""Compare main, the pull request as reviewed, and the pull request as fixed.

1. Every variable that moves for four Maine households in October 2026 or 2026.
2. Maine TANF by month for the same households.
3. The new YAML tests run on the two older versions, to show which cases fail.
"""
import json, os, pathlib, re, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve()
WS = HERE.parents[2]
REPO = WS / "repo"
OUT = WS / "out"
MAIN = "20a2bd7f49e1b1bd34532465a792040caa2ce311"
TESTS = "policyengine_us/tests/policy/baseline/gov/states/me/dhhs/tanf"
FILES = ["me_tanf.yaml", "me_tanf_standard_of_need.yaml", "me_tanf_child_only.yaml",
         "me_tanf_countable_unearned_income.yaml", "me_tanf_earned_income_after_disregard_person.yaml"]

CHILD = r'''
import sys, json, numpy as np
sys.path.insert(0, sys.argv[1])
import policyengine_us
assert policyengine_us.__file__.startswith(sys.argv[1]), policyengine_us.__file__
from policyengine_us import Simulation
MONTHS = ["2025-09", "2025-10", "2026-09", "2026-10"]
YEARS = ["2025", "2026"]
def y(v): return {k: v for k in YEARS}
def m(v): return {k: v for k in MONTHS}
def house(people):
    names = list(people)
    for name, p in people.items():
        adult = p["age"]["2026"] >= 25
        p["is_tax_unit_head_or_spouse"] = y(adult)
        p["is_tax_unit_dependent"] = y(not adult)
    return {"people": people, **{g: {"unit": {"members": names}} for g in ("tax_units", "spm_units", "families")},
            "marital_units": {n: {"members": [n]} for n in names},
            "households": {"unit": {"members": names, "state_code": y("ME")}}}
HOUSES = {
 "A parent and two children, $1,040 a month": house({
    "parent": {"age": y(30)}, "older": {"age": y(8), "social_security": y(12480)}, "younger": {"age": y(5)}}),
 "B caretaker on SSI and one child, no other income": house({
    "caretaker": {"age": y(30), "is_ssi_disabled": y(True), "receives_ssi": m(True)}, "child": {"age": y(8)}}),
 "C caretaker on SSI with $400 Social Security a month, and one child": house({
    "caretaker": {"age": y(30), "is_ssi_disabled": y(True), "receives_ssi": m(True), "social_security": y(4800)}, "child": {"age": y(8)}}),
 "D parent with a child on SSI and another child": house({
    "parent": {"age": y(30)}, "on_ssi": {"age": y(8), "is_ssi_disabled": y(True), "receives_ssi": m(True)}, "younger": {"age": y(5)}}),
}
out = {}
for name, h in HOUSES.items():
    sim = Simulation(situation=h)
    tanf = {v: {k: [round(float(x), 2) for x in sim.calculate(v, k)] for k in MONTHS}
            for v in ("ssi", "me_tanf_standard_of_need", "me_tanf_maximum_benefit", "me_tanf_countable_income", "me_tanf", "snap")}
    scan, failed = {}, []
    for v, var in sim.tax_benefit_system.variables.items():
        period = "2026-10" if var.definition_period == "month" else "2026"
        if var.definition_period not in ("month", "year"):
            continue
        try:
            a = np.asarray(sim.calculate(v, period))
            scan[v] = [round(float(x), 2) for x in a] if a.dtype.kind in "biuf" else [str(x) for x in a]
        except Exception as e:
            failed.append(v)
    out[name] = {"tanf": tanf, "scan": scan, "failed": failed}
json.dump(out, open(sys.argv[2], "w"))
'''
YAML = r'''
import sys, os
sys.path.insert(0, sys.argv[1])
import policyengine_us
assert policyengine_us.__file__.startswith(sys.argv[1])
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[2:], {"verbose": False}))
'''
def run(code, *args):
    head = "import sys; sys.path[:0]=%r; " % [p for p in sys.path if "core-" in p]
    return subprocess.run([sys.executable, "-B", "-c", head + "\n" + code, *map(str, args)], capture_output=True, text=True)

trees = {"fixed": REPO}
for name, sha in (("main", MAIN), ("reviewed", "HEAD")):
    path = WS / "tmp" / name
    subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-f", "--detach", str(path), sha], check=True, capture_output=True)
    trees[name] = path
results = {}
for name, path in trees.items():
    target = WS / "tmp" / f"{name}.json"
    done = run(CHILD, path, target)
    if done.returncode:
        print(name, done.stderr[-3000:]); sys.exit(1)
    results[name] = json.loads(target.read_text())
for house in results["fixed"]:
    print("\n==", house)
    for v in results["fixed"][house]["tanf"]:
        for name in ("main", "reviewed", "fixed"):
            print(f"  {v:28}{name:10}", results[name][house]["tanf"][v])
    for older in ("main", "reviewed"):
        a, b = results[older][house]["scan"], results["fixed"][house]["scan"]
        moved = {v: (a.get(v), b[v]) for v in b if v in a and a[v] != b[v]}
        print(f"  variables that move from {older}: {len(moved)} of {len(b)}")
        for v, (x, z) in sorted(moved.items()):
            print(f"     {v}: {x} -> {z}")
        print("  could not compute:", len(results["fixed"][house]["failed"]))
print("\n== new tests on the older versions")
for name in ("main", "reviewed"):
    for file in FILES:
        target = trees[name] / TESTS / file
        shutil.copy(REPO / TESTS / file, target)
        done = run(YAML, trees[name], target)
        text = done.stdout + done.stderr
        failed = sorted(set(re.findall(r"^FAILED.*$", text, re.M)))
        print(f"-- {name} {file} rc {done.returncode}:", re.findall(r"^=*.*(?:passed|failed).*$", text, re.M)[-1:])
        (OUT / f"old-{name}-{file}.log").write_text(text[-200000:])
        for line in failed:
            print("    ", line[:260])
