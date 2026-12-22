"""The qbid tests on the change, the new cases on main, one break per changed line, and the comparison with the rule."""
import runpy, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qbi_common import HEAD, HERE, I, T, changed, job, pytest, script, tree, yaml

V = "policyengine_us/variables/gov/irs/income/taxable_income/deductions/qualified_business_income_deduction/"
Q, D, S = V + "qualified_business_income.py", V + "qualified_business_income_deduction.py", V + "sstb_qualified_business_income.py"
U = "policyengine_us/variables/input/passive_partnership_s_corp_income.py"
LOOP = "        if passive_part and var in PASSIVE_PARTS:\n            passive += person(PASSIVE_PARTS[var], period) * qualified\n"
NET = "    return full - net(non_sstb_gross - passive)\n"
FLAG = 'reference = "https://www.law.cornell.edu/uscode/text/26/199A#i"\n    defined_for = "business_is_qualified"\n'
SUB = '            qbi = qbi - person("passive_qualified_business_income", period)\n'
ALL = ("    for var in PASSIVE_PARTS:\n        passive += person(PASSIVE_PARTS[var], period) * person(var + \"_would_be_qualified\", period)\n")
breaks = {
    "no_partnership_entry": [(Q, '    "partnership_s_corp_income": "passive_partnership_s_corp_income",\n', "")],
    "no_estate_entry": [(Q, '    "estate_income": "passive_estate_income",\n', "")],
    "no_farm_rent_entry": [(Q, '    "farm_rent_income": "farm_rent_income",\n', "")],
    "rental_counted_as_passive": [(Q, '    "farm_rent_income": "farm_rent_income",\n', '    "farm_rent_income": "farm_rent_income",\n    "rental_income": "rental_income",\n')],
    "passive_parts_outside_the_list_still_taken_out": [(Q, LOOP, ""), (Q, "    deductions = add(person, period, p.deduction_definition)\n", ALL + "    deductions = add(person, period, p.deduction_definition)\n")],
    "passive_ignores_its_qualified_flag": [(Q, "person(PASSIVE_PARTS[var], period) * qualified", "person(PASSIVE_PARTS[var], period)")],
    "no_defined_for": [(Q, FLAG, FLAG.split("\n")[0] + "\n")],
    "passive_capped_at_the_total": [(Q, NET, "    return full - net(non_sstb_gross - min_(passive, max_(0, non_sstb_gross)))\n")],
    "passive_losses_ignored": [(Q, NET, "    return full - net(non_sstb_gross - max_(0, passive))\n")],
    "deductions_left_out_of_the_split": [(Q, "        return gross - deductions * share\n", "        return gross - deductions * share * (non_sstb is non_sstb_gross)\n")],
    "minimum_keeps_passive_qbi": [(D, SUB, "")],
    "minimum_keeps_passive_sstb_effect": [(D, '            sstb = sstb - person("passive_sstb_qualified_business_income", period)\n', "")],
    "dependent_passive_counted": [(D, SUB, ""), (D, "            floor = p.deduction_floor", '            total_qbi = total_qbi - tax_unit.sum(person("passive_qualified_business_income", period))\n            floor = p.deduction_floor')],
    "no_rounding": [(D, "np.round(total_qbi, 2)", "total_qbi")],
    "no_growth_index": [(U, '    uprating = "calibration.gov.irs.soi.partnership_s_corp_income"\n', "")],
}
files = [f for f in changed if f.startswith("policyengine_us/")]
main = tree("main")
jobs = [script("main", main, "qbi_model.py"), script("change", HEAD, "qbi_model.py"),
        yaml("yaml_change", HEAD, [T, I]),
        yaml("yaml_new_cases_on_main", tree("main_new_cases", files=[f for f in files if f.endswith(".yaml")]), [T]),
        pytest("pytest_qbid", HEAD, ["policyengine_us/tests/core/test_qbid_dependents_invariants.py", "policyengine_us/tests/core/test_qbid_phase_in_invariants.py"]),
        *[yaml(f"break_{n}", tree(n, edits, files), [T]) for n, edits in breaks.items()]]
with ThreadPoolExecutor(3) as pool:
    for line in pool.map(lambda a: job(*a), jobs):
        print(line, flush=True)
runpy.run_path(str(HERE / "qbi_rule.py"), run_name="__main__")
