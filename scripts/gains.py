"""Capital gains and qualified dividends by income on one data file, for returns and for dependents apart. Totals only.

    python -B gains.py BUILD.h5 OUT.json YEAR [YEAR ...]
"""
import json, sys
from importlib.metadata import version
import numpy as np
EDGES = [-np.inf, 1, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6, 1e7, np.inf]
NAMES = ("long_term_capital_gains", "short_term_capital_gains", "qualified_dividend_income", "adjusted_net_capital_gain", "capital_gains_tax")
def main(path, out, *years):
    from policyengine_us import Microsimulation
    result = dict(us=version("policyengine-us"), core=version("policyengine-core"), file=path.split("/")[-2], edges=[None, *EDGES[1:-1], None], years={})
    for year in map(int, years):
        try: s = Microsimulation(dataset=path, dataset_end_year=year)
        except TypeError: s = Microsimulation(dataset=path)
        known = s.tax_benefit_system.variables
        unit = lambda n: np.asarray(s.calculate(n, year, map_to="tax_unit").values, float)
        agi, w, filer = unit("adjusted_gross_income"), unit("tax_unit_weight"), unit("tax_unit_is_filer") > 0
        k = np.digitize(agi, EDGES[1:-1]); r = {}
        def rows(x, m): return [round(float((x * w)[m & (k == i)].sum() / 1e9), 3) for i in range(len(EDGES) - 1)]
        for who, m in (("filers", filer), ("everyone", np.ones_like(filer))):
            r[who] = dict(returns_thousand=[round(float(w[m & (k == i)].sum() / 1e3), 1) for i in range(len(EDGES) - 1)], records=[int((m & (k == i)).sum()) for i in range(len(EDGES) - 1)], agi_b=rows(agi, m))
            for n in NAMES:
                if n in known:
                    x = unit(n); r[who][n + "_b"] = rows(x, m)
                    if n != "capital_gains_tax": r[who][n + "_positive_b"] = rows(np.maximum(x, 0), m)
        result["years"][year] = r; print(year, json.dumps(r["filers"])[:1500], flush=True); del s
    json.dump(result, open(out, "w"), indent=1)
main(*sys.argv[1:])
