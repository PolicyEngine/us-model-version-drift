"""Run one Python test file of the repository, whole."""
import os
import sys

import hypothesis
import pytest

import policyengine_core
import policyengine_us

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
os.chdir(root)
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__, "hypothesis", hypothesis.__version__)
sys.exit(
    pytest.main(
        [
            "-v",
            "-p",
            "no:cacheprovider",
            "policyengine_us/tests/core/test_capital_gains_mtr_measurement.py",
        ]
    )
)
