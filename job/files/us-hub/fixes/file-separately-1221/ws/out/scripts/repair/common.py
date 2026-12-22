"""Load the filing-test formula of main, of the pull request and of the working tree."""
import importlib.util
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "repo")
import policyengine_us

assert policyengine_us.__file__.startswith(ROOT), policyengine_us.__file__
from policyengine_us import CountryTaxBenefitSystem

NAME = "medicaid_person_is_required_to_file"
SOURCE = os.path.join(
    ROOT, "policyengine_us/variables/gov/hhs/medicaid/income", NAME + ".py"
)
tbs = CountryTaxBenefitSystem()
var = tbs.variables[NAME]
KEY = list(var.formulas)[0]
assert len(var.formulas) == 1


def text_formula(text, label):
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("m_" + re.sub(r"\W", "_", label), loader=None)
    )
    exec(compile(text, label, "exec"), module.__dict__)
    return getattr(module, NAME).formula


def swap(text, old, new):
    assert text.count(old) == 1, (text.count(old), old)
    return text.replace(old, new)


MAIN = open(HERE + "/main_formula.py").read()
PR = open(HERE + "/pr_formula.py").read()
NEW = open(SOURCE).read()
STATUS = 'person.tax_unit("filing_status", period) == FilingStatus.SEPARATE'
# Main with no separate return and no claim counted: the income tests alone.
BASE = swap(MAIN, STATUS, "np.zeros(person.count, dtype=bool)")


def use(formula):
    var.formulas[KEY] = formula
