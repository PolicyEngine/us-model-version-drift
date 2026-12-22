"""Which YAML rebate cases fail on main's formulas, and with one rule broken at a time."""

import contextlib
import importlib.util
import io
import json
import pathlib
import re

import yaml

import policyengine_us  # noqa: F401
from policyengine_core.periods import instant
from policyengine_core.reforms import Reform
from policyengine_core.tools.test_runner import run_tests

from policyengine_us import CountryTaxBenefitSystem
from policyengine_us.variables.gov.states.nm.tax.income import _separate_returns

HERE = pathlib.Path(__file__).resolve().parent
FOLDER = (
    HERE.parents[1]
    / "repo/policyengine_us/tests/policy/baseline/gov/states/nm/tax/income/rebates"
)
FILES = ["nm_property_tax_rebate.yaml", "nm_property_tax_rebate_eligibility.yaml"]
joint = _separate_returns.joint_return_amount


def older_only(unit, period, amount):
    status = unit("filing_status", period)
    separate = status == status.possible_values.SEPARATE
    return joint(unit, period, amount * (~separate | (unit("age_head", period) >= 65)))


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"main_{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


class main_formulas(Reform):
    def apply(self):
        for name in ("nm_property_tax_rebate", "nm_property_tax_rebate_eligible"):
            self.update_variable(load(name))


def system(rule):
    _separate_returns.joint_return_amount = {
        "own amounts only": lambda unit, period, amount: amount,
        "spouse under 65 left out": older_only,
    }.get(rule, joint)
    made = CountryTaxBenefitSystem()
    if rule == "whole rebate":
        p = made.parameters.gov.states.nm.tax.income.rebates.property_tax
        p.separate_filer_share.update(start=instant("2021-01-01"), value=1)
    return main_formulas(made) if rule == "main's formulas" else made


cases = [
    (file, case)
    for file in FILES
    for case in yaml.safe_load((FOLDER / file).read_text())
]
result = {case["name"]: [] for _, case in cases}
one = HERE.parent / "one_case"
one.mkdir(exist_ok=True)
paths = []
for number, (file, case) in enumerate(cases):
    paths.append(one / f"case_{number:02d}.yaml")
    paths[-1].write_text(yaml.safe_dump([case]))
counts = {}
for rule in ("nothing broken", "main's formulas", "whole rebate", "own amounts only", "spouse under 65 left out"):
    text = io.StringIO()
    with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
        code = run_tests(system(rule), [str(path) for path in paths], {"verbose": False})
    lines = text.getvalue().splitlines()
    counts[rule] = [int(code), lines[-1].strip("= ")]
    print(rule, counts[rule], flush=True)
    failed = {int(n) for line in lines if line.startswith("FAILED") for n in re.findall(r"case_(\d\d)", line)}
    for number in failed:
        result[cases[number][1]["name"]].append(rule)
for path in paths:
    path.unlink()
for name, rules in result.items():
    print(f"{name}: " + ("fails with " + "; ".join(rules) if rules else "always passes"))
(HERE.parent / "cases.json").write_text(json.dumps({"runs": counts, "cases": result}, indent=1) + "\n")
