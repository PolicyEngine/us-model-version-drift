"""Which grid households change taxable income when only the section 911 exclusion changes?"""
import sys
import numpy as np
import policyengine_us, policyengine_core
from policyengine_us import Simulation
from policyengine_us.tests.test_section_911_tax_stacking import GRID, build_situation, with_exclusion
V = ["irs_gross_income", "adjusted_gross_income", "tax_unit_itemizes", "taxable_income_deductions",
     "itemized_taxable_income_deductions", "standard_deduction", "tax_liability_if_itemizing",
     "tax_liability_if_not_itemizing", "taxable_income"]
def run(h):
    s = Simulation(situation=build_situation(h, 2026)); out = {}
    for v in V:
        out[v] = np.asarray(s.calculate(v, 2026, map_to="tax_unit"), dtype=float)
    return out
a = run(GRID); b = run(with_exclusion(GRID, 0)); c = run(with_exclusion(GRID, lambda e: 1.5 * e + 500))
for name, o in (("none", b), ("more", c)):
    bad = np.where(o["taxable_income"] != a["taxable_income"])[0]
    print("GRID911", name, "households that differ:", len(bad), "of", len(GRID))
    for i in bad[:8]:
        print("GRID911  ", i, GRID[i])
        for v in V: print("GRID911     ", v, repr(a[v][i]), repr(o[v][i]))
