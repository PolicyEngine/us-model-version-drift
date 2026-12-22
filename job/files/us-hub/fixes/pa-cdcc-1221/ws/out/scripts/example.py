"""One 2024 household before and after: a parent, a child aged 7, $20,200 of wages, $6,500 of care costs."""
import pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import REPO, fresh

CREDIT = REPO / "policyengine_us/variables/gov/states/pa/tax/income/credits/pa_cdcc.py"
CODE = """
from policyengine_us import Simulation
members = ["parent", "child"]
unit = {"unit": {"members": members}}
sim = Simulation(situation={
    "people": {"parent": {"age": {2024: 33}, "employment_income": {2024: 20_200}}, "child": {"age": {2024: 7}}},
    "families": unit, "spm_units": unit, "marital_units": {"a": {"members": ["parent"]}, "c": {"members": ["child"]}},
    "tax_units": {"unit": {"members": members, "tax_unit_childcare_expenses": {2024: 6_500}}},
    "households": {"unit": {"members": members, "state_code": {2024: "PA"}}},
})
print(sim.calculate("filing_status", 2024))
for name in ("income_tax_before_credits", "cdcc_potential", "cdcc", "pa_cdcc", "pa_refundable_tax_credits", "pa_income_tax_before_refundable_credits", "pa_income_tax", "taxsim_state_cdcc", "income_tax", "household_net_income"):
    print(name, round(float(sim.calculate(name, 2024)[0]), 2))
"""
now = CREDIT.read_text()
old = subprocess.run(["git", "-C", REPO, "show", f"HEAD:{CREDIT.relative_to(REPO)}"], check=True, capture_output=True, text=True).stdout
for label, text in (("before", old), ("after", now)):
    CREDIT.write_text(text)
    try:
        code, log = fresh(CODE)
    finally:
        CREDIT.write_text(now)
    print(f"== {label}: rc {code}\n{log[-1500:]}", flush=True)
