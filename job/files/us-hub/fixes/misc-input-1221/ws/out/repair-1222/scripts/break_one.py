"""break_one.py <repo> <core> <tmp> <group> <yaml|py>: run the new tests with one group of deliberate breaks.

With group "main" and kind "save" it saves every result on 270 random filers from main's formulas. With group
"none" and kind "compare" it checks that the changed formulas give the same results, the new input absent or zero.

The breaks are applied to the text Python and the parameter loader read, never to the files on disk.
"""
import builtins
import importlib.machinery
import io
import json
import os
import re
import sys
import time

START = time.time()
repo, core, tmp, group, kind = sys.argv[1:6]
sys.path[:0] = [core, repo]
R = repo + "/policyengine_us/"
B = R + "tests/policy/baseline/gov/"
NEW = "other_limited_miscellaneous_deductions"
OLD = "unreimbursed_business_employee_expenses"
V = "variables/gov/"
MT = V + "states/mt/tax/income/deductions/itemized/general/mt_misc_deductions_subject_to_floor_"
TOTAL = V + "irs/income/taxable_income/deductions/itemizing/total_misc_deductions.py"
AL = V + "states/al/tax/income/deductions/itemized/al_misc_deduction.py"
AR = V + "states/ar/tax/income/deductions/itemized/ar_itemized_deductions_indiv.py"
MN = V + "states/mn/tax/income/amt/mn_amt_taxable_income.py"
NC = V + "states/nc/tax/income/deductions/itemized/nc_claim_of_right_deduction.py"
PA = V + "states/pa/tax/income/taxable_income/pa_unreimbursed_employee_business_expenses.py"
CA = V + "states/ca/csd/liheap/income/ca_liheap_countable_earned_income.py"
FED_LIST = "parameters/gov/irs/deductions/itemized/misc/sources.yaml"
AL_LIST = "parameters/gov/states/al/tax/income/deductions/itemized/misc_sources.yaml"
GROUPS = {
    # Count the dependent's fees everywhere, let Minnesota deduct the fees, round each Arkansas share alone.
    "dependents": [
        (TOTAL, '                "tax_preparation_fees",\n', f'                "tax_preparation_fees",\n                "{NEW}",\n'),
        (AL, "tax_unit_non_dep_add(tax_unit, period, p.misc_sources)", "add(tax_unit, period, p.misc_sources)"),
        (MT + "joint.py", "tax_unit.sum(pool * on_return)", "tax_unit.sum(pool)"),
        (MT + "indiv.py", "return on_return * max_(0,", "return max_(0,"),
        (NC, "add(person, period, p_misc.sources) * head_or_spouse", "add(person, period, p_misc.sources)"),
        (MN, "add(tax_unit, period, SOME_DEDUCTIONS) - investment_fees", "add(tax_unit, period, SOME_DEDUCTIONS)"),
        (AR, "prorate = (is_head * head_percent + is_spouse * spouse_percent) / 100", "prorate = np.round(prorate * 100) / 100"),
    ],
    # Take the input out of every reader, and put it into the two that must not read it.
    "unread": [
        (FED_LIST, f"    - {NEW}\n", ""),
        (AL_LIST, f"    - {NEW}\n", ""),
        (MT + "joint.py", f'                "{NEW}",\n', ""),
        (MT + "indiv.py", f'                "{NEW}",\n', ""),
        (PA, f'expenses = person("{OLD}", period)', f'expenses = add(person, period, ["{OLD}", "{NEW}"])'),
        (CA, f'job_expenses = person("{OLD}", period)', f'job_expenses = add(person, period, ["{OLD}", "{NEW}"])'),
    ],
    "none": [],
    "main": [],
}
real_open = builtins.open
broken, served = {}, set()
for path, old, new in GROUPS[group]:
    text = real_open(R + path, encoding="utf-8").read()
    assert text.count(old) == 1, (path, text.count(old))
    broken[os.path.realpath(R + path)] = text.replace(old, new)

if group == "main":
    sources = json.load(real_open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main_sources.json")))
    broken = {os.path.realpath(R + path): text for path, text in sources.items()}

real_get_data = importlib.machinery.SourceFileLoader.get_data


def get_data(self, path):
    key = os.path.realpath(path)
    if key in broken:
        served.add(key)
        return broken[key].encode()
    return real_get_data(self, path)


def patched_open(file, mode="r", *args, **kwargs):
    if isinstance(file, (str, os.PathLike)) and str(file).endswith(".yaml"):
        key = os.path.realpath(file)
        if key in broken:
            served.add(key)
            return io.BytesIO(broken[key].encode()) if "b" in mode else io.StringIO(broken[key])
    return real_open(file, mode, *args, **kwargs)


importlib.machinery.SourceFileLoader.get_data = get_data
builtins.open = io.open = patched_open
import policyengine_us  # noqa: E402
from policyengine_us.system import system  # noqa: E402

builtins.open = io.open = real_open
assert policyengine_us.__file__.startswith(repo)
assert served == set(broken), ("not applied", set(broken) - served)
print(f"BREAK {group} {kind}: {len(broken)} breaks applied, system loaded in {time.time() - START:.0f}s", flush=True)

FILES = [
    "irs/income/taxable_income/deductions/itemizing/misc_deduction.yaml",
    "states/al/tax/income/deductions/itemized/al_misc_deduction.yaml",
    "states/ar/tax/income/deductions/itemized/ar_itemized_deductions_indiv.yaml",
    "states/ar/tax/income/deductions/itemized/ar_misc_deduction_indiv.yaml",
    "states/ar/tax/income/deductions/itemized/ar_misc_deduction_joint.yaml",
    "states/ca/csd/liheap/income/ca_liheap_countable_earned_income.yaml",
    "states/ca/tax/income/deductions/itemized/ca_itemized_deductions_pre_limitation.yaml",
    "states/hi/tax/income/deductions/itemized/hi_misc_deduction.yaml",
    "states/ia/tax/income/ia_itemized_deductions_unit.yaml",
    "states/mn/tax/income/mn_amt_taxable_income.yaml",
    "states/mt/tax/income/deductions/itemized/mt_claim_of_right_deduction.yaml",
    "states/nc/tax/income/deductions/itemized/nc_claim_of_right_deduction.yaml",
    "states/ny/tax/income/taxable_income/deductions/itemized/ny_pre_tcja_deductions.yaml",
    "states/pa/tax/income/taxable_income/pa_unreimbursed_employee_business_expenses.yaml",
    "states/wi/tax/income/wi_itemized_deduction_credit_section_68.yaml",
]
if kind == "yaml":
    import yaml
    from policyengine_core.tools.test_runner import run_tests

    paths, names = [], []
    for file in FILES:
        cases = [c for c in yaml.safe_load(real_open(B + file)) if NEW in str(c)]
        assert cases, file
        names += [c["name"] for c in cases]
        paths.append(os.path.join(tmp, file.replace("/", "__")))
        with real_open(paths[-1], "w") as out:
            yaml.safe_dump(cases, out, sort_keys=False)
    print(len(names), "cases name the input", flush=True)
    code = run_tests(system, paths, {"verbose": False})
elif kind in ("save", "compare"):
    import numpy as np

    # The random filers and the list of results come from the script the first comparison used.
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts", "diff.py")
    source, found = re.subn(r"\n\nmain\(\)\n$", "\n", real_open(script).read())
    assert found == 1
    d = {"__file__": os.path.join(tmp, "scripts", "diff.py"), "__name__": "diff"}
    exec(compile(source, script, "exec"), d)
    units, code = d["filers"](), 0
    for year in d["YEARS"]:
        path = os.path.join(tmp, f"main_{year}.npz")
        if kind == "save":
            np.savez_compressed(path, **d["run"](units, year)[0])
            continue
        saved = dict(np.load(path))
        for new in (None, "zero"):
            values, failed, _ = d["run"](units, year, new)
            different = d["differing"](saved, values)
            code += len(different) + len(failed)
            print(f"SAME {year} input {new or 'absent'}: {len(different)} of {len(set(values) & set(saved))} arrays differ; "
                  f"in one run only: {sorted(set(values) ^ set(saved))}", flush=True)
            for key, (a, b) in list(different.items())[:15]:
                print("   ", key, a[a != b][:3], b[a != b][:3])
    print("TOTAL DIFFERENCES", code)
    code = min(code, 1)
else:
    import pytest

    code = pytest.main(
        ["-q", "-rfp", "--tb=line", "-p", "no:cacheprovider", "--rootdir", repo,
         R + "tests/core/test_dependent_investment_fees_invariants.py"]
    )
print(f"BREAK {group} {kind}: exit {int(code)} after {time.time() - START:.0f}s", flush=True)
