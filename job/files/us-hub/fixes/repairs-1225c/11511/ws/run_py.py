import os
import sys

import pytest

import policyengine_core
import policyengine_us

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__)
FILES = [
    "policyengine_us/tests/core/test_age_in_month.py",
    "policyengine_us/tests/code_health/test_source_conflicts.py",
]
sys.exit(
    pytest.main(
        ["-q", "-p", "no:cacheprovider", f"--rootdir={root}"]
        + [os.path.join(root, f) for f in FILES]
    )
)
