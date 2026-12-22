"""One Ohio household before and after Ohio's lower Medicaid limit for insured children, in dollars."""
import policyengine_us
from policyengine_core.reforms import Reform
from policyengine_us import Simulation

print("policyengine_us from", policyengine_us.__file__)
PATH = "gov.hhs.medicaid.eligibility.categories"
OLD = {
    f"{PATH}.{age}.income_limit_with_other_coverage.OH": {"2014-01-01.2100-12-31": float("inf")}
    for age in ("infant", "young_child", "older_child")
}
before = Reform.from_dict(OLD, country_id="us")
YEAR = 2026
PERSON = ["is_medicaid_eligible", "medicaid_enrolled", "medicaid", "is_chip_eligible", "chip", "is_aca_ptc_eligible", "wic"]


def situation(wages, age, coverage, state="OH"):
    child = {"age": {YEAR: age}}
    if coverage:
        child[coverage] = {YEAR: True}
    everyone = ["parent1", "parent2", "child"]
    return {
        "people": {
            "parent1": {"age": {YEAR: 35}, "employment_income": {YEAR: wages}},
            "parent2": {"age": {YEAR: 35}},
            "child": child,
        },
        "tax_units": {"t": {"members": everyone}},
        "families": {"f": {"members": everyone}},
        "spm_units": {"s": {"members": everyone}},
        "marital_units": {"m": {"members": ["parent1", "parent2"]}, "c": {"members": ["child"]}},
        "households": {"h": {"members": everyone, "state_code": {YEAR: state}}},
    }


CASES = [
    (49_176, 10, "has_esi", "OH"),
    (49_176, 10, None, "OH"),
    (49_176, 10, "has_marketplace_health_coverage_at_interview", "OH"),
    (49_176, 10, "has_tricare_health_coverage_at_interview", "OH"),
    (54_640, 3, "has_esi", "OH"),
    (54_640, 0, "has_esi", "OH"),
    (49_176, 10, "has_esi", "CA"),
    (49_176, 10, "has_esi", "KY"),
]
for case in CASES:
    print("\nwages %s, child aged %s, coverage %s, %s" % case)
    for label, reform in (("before", before), ("after", None)):
        sim = Simulation(situation=situation(*case), reform=reform)
        row = {v: float(sim.calculate(v, YEAR)[2]) for v in PERSON}
        row["aca_ptc (tax unit)"] = float(sim.calculate("aca_ptc", YEAR)[0])
        row["wic (household)"] = float(sim.calculate("wic", YEAR).sum())
        row["household_benefits"] = float(sim.calculate("household_benefits", YEAR)[0])
        row["household_net_income"] = float(sim.calculate("household_net_income", YEAR)[0])
        print("  ", label, {k: round(v, 2) for k, v in row.items()})
