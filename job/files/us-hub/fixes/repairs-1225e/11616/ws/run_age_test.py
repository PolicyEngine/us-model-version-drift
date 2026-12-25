"""Run the repository's test file on ages in a month."""
import os
import sys

import policyengine_core
import policyengine_us
import pytest

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__, flush=True)
sys.exit(
    pytest.main(
        [
            "-q",
            "-p",
            "no:cacheprovider",
            f"--rootdir={root}",
            f"{root}/policyengine_us/tests/core/test_age_in_month.py",
        ]
    )
)
