"""The code-health test, the dated credit list under the reform, and households before and after this change."""
import json, os, pathlib, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
repo = here / "repo"
MAIN = "16536b4f3ed849b67ff66deec9c9e40b72995f45"
REVIEWED = "fbccaeaf0f0c9f6dad6b27233216dfff4c61a7dd"
FOLDERS = ["policyengine_us/reforms/states/ut", "policyengine_us/reforms/states/ga"]
NEW_TESTS = ["policyengine_us/tests/policy/contrib/states/ut/ut_refundable_credits.yaml",
             "policyengine_us/tests/policy/contrib/states/ga/ga_refundable_credits.yaml"]
start = f"import sys, runpy; sys.path[:0] = {sys.path[:2]!r}; "


def python(code, *args):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *args], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return done.returncode, done.stdout


HOUSEHOLDS = r'''
import json
from policyengine_us import Simulation
from policyengine_core.reforms import Reform
FULL = "gov.contrib.states.ut.child_poverty_impact_dashboard.eitc.in_effect"
YOUNG = "gov.contrib.states.ut.eitc.in_effect"
UT_CTC = {"gov.contrib.states.ut.ctc.in_effect": True, "gov.contrib.states.ut.ctc.amount": 1000, "gov.contrib.states.ut.ctc.refundable.amount": 1000}
GA_EITC = {"gov.contrib.states.ga.child_poverty_impact_dashboard.eitc.in_effect": True, "gov.contrib.states.ga.child_poverty_impact_dashboard.eitc.match": 0.1}
GA_CTC = {"gov.states.ga.tax.income.credits.ctc.amount": 500, "gov.contrib.states.ga.ctc.refundable.in_effect": True, "gov.contrib.states.ga.ctc.refundable.amount": 500}
def home(state, wages, ages, year, **unit):
    people = {"parent": {"age": {year: 30}, "employment_income": {year: wages}}}
    for n, age in enumerate(ages):
        people[f"child{n}"] = {"age": {year: age}, "is_tax_unit_dependent": {year: True}}
    return {"people": people, "tax_units": {"unit": {"members": list(people), **{k: {year: v} for k, v in unit.items()}}},
            "households": {"home": {"members": list(people), "state_code": {year: state}}}}
pinned = dict(eitc=5000, ut_ctc_potential=100, ut_529_plan_credit=100)
CASES = {
    "UT adult, tax 1,000, full refund": (home("UT", 30000, [], 2026, ut_income_tax_before_non_refundable_credits=1000, **pinned), {FULL: True}, 2026),
    "UT adult, tax 1,000, current law": (home("UT", 30000, [], 2026, ut_income_tax_before_non_refundable_credits=1000, **pinned), {}, 2026),
    "UT adult, tax 0, full refund": (home("UT", 30000, [], 2026, ut_income_tax_before_non_refundable_credits=0, **pinned), {FULL: True}, 2026),
    "UT adult, tax 600, full refund": (home("UT", 30000, [], 2026, ut_income_tax_before_non_refundable_credits=600, **pinned), {FULL: True}, 2026),
    "UT parent, child 2, tax 1,500, young-child refund": (home("UT", 15000, [2], 2026, ut_income_tax_before_non_refundable_credits=1500, **pinned), {YOUNG: True}, 2026),
    "UT parent, children 2 and 7, wages 15,000, full refund and child credit": (home("UT", 15000, [2, 7], 2026), {FULL: True, **UT_CTC}, 2026),
    "UT parent, children 2 and 7, wages 15,000, young-child refund and child credit": (home("UT", 15000, [2, 7], 2026), {YOUNG: True, **UT_CTC}, 2026),
    "UT parent, child 3, wages 45,000, nothing entered but wages, full refund": (home("UT", 45000, [3], 2026), {FULL: True}, 2026),
    "UT parent, child 3, wages 45,000, nothing entered but wages, current law": (home("UT", 45000, [3], 2026), {}, 2026),
    "GA parent, children 2 and 7, wages 15,000, EITC and child credit": (home("GA", 15000, [2, 7], 2026), {**GA_EITC, **GA_CTC}, 2026),
    "GA adult 2021, tax 500, EITC": (home("GA", 15000, [], 2021, eitc=1000, ga_income_tax_before_non_refundable_credits=500, filing_status="SINGLE"), GA_EITC, 2021),
}
for name, (situation, switches, year) in CASES.items():
    reform = Reform.from_dict({k: {"2021-01-01.2100-12-31": v} for k, v in switches.items()}, country_id="us") if switches else None
    sim = Simulation(situation=situation, reform=reform)
    st = "ut" if situation["households"]["home"]["state_code"][year] == "UT" else "ga"
    want = ["eitc", "state_eitc", f"{st}_income_tax_before_non_refundable_credits", f"{st}_ctc", f"{st}_non_refundable_credits", f"{st}_refundable_credits", f"{st}_income_tax"]
    print(json.dumps({"case": name, **{v: round(float(sim.calculate(v, year)[0]), 2) for v in want}}), flush=True)
'''

LIST = r'''
from policyengine_us import CountryTaxBenefitSystem
from policyengine_us.reforms.states.ut.child_poverty_eitc import ut_fully_refundable_eitc
def credits(system):
    return system.parameters.gov.states.ut.tax.income.credits.non_refundable
before, after = credits(CountryTaxBenefitSystem()), credits(CountryTaxBenefitSystem(reform=ut_fully_refundable_eitc))
swap = [(e.instant_str, ["ut_non_refundable_eitc" if c == "ut_eitc" else c for c in e.value]) for e in before.values_list]
print("dated lists equal current law with the one name swapped:", swap == [(e.instant_str, e.value) for e in after.values_list], [d for d, _ in swap])
print("list marked as changed after the reform is applied twice:", after.modified)
'''

YAML = "sys.argv = ['x']; from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; sys.exit(run_tests(CountryTaxBenefitSystem(), %r, {'verbose': False}))" % ([str(repo / p) for p in NEW_TESTS],)

worst = 0
rc, text = python("import pytest; sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', 'policyengine_us/tests/code_health/test_non_refundable_credit_downstream_consumers.py']))")
print("CODE HEALTH, this change: rc", rc, "\n", text[-1500:], flush=True)
worst = max(worst, rc)
head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()
for label, commit in (("this change", head), ("reviewed commit", REVIEWED), ("main", MAIN)):
    subprocess.run(["git", "checkout", "-q", commit, "--", *FOLDERS], cwd=repo, check=True)
    rc, text = python(HOUSEHOLDS)
    print(f"\nHOUSEHOLDS, {label}: rc {rc}\n{text[-6000:]}", flush=True)
    worst = max(worst, rc)
    if label != "main":
        rc, text = python(LIST)
        print(f"LIST, {label}: rc {rc}\n{text[-1200:]}", flush=True)
        worst = max(worst, rc)
    if label != "this change":
        rc, text = python(YAML)
        lines = [line for line in text.splitlines() if line.startswith("FAILED") or " passed" in line or " failed" in line]
        print(f"NEW CASES with the reforms of {label}: rc {rc}\n" + "\n".join(lines)[-4000:], flush=True)
subprocess.run(["git", "checkout", "-q", head, "--", *FOLDERS], cwd=repo, check=True)
sys.exit(worst)
