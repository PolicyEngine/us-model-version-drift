"""Compare main, the change before the last fixes, and this version for seven Maine households."""
import json, os, pathlib, re, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve()
WS = HERE.parents[2]
REPO = WS / "repo"
OUT = WS / "out"
MAIN = "20a2bd7f49e1b1bd34532465a792040caa2ce311"
CHILD = r'''
import sys, json, pathlib, re, time, numpy as np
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
def earner(monthly, others):
    return house({"parent": {"age": y(30), "employment_income_before_lsr": y(12 * monthly)}, **others})
SSI = {"is_ssi_disabled": y(True), "receives_ssi": m(True)}
ON_SSI = lambda: {"on_ssi": {"age": y(8), **SSI}, "younger": {"age": y(5)}}
HOUSES = {
 "C caretaker on SSI with $400 Social Security a month, and one child": house({
    "caretaker": {"age": y(30), "social_security": y(4800), **SSI}, "child": {"age": y(8)}}),
 "D parent with a child on SSI and another child, no earnings": earner(0, ON_SSI()),
 "E the same, parent earns $900 a month": earner(900, ON_SSI()),
 "F the same, parent earns $1,500 a month": earner(1500, ON_SSI()),
 "G the same, parent earns $2,000 a month": earner(2000, ON_SSI()),
 "H parent earns $1,500 a month, spouse on SSI, one child": earner(1500, {"spouse": {"age": y(30), **SSI}, "child": {"age": y(5)}}),
 "I caretaker on SSI and a secondary student aged 18, no full-time input": house({
    "caretaker": {"age": y(40), **SSI}, "student": {"age": y(18), "is_in_secondary_school": y(True)}}),
}
HOUSES["H parent earns $1,500 a month, spouse on SSI, one child"]["marital_units"] = {"couple": {"members": ["parent", "spouse"]}, "child": {"members": ["child"]}}
out = {}
for name, h in HOUSES.items():
    sim = Simulation(situation=h)
    tanf = {v: {k: [round(float(x), 2) for x in sim.calculate(v, k)] for k in MONTHS}
            for v in ("ssi", "me_tanf_countable_earned_income", "me_tanf_standard_of_need", "me_tanf_maximum_benefit", "me_tanf_countable_income", "me_tanf", "snap")}
    scan, failed = {}, []
    folders = ("gov/states/me", "gov/usda", "gov/hhs/tanf", "gov/hud", "gov/ssa/ssi", "gov/fcc", "household/income/household", "household/income/spm_unit")
    names = {n for f in folders for p in pathlib.Path(sys.argv[1], "policyengine_us/variables", f).rglob("*.py")
             for n in re.findall(r"^class (\w+)\(Variable\)", p.read_text(), re.M)}
    start = time.time()
    for v, var in sim.tax_benefit_system.variables.items():
        if v not in names or time.time() - start > 240:
            continue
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
def run(code, *args):
    head = "import sys; sys.path[:0]=%r; " % [p for p in sys.path if "core-" in p]
    return subprocess.run([sys.executable, "-B", "-c", head + "\n" + code, *map(str, args)], capture_output=True, text=True)

trees = {"fixed": REPO}
EARLIER = OUT / "scripts/before_close.patch"
for name, sha in (("main", MAIN), ("earlier", "HEAD")):
    path = WS / "tmp" / f"cmp-{name}"
    subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-f", "--detach", str(path), sha], check=True, capture_output=True)
    if name == "earlier":
        subprocess.run(["git", "-C", str(path), "apply", "--whitespace=nowarn", str(EARLIER)], check=True)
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
        for name in ("main", "earlier", "fixed"):
            print(f"  {v:28}{name:10}", results[name][house]["tanf"][v])
    for older in ("main", "earlier"):
        a, b = results[older][house]["scan"], results["fixed"][house]["scan"]
        moved = {v: (a.get(v), b[v]) for v in b if v in a and a[v] != b[v]}
        print(f"  variables that move from {older}: {len(moved)} of {len(b)}")
        for v, (x, z) in sorted(moved.items()):
            print(f"     {v}: {x} -> {z}")
        print("  could not compute:", results["fixed"][house]["failed"])
