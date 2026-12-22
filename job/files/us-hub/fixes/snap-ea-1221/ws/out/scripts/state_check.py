"""Drop the state's own start and end dates from the emergency allotment, and run its test files."""
import contextlib, io, os, re
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

root = os.path.dirname(policyengine_us.__file__)
src = open(f"{root}/variables/gov/usda/snap/snap_emergency_allotment.py").read()
T = f"{root}/tests/policy/baseline/gov/usda/snap"
system = CountryTaxBenefitSystem()
for name, text in (("unchanged", src), ("state check dropped", src.replace("participating * ea_in_effect *", "participating *"))):
    assert name == "unchanged" or text != src
    ns = {}
    exec(compile(text, "broken.py", "exec"), ns)
    test_runner._tax_benefit_system_cache.clear()
    system.replace_variable(ns["snap_emergency_allotment"])
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        run_tests(system, [f"{T}/snap_emergency_allotment.yaml", f"{T}/snap_min_allotment.yaml"], {"verbose": False})
    print("##", name)
    for t, d in re.findall(r"Test '(.+?)':\n\s+(.+)", out.getvalue()):
        print("   FAILS", t[:100], "|", d[:150])
    print("  ", out.getvalue().strip().splitlines()[-1], flush=True)
print("DONE")
