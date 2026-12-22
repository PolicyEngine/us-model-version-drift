"""Load main's filing-test formula and the working tree's."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "repo")
import policyengine_us

assert policyengine_us.__file__.startswith(ROOT), policyengine_us.__file__
from policyengine_us import CountryTaxBenefitSystem

NAME = "medicaid_person_is_required_to_file"
tbs = CountryTaxBenefitSystem()
var = tbs.variables[NAME]
KEY = list(var.formulas)[0]
NEW = var.formulas[KEY]


def load(path):
    spec = importlib.util.spec_from_file_location("filing_main_module", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, NAME).formula


MAIN = load(os.path.join(HERE, "filing_main.py"))


def use(formula):
    var.formulas[KEY] = formula
