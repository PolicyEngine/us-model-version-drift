"""Earnings above Social Security's taxable maximum on one data file, by size of earnings. Totals only.

    python -B earnings.py BUILD.h5 OUT.json YEAR [YEAR ...]
"""
import json, sys
from importlib.metadata import version
import numpy as np
EDGES = [2e5, 2.5e5, 5e5, 1e6, 2e6, 5e6, 1e7]
def main(path, out, *years):
    from policyengine_us import Microsimulation
    result = dict(us=version("policyengine-us"), core=version("policyengine-core"), file=path.split("/")[-2], edges=EDGES, years={})
    for year in map(int, years):
        try: s = Microsimulation(dataset=path, dataset_end_year=year)
        except TypeError: s = Microsimulation(dataset=path)
        known = s.tax_benefit_system.variables; v = lambda n: np.asarray(s.calculate(n, year).values, float)
        cap = float(s.tax_benefit_system.parameters(f"{year}-01-01").gov.irs.payroll.social_security.cap); w = v("person_weight"); r = dict(cap=cap)
        names = [n for n in ("payroll_tax_gross_wages", "irs_employment_income", "employment_income", "taxable_self_employment_income", "total_self_employment_income", "taxable_earnings_for_social_security", "employee_social_security_tax", "employer_social_security_tax", "self_employment_social_security_tax") if n in known]
        x = {n: v(n) for n in names}; r["totals_b"] = {n: round(float((a * w).sum() / 1e9), 3) for n, a in x.items()}
        wages = x.get("payroll_tax_gross_wages", x.get("employment_income")); own = np.maximum(0, x["taxable_self_employment_income"] if "taxable_self_employment_income" in x else 0)
        for name, a in (("wages", wages), ("self_employment", own), ("wages_and_self_employment", wages + own)):
            a = np.asarray(a) * np.ones_like(w); over = np.maximum(0, a - cap); k = np.digitize(a, EDGES)
            r[name] = dict(total_b=round(float((np.maximum(a, 0) * w).sum() / 1e9), 3), above_cap_b=round(float((over * w).sum() / 1e9), 3), people_thousand=[round(float(w[k == i].sum() / 1e3), 1) for i in range(len(EDGES) + 1)],
                           amount_b=[round(float((a * w)[k == i].sum() / 1e9), 3) for i in range(len(EDGES) + 1)], above_cap_by_size_b=[round(float((over * w)[k == i].sum() / 1e9), 3) for i in range(len(EDGES) + 1)])
        result["years"][year] = r; print(year, json.dumps(r), flush=True); del s
    json.dump(result, open(out, "w"), indent=1)
main(*sys.argv[1:])
