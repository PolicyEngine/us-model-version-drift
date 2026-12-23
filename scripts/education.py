"""Tuition and education credits on one data file. Totals only.

    python -B education.py BUILD.h5 OUT.json YEAR [YEAR ...]
"""
import json, sys
from importlib.metadata import version
import numpy as np
NAMES = ["qualified_tuition_expenses", "american_opportunity_credit", "refundable_american_opportunity_credit", "lifetime_learning_credit", "education_tax_credits", "is_eligible_for_american_opportunity_credit", "is_full_time_college_student", "student_loan_interest", "student_loan_interest_ald"]
def main(path, out, *years):
    from policyengine_us import Microsimulation
    result = dict(us=version("policyengine-us"), core=version("policyengine-core"), file=path.split("/")[-2], years={})
    for year in map(int, years):
        try: s = Microsimulation(dataset=path, dataset_end_year=year)
        except TypeError: s = Microsimulation(dataset=path)
        known = s.tax_benefit_system.variables; r = {}
        for n in NAMES:
            if n not in known: r[n] = "not in this version"; continue
            a = np.asarray(s.calculate(n, year).values, float); w = np.asarray(s.calculate(f"{known[n].entity.key}_weight", year).values, float)
            r[n] = dict(total_b=round(float((a * w).sum() / 1e9), 3), units_m=round(float(w[a > 0].sum() / 1e6), 3), records=int((a > 0).sum()))
        result["years"][year] = r; print(year, json.dumps(r), flush=True); del s
    json.dump(result, open(out, "w"), indent=1)
main(*sys.argv[1:])
