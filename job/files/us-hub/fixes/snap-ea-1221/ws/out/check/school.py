"""The skipped test files that read SNAP through a list, on the changed code."""
import contextlib, gc, io, os, re, shutil, sys, time

if sys.platform == "darwin" and shutil.disk_usage("/").free < 40 * 2**30:
    sys.exit("under 40 GB free: not started")
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

t0 = time.time()
ws = os.path.dirname(os.path.dirname(os.path.dirname(policyengine_us.__file__)))
FILES = [
    "policyengine_us/tests/policy/baseline/gov/ed/pell_grant/pell_grant.yaml",
    "policyengine_us/tests/policy/baseline/gov/ed/pell_grant/pell_grant_formula.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/liheap/integration.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ma/doer/liheap/eligibility/ma_liheap_eligible.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ms/mdhs/liheap/integration.yaml",
    "policyengine_us/tests/policy/baseline/gov/states/ny/otda/heap/payment/ny_heap_tier_one.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/free_school_meals.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/integration.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/is_approved_for_free_or_reduced_price_school_meals.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/meets_school_meal_categorical_eligibility.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/reduced_price_school_meals.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_breakfast_tier.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_countable_income.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_daily_subsidy.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_fpg_ratio.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_lunch_tier.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_net_subsidy.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_paid_daily_subsidy.yaml",
    "policyengine_us/tests/policy/baseline/gov/usda/school_meals/school_meal_tier.yaml",
    "policyengine_us/tests/policy/baseline/household/income/equiv_household_net_income.yaml",
    "policyengine_us/tests/policy/baseline/household/income/spm_unit/spm_unit_is_in_spm_poverty.yaml"
]
system = CountryTaxBenefitSystem()
s = {"people": {"p": {"age": {2020: 70}}}, "households": {"h": {"members": ["p"], "state_code": {2020: "MN"}}}, "spm_units": {"s": {"members": ["p"], "is_snap_eligible": {"2020-03": True, "2020-04": True}, "snap_expected_contribution": {"2020-03": 100, "2020-04": 100}}}}
for e in ("tax_units", "families", "marital_units"): s[e] = {e: {"members": ["p"]}}
sim = Simulation(tax_benefit_system=system, situation=s)
print("Minnesota March and April 2020:", [sim.calculate("snap_emergency_allotment", m).tolist() for m in ("2020-03", "2020-04")], "in effect in March:", system.parameters.gov.usda.snap.emergency_allotment.in_effect.MN("2020-03-01"), flush=True)
for f in FILES:
    path = f"{ws}/out/other/{f}"
    if not os.path.exists(path): print("MISSING", f); continue
    test_runner._tax_benefit_system_cache.clear()
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        run_tests(system, [path], {"verbose": False})
    out = out.getvalue()
    for t, d in re.findall(r"Test '(.+?)':\n\s+(.+)", out): print("   FAILS", t[:100], "|", d[:200])
    print(f.split("/baseline/")[-1], "|", out.strip().splitlines()[-1].strip("= "), f"{time.time()-t0:.0f}s", flush=True)
    gc.collect()
print("DONE")
