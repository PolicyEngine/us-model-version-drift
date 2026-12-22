"""Run every YAML test file outside the Maryland tax folders that has a Maryland household, 15 files to a process."""
import pathlib
import subprocess
import sys

import policyengine_us

RUN = """
import sys
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {"verbose": False}))
"""
root = pathlib.Path(policyengine_us.__file__).resolve().parent.parent
names = (pathlib.Path(__file__).resolve().parent / "md_yaml_rest.txt").read_text().split()
paths = [str(root / name) for name in names]
assert all(pathlib.Path(path).exists() for path in paths)
print(len(paths), "files")
codes = [
    subprocess.run([sys.executable, "-c", RUN, *paths[k : k + 15]]).returncode
    for k in range(0, len(paths), 15)
]
print("exit codes", codes)
sys.exit(any(codes))
