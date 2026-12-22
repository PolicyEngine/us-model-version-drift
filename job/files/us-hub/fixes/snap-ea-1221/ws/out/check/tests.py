"""The changed test files on the changed code, on main's formula and on one-line breaks, then files the build left out that name SNAP."""
import contextlib, gc, glob, io, os, re, time
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

t0 = time.time()
root = os.path.dirname(policyengine_us.__file__)
ws = os.path.dirname(os.path.dirname(root))
src = open(f"{root}/variables/gov/usda/snap/snap_emergency_allotment.py").read()
old = open(f"{ws}/out/check/main_variable.py").read()
T = f"{root}/tests/policy/baseline/gov/usda/snap"
FILES = [f"{T}/snap_emergency_allotment.yaml", f"{T}/snap_min_allotment.yaml"]
def swap(a, b):
    assert src.count(a) == 1, (a, src.count(a))
    return src.replace(a, b)
system = CountryTaxBenefitSystem()
def go(name, text, files):
    ns = {}
    exec(compile(text, "variable.py", "exec"), ns)
    test_runner._tax_benefit_system_cache.clear()
    system.replace_variable(ns["snap_emergency_allotment"])
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        run_tests(system, files, {"verbose": False})
    out = out.getvalue()
    print(f"## {name}")
    for t, d in re.findall(r"Test '(.+?)':\n\s+(.+)", out): print("   FAILS", t[:90], "|", d[:150])
    print("  ", out.strip().splitlines()[-1], f"{time.time()-t0:.0f}s", flush=True)
    gc.collect()
go("change", src, FILES)
go("main's formula", old, FILES)
go("ended months not stopped", swap("if not p.allowed:", "if False:"), FILES)
go("state not checked", swap("participating * ea_in_effect *", "participating *"), FILES)
go("$95 minimum dropped", swap("max_(ea_minimum, max_allotment - federal_allotment)", "(max_allotment - federal_allotment)"), FILES)
other = f"{ws}/out/other/policyengine_us/tests/policy/baseline/gov"
for f in sorted(glob.glob(f"{other}/usda/school_meals/*.yaml")) + [f"{other}/ed/pell_grant/pell_grant_simplified_formula_applies.yaml", f"{other}/states/dc/doee/liheap/dc_liheap_eligible.yaml", f"{other}/states/sd/dss/liheap/sd_liheap.yaml", f"{other}/states/ny/otda/heap/ny_heap.yaml"]:
    go(f.split("/gov/")[-1], src, [f])
print("DONE")
