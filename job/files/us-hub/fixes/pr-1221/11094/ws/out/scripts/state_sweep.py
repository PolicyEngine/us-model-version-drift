"""Child Medicaid and CHIP results in every state, with and without each coverage source, before and after the Ohio limit."""
import itertools

import numpy as np
from policyengine_core.reforms import Reform
from policyengine_us import Simulation

PATH = "gov.hhs.medicaid.eligibility.categories"
AGES = ("infant", "young_child", "older_child")
before = Reform.from_dict(
    {f"{PATH}.{age}.income_limit_with_other_coverage.OH": {"2014-01-01.2100-12-31": float("inf")} for age in AGES},
    country_id="us",
)
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
COVERAGE = [
    None, "has_esi", "has_marketplace_health_coverage_at_interview",
    "has_non_marketplace_direct_purchase_health_coverage_at_interview", "medicare_enrolled",
    "has_tricare_health_coverage_at_interview", "has_champva_health_coverage_at_interview",
    "has_indian_health_service_coverage_at_interview",
]
LEVELS = [1.0, 1.5, 1.6, 1.7, 1.9, 2.1, 2.2, 3.0]
OUTPUTS = ["is_medicaid_eligible", "is_chip_eligible"]
for year in (2016, 2017, 2026):
    keys, people, units = [], {}, {}
    for state in STATES:
        members = []
        for age, coverage, level in itertools.product((0, 3, 10, 18), COVERAGE, LEVELS):
            name = f"p{len(keys)}"
            person = {"age": {year: age}, "medicaid_income_level": {year: level}, "chip_income_level": {year: level}}
            if coverage:
                person[coverage] = {year: True}
            people[name] = person
            members.append(name)
            keys.append((state, age, coverage, level))
        units[state] = {"members": members, "state_code": {year: state}}
    alone = {name: {"members": [name]} for name in people}
    situation = {"people": people, "tax_units": alone, "families": alone, "spm_units": alone, "marital_units": alone, "households": units}
    old = Simulation(situation=situation, reform=before)
    new = Simulation(situation=situation)
    for output in OUTPUTS:
        a, b = np.asarray(old.calculate(output, year)), np.asarray(new.calculate(output, year))
        moved = [keys[i] for i in np.flatnonzero(a != b)]
        print(year, output, "children", len(keys), "changed", len(moved), "states", sorted({k[0] for k in moved}),
              "coverage", sorted({str(k[2]) for k in moved}), "levels", sorted({k[3] for k in moved}), "ages", sorted({k[1] for k in moved}),
              "lost", int((a & ~b).sum()), "gained", int((~a & b).sum()))
