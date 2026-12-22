"""Run every YAML test file outside the Maryland tax folders that has a Maryland household."""
import pathlib
import sys

import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem

root = pathlib.Path(policyengine_us.__file__).resolve().parent.parent
names = (pathlib.Path(__file__).resolve().parent / "md_yaml_rest.txt").read_text().split()
paths = [str(root / name) for name in names]
assert all(pathlib.Path(path).exists() for path in paths)
print(len(paths), "files")
sys.exit(run_tests(CountryTaxBenefitSystem(), paths, {"verbose": False}))
